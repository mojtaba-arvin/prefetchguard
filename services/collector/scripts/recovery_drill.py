"""Reproducible synthetic SQLite collector backup/restore drill.

Run from the repository root after installing the collector test extra:
    python services/collector/scripts/recovery_drill.py --output-dir /tmp/pg-recovery
"""

from __future__ import annotations

import argparse
import copy
import json
import os
import platform
import re
import shutil
import sqlite3
import sys
import threading
import time
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta, timezone
from pathlib import Path

from prefetchguard_collector import SQLiteEventStore

ROOT = Path(__file__).resolve().parents[3]
FIXTURE_PATH = ROOT / "schemas/decision/fixtures/valid/allow.json"
VALID_RECORD = json.loads(FIXTURE_PATH.read_text(encoding="utf-8"))
BASE_TIME = datetime(2026, 1, 1, tzinfo=timezone.utc)


def _record(index: int) -> dict:
    value = copy.deepcopy(VALID_RECORD)
    occurred_at = BASE_TIME + timedelta(microseconds=index)
    value["occurredAt"] = occurred_at.isoformat(timespec="microseconds").replace(
        "+00:00", "Z"
    )
    return value


def _count(store: SQLiteEventStore, tenant_id: str) -> int:
    return store.query(tenant_id, limit=1, offset=0)[1]



def _filesystem_type(path: Path) -> str | None:
    """Return the filesystem type for the longest matching Linux mount point."""
    mountinfo = Path("/proc/self/mountinfo")
    if not mountinfo.is_file():
        return None
    target = str(path.resolve())
    matches: list[tuple[int, str]] = []
    for line in mountinfo.read_text(encoding="utf-8").splitlines():
        try:
            left, right = line.split(" - ", 1)
            mount_point = left.split()[4]
            mount_point = re.sub(
                r"\\([0-7]{3})",
                lambda match: chr(int(match.group(1), 8)),
                mount_point,
            )
            if target == mount_point or target.startswith(
                mount_point.rstrip("/") + "/"
            ):
                matches.append((len(mount_point), right.split()[0]))
        except (IndexError, ValueError):
            continue
    return max(matches)[1] if matches else None


def _memory_limit_bytes() -> int | None:
    """Read a cgroup memory limit when the runner exposes one."""
    for candidate in (
        Path("/sys/fs/cgroup/memory.max"),
        Path("/sys/fs/cgroup/memory/memory.limit_in_bytes"),
    ):
        try:
            raw = candidate.read_text(encoding="ascii").strip()
        except OSError:
            continue
        if raw.isdigit():
            return int(raw)
    return None


def run_drill(events_per_tenant: int, tenants: int, output_dir: Path) -> dict:
    if not 1 <= events_per_tenant <= 100_000:
        raise ValueError("events_per_tenant must be between 1 and 100000")
    if not 1 <= tenants <= 16:
        raise ValueError("tenants must be between 1 and 16")
    output_dir.mkdir(parents=True, exist_ok=True)
    database_path = output_dir / "events.sqlite3"
    backup_path = output_dir / "events.backup.sqlite3"
    restored_path = output_dir / "events.restored.sqlite3"
    report_path = output_dir / "recovery-report.json"
    for path in (database_path, backup_path, restored_path, report_path):
        if path.exists():
            raise FileExistsError(path)

    store = SQLiteEventStore(str(database_path))
    barrier = threading.Barrier(tenants + 1)
    snapshot_checkpoint = max(1, events_per_tenant // 2)
    writer_started = time.perf_counter()

    def write_tenant(tenant_index: int) -> int:
        tenant_id = f"drill-tenant-{tenant_index:03d}"
        inserted = 0
        for event_index in range(snapshot_checkpoint):
            event_id = f"drill-{tenant_index:03d}-event-{event_index:08d}"
            record_index = tenant_index * events_per_tenant + event_index
            if store.put(tenant_id, event_id, _record(record_index)):
                inserted += 1
        barrier.wait()
        for event_index in range(snapshot_checkpoint, events_per_tenant):
            event_id = f"drill-{tenant_index:03d}-event-{event_index:08d}"
            record_index = tenant_index * events_per_tenant + event_index
            if store.put(tenant_id, event_id, _record(record_index)):
                inserted += 1
        return inserted

    restored = None
    store_closed = False
    try:
        with ThreadPoolExecutor(max_workers=tenants) as executor:
            futures = [
                executor.submit(write_tenant, tenant_index)
                for tenant_index in range(tenants)
            ]
            barrier.wait()
            backup_started = time.perf_counter()
            store.backup_to(backup_path)
            backup_seconds = time.perf_counter() - backup_started
            writer_results = [future.result() for future in futures]
        ingestion_seconds = time.perf_counter() - writer_started
        final_counts = {
            f"drill-tenant-{index:03d}": _count(store, f"drill-tenant-{index:03d}")
            for index in range(tenants)
        }
        store.close()
        store_closed = True

        # Reopen the source database to model a process restart before restore.
        reopened = SQLiteEventStore(str(database_path))
        try:
            restart_counts = {
                f"drill-tenant-{index:03d}": _count(
                    reopened, f"drill-tenant-{index:03d}"
                )
                for index in range(tenants)
            }
        finally:
            reopened.close()
        source_connection = sqlite3.connect(database_path)
        try:
            source_integrity = source_connection.execute(
                "PRAGMA integrity_check"
            ).fetchone()[0]
        finally:
            source_connection.close()
        if source_integrity != "ok" or restart_counts != final_counts:
            raise AssertionError(
                "source database did not survive close/reopen with all acknowledged events"
            )

        restore_started = time.perf_counter()
        restored = SQLiteEventStore.restore_from(backup_path, restored_path)
        restore_seconds = time.perf_counter() - restore_started
        backup_counts = {
            f"drill-tenant-{index:03d}": _count(
                restored, f"drill-tenant-{index:03d}"
            )
            for index in range(tenants)
        }
        for tenant_id, count in backup_counts.items():
            if count > final_counts[tenant_id]:
                raise AssertionError("backup contains more events than the completed source")
            if count < 1:
                raise AssertionError("backup missed the acknowledged first event")
            items, _ = restored.query(tenant_id, limit=10, offset=0)
            if not items or any(
                not item["eventId"].startswith("drill-") for item in items
            ):
                raise AssertionError("restored sample validation failed")

        backup_connection = sqlite3.connect(backup_path)
        try:
            integrity = backup_connection.execute("PRAGMA integrity_check").fetchone()[0]
        finally:
            backup_connection.close()
        if integrity != "ok":
            raise AssertionError(f"backup integrity_check returned {integrity!r}")

        report = {
            "schemaVersion": "1.0.0",
            "commit": os.environ.get("GITHUB_SHA", "not-provided"),
            "environment": {
                "python": sys.version,
                "sqlite": sqlite3.sqlite_version,
                "platform": platform.platform(),
                "filesystemPath": str(output_dir.resolve()),
                "filesystemType": _filesystem_type(output_dir),
                "diskTotalBytes": shutil.disk_usage(output_dir).total,
                "diskFreeBytes": shutil.disk_usage(output_dir).free,
                "cpuCount": os.cpu_count(),
                "memoryLimitBytes": _memory_limit_bytes(),
            },
            "workload": {
                "tenants": tenants,
                "eventsPerTenant": events_per_tenant,
                "snapshotCheckpointEventsPerTenant": snapshot_checkpoint,
                "requestedEvents": tenants * events_per_tenant,
                "writerWorkers": tenants,
                "syntheticFixture": str(FIXTURE_PATH.relative_to(ROOT)),
            },
            "metrics": {
                "ingestionAndBackupSeconds": round(ingestion_seconds, 6),
                "backupSeconds": round(backup_seconds, 6),
                "restoreSeconds": round(restore_seconds, 6),
                "backupBytes": backup_path.stat().st_size,
                "completedWriterInsertCounts": writer_results,
                "backupTenantEventCounts": backup_counts,
                "finalTenantEventCounts": final_counts,
                "backupEventCount": sum(backup_counts.values()),
                "finalEventCount": sum(final_counts.values()),
                "backupIntegrity": integrity,
                "sourceRestartIntegrity": source_integrity,
                "sourceRestartTenantEventCounts": restart_counts,
            },
            "interpretation": (
                "The backup is serialized with writes by the store lock. Its per-tenant "
                "counts are the committed snapshot boundary. This synthetic run is not "
                "an RPO/RTO target, SLA, or production-readiness evidence."
            ),
        }
        report_path.write_text(
            json.dumps(report, indent=2, sort_keys=True) + "\n",
            encoding="utf-8",
        )
        return report
    finally:
        if not store_closed:
            store.close()
        if restored is not None:
            restored.close()


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--events-per-tenant", type=int, default=1000)
    parser.add_argument("--tenants", type=int, default=3)
    parser.add_argument("--output-dir", type=Path, required=True)
    args = parser.parse_args()
    report = run_drill(args.events_per_tenant, args.tenants, args.output_dir)
    print(json.dumps(report, indent=2, sort_keys=True))
    print(f"Report: {args.output_dir / 'recovery-report.json'}")


if __name__ == "__main__":
    main()
