"""Tenant-scoped SQLite storage with a local-only legacy adapter."""
from __future__ import annotations

import hashlib
import json
import os
import re
import shutil
import sqlite3
import tempfile
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from pathlib import Path
from threading import RLock
from typing import Any, Protocol, overload

from .auth import Principal
from .schemas import DECISION_RECORD_VALIDATOR


_EVENT_ID = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._:-]{0,127}$")
_ARCHIVE_VERSION = "1.0.0"


def _timestamp_to_epoch_us(value: str) -> int:
    """Convert an RFC 3339 timestamp with an explicit offset to UTC microseconds."""
    if not isinstance(value, str) or "T" not in value:
        raise ValueError("timestamp must be an RFC 3339 date-time")
    parsed_value = value[:-1] + "+00:00" if value.endswith("Z") else value
    try:
        parsed = datetime.fromisoformat(parsed_value)
    except ValueError as exc:
        raise ValueError("timestamp must be an RFC 3339 date-time") from exc
    if parsed.tzinfo is None or parsed.utcoffset() is None:
        raise ValueError("timestamp must include a timezone offset")
    utc = parsed.astimezone(timezone.utc)
    delta = utc - datetime(1970, 1, 1, tzinfo=timezone.utc)
    return (delta.days * 86400 + delta.seconds) * 1_000_000 + delta.microseconds


def _atomic_backup(source: sqlite3.Connection, destination_path: str | Path) -> None:
    """Create a consistent, integrity-checked SQLite snapshot without overwriting."""
    destination = Path(destination_path).expanduser()
    if str(destination) == ":memory:":
        raise ValueError("backup destination must be a filesystem path")
    if destination.exists():
        raise FileExistsError(destination)
    if not destination.parent.is_dir():
        raise FileNotFoundError(destination.parent)

    integrity = source.execute("PRAGMA integrity_check").fetchone()
    if not integrity or integrity[0] != "ok":
        raise sqlite3.DatabaseError("source database failed integrity_check")
    columns = {
        row[1] for row in source.execute("PRAGMA table_info(events)").fetchall()
    }
    required = {"tenant_id", "event_id", "occurred_at_epoch_us", "payload"}
    if not required.issubset(columns):
        raise sqlite3.DatabaseError("source database does not have the tenant-scoped schema")

    descriptor, temporary_path = tempfile.mkstemp(
        prefix=f".{destination.name}.", suffix=".tmp", dir=destination.parent
    )
    os.close(descriptor)
    try:
        target = sqlite3.connect(temporary_path)
        try:
            source.backup(target)
            copied_integrity = target.execute("PRAGMA integrity_check").fetchone()
            if not copied_integrity or copied_integrity[0] != "ok":
                raise sqlite3.DatabaseError("backup failed integrity_check")
        finally:
            target.close()
        # A hard link publishes the completed snapshot atomically and refuses overwrite.
        os.link(temporary_path, destination)
    finally:
        for suffix in ("", "-journal", "-wal", "-shm"):
            try:
                os.unlink(temporary_path + suffix)
            except FileNotFoundError:
                pass


def _archive_line(value: dict[str, Any]) -> str:
    return json.dumps(value, sort_keys=True, separators=(",", ":")) + "\n"


def _parse_archive_manifest(line: str) -> dict[str, Any]:
    try:
        manifest = json.loads(line)
    except (json.JSONDecodeError, UnicodeDecodeError) as exc:
        raise ValueError("invalid archive manifest JSON") from exc
    if (
        not isinstance(manifest, dict)
        or set(manifest) != {"archiveVersion", "tenantId", "recordCount", "sha256"}
        or manifest.get("archiveVersion") != _ARCHIVE_VERSION
        or not isinstance(manifest.get("tenantId"), str)
        or not _EVENT_ID.fullmatch(manifest["tenantId"])
        or isinstance(manifest.get("recordCount"), bool)
        or not isinstance(manifest.get("recordCount"), int)
        or manifest["recordCount"] < 0
        or not isinstance(manifest.get("sha256"), str)
        or not re.fullmatch(r"[0-9a-f]{64}", manifest["sha256"])
    ):
        raise ValueError("invalid archive manifest fields")
    if line != _archive_line(manifest):
        raise ValueError("archive manifest is not canonical")
    return manifest


def _parse_archive_record(line: str) -> tuple[dict[str, Any], str, tuple[int, str]]:
    try:
        record = json.loads(line)
    except (json.JSONDecodeError, UnicodeDecodeError) as exc:
        raise ValueError("invalid archive record JSON") from exc
    if (
        not isinstance(record, dict)
        or set(record) != {"eventId", "decisionRecord"}
        or not isinstance(record.get("eventId"), str)
        or not _EVENT_ID.fullmatch(record["eventId"])
        or not isinstance(record.get("decisionRecord"), dict)
    ):
        raise ValueError("invalid archive record envelope")
    if list(DECISION_RECORD_VALIDATOR.iter_errors(record["decisionRecord"])):
        raise ValueError("archive contains an invalid decision record")
    canonical = _archive_line(record)
    if line != canonical:
        raise ValueError("archive record is not canonical")
    sort_key = (_timestamp_to_epoch_us(record["decisionRecord"]["occurredAt"]), record["eventId"])
    return record, canonical, sort_key



def _epoch_us_to_timestamp(value: int) -> str:
    return datetime.fromtimestamp(value / 1_000_000, timezone.utc).isoformat(
        timespec="microseconds"
    ).replace("+00:00", "Z")


def _parse_tombstone_record(line: str) -> tuple[dict[str, Any], str, tuple[int, str]]:
    try:
        record = json.loads(line)
    except (json.JSONDecodeError, UnicodeDecodeError) as exc:
        raise ValueError("invalid tombstone record JSON") from exc
    if (
        not isinstance(record, dict)
        or set(record) != {"eventId", "deletedAt"}
        or not isinstance(record.get("eventId"), str)
        or not _EVENT_ID.fullmatch(record["eventId"])
        or not isinstance(record.get("deletedAt"), str)
    ):
        raise ValueError("invalid tombstone record envelope")
    epoch_us = _timestamp_to_epoch_us(record["deletedAt"])
    canonical = _archive_line(record)
    if line != canonical:
        raise ValueError("tombstone record is not canonical")
    return record, canonical, (epoch_us, record["eventId"])


@dataclass(frozen=True)
class TenantRetentionPolicy:
    """Caller-supplied retention configuration for one tenant's maintenance run.

    Policy persistence and scheduling belong to the deployment control plane.
    This value object never creates a background task or remote API.
    """

    retention_seconds: int
    enabled: bool = True

    def __post_init__(self) -> None:
        if type(self.retention_seconds) is not int or self.retention_seconds < 1:
            raise ValueError("retention_seconds must be a positive integer")
        if not isinstance(self.enabled, bool):
            raise ValueError("enabled must be a boolean")

    def cutoff(self, now: datetime | None = None) -> str:
        """Return the strict-before cutoff as a canonical UTC RFC 3339 timestamp."""
        current = now if now is not None else datetime.now(timezone.utc)
        if not isinstance(current, datetime) or current.tzinfo is None or current.utcoffset() is None:
            raise ValueError("now must be timezone-aware")
        cutoff = current.astimezone(timezone.utc) - timedelta(seconds=self.retention_seconds)
        return cutoff.isoformat(timespec="microseconds").replace("+00:00", "Z")


class EventStore(Protocol):
    """Legacy single-tenant storage contract retained for local deployments."""

    def put(self, event_id: str, decision_record: dict[str, Any]) -> bool: ...
    def query(
        self, *, limit: int, offset: int, policy_id: str | None = None,
        decision_result: str | None = None,
    ) -> tuple[list[dict[str, Any]], int]: ...
    def health(self) -> bool: ...


class TenantEventStore(Protocol):
    """Storage contract that enforces tenant scope on every data operation."""

    tenant_scoped: bool

    def put(self, tenant_id: str, event_id: str, decision_record: dict[str, Any]) -> bool: ...
    def query(
        self, tenant_id: str, *, limit: int, offset: int, policy_id: str | None = None,
        decision_result: str | None = None,
    ) -> tuple[list[dict[str, Any]], int]: ...
    def health(self) -> bool: ...


class LocalOnlyEventStoreAdapter:
    """Safely adapts a legacy EventStore without pretending it is multi-tenant."""

    tenant_scoped = True

    def __init__(self, legacy_store: EventStore) -> None:
        self._legacy_store = legacy_store
        self._lock = RLock()

    @staticmethod
    def _require_local(tenant_id: str) -> None:
        if tenant_id != "local":
            raise PermissionError("legacy EventStore supports only the local tenant")

    def put(
        self, tenant_id: str, event_id: str, decision_record: dict[str, Any]
    ) -> bool:
        self._require_local(tenant_id)
        with self._lock:
            return self._legacy_store.put(event_id, decision_record)

    def query(
        self,
        tenant_id: str,
        *,
        limit: int,
        offset: int,
        policy_id: str | None = None,
        decision_result: str | None = None,
    ) -> tuple[list[dict[str, Any]], int]:
        self._require_local(tenant_id)
        with self._lock:
            return self._legacy_store.query(
                limit=limit,
                offset=offset,
                policy_id=policy_id,
                decision_result=decision_result,
            )

    def health(self) -> bool:
        with self._lock:
            return self._legacy_store.health()


class SQLiteEventStore:
    """Durable SQLite backend with tenant-scoped idempotency and indexed queries.

    Existing single-tenant databases are migrated into the explicit local
    tenant. The two-argument put and keyword-only query call forms are retained
    as local-only compatibility shims for existing 1.x callers.
    """

    tenant_scoped = True

    def __init__(self, database_path: str = "prefetchguard-events.sqlite3") -> None:
        self.database_path = database_path
        self._lock = RLock()
        self._connection = sqlite3.connect(
            database_path, check_same_thread=False, timeout=5.0
        )
        self._connection.execute("PRAGMA busy_timeout = 5000")
        if database_path != ":memory:":
            self._connection.execute("PRAGMA journal_mode = WAL")
        self._initialize_schema()
        self._connection.commit()

    def _initialize_schema(self) -> None:
        existing = self._connection.execute(
            "SELECT 1 FROM sqlite_master WHERE type = 'table' AND name = 'events'"
        ).fetchone()
        if existing is None:
            self._create_events_table()
        else:
            columns = {
                row[1] for row in self._connection.execute("PRAGMA table_info(events)")
            }
            if "tenant_id" not in columns:
                self._migrate_legacy_local_table()
            elif "occurred_at_epoch_us" not in columns:
                self._migrate_tenant_timestamp_table()
        self._connection.execute(
            "CREATE INDEX IF NOT EXISTS idx_events_tenant_policy "
            "ON events(tenant_id, policy_id, occurred_at_epoch_us)"
        )
        self._connection.execute(
            "CREATE INDEX IF NOT EXISTS idx_events_tenant_result "
            "ON events(tenant_id, decision_result, occurred_at_epoch_us)"
        )
        self._connection.execute(
            "CREATE INDEX IF NOT EXISTS idx_events_tenant_occurred "
            "ON events(tenant_id, occurred_at_epoch_us)"
        )
        self._connection.execute(
            """
            CREATE TABLE IF NOT EXISTS event_tombstones (
                tenant_id TEXT NOT NULL,
                event_id TEXT NOT NULL,
                deleted_at_epoch_us INTEGER NOT NULL,
                PRIMARY KEY (tenant_id, event_id)
            )
            """
        )
        self._connection.execute(
            "CREATE INDEX IF NOT EXISTS idx_event_tombstones_tenant_deleted "
            "ON event_tombstones(tenant_id, deleted_at_epoch_us)"
        )

    def _create_events_table(self) -> None:
        self._connection.execute(
            """
            CREATE TABLE events (
                tenant_id TEXT NOT NULL,
                event_id TEXT NOT NULL,
                policy_id TEXT NOT NULL,
                decision_result TEXT NOT NULL,
                occurred_at TEXT NOT NULL,
                occurred_at_epoch_us INTEGER NOT NULL,
                payload TEXT NOT NULL,
                PRIMARY KEY (tenant_id, event_id)
            )
            """
        )

    def _migrate_legacy_local_table(self) -> None:
        self._connection.execute("ALTER TABLE events RENAME TO events_legacy_local")
        self._create_events_table()
        rows = self._connection.execute(
            "SELECT event_id, policy_id, decision_result, occurred_at, payload "
            "FROM events_legacy_local"
        ).fetchall()
        for event_id, policy_id, decision_result, occurred_at, payload in rows:
            self._connection.execute(
                "INSERT INTO events(tenant_id, event_id, policy_id, decision_result, "
                "occurred_at, occurred_at_epoch_us, payload) VALUES (?, ?, ?, ?, ?, ?, ?)",
                (
                    "local", event_id, policy_id, decision_result, occurred_at,
                    _timestamp_to_epoch_us(occurred_at), payload,
                ),
            )
        self._connection.execute("DROP TABLE events_legacy_local")

    def _migrate_tenant_timestamp_table(self) -> None:
        """Add an exact UTC sort key to existing tenant-scoped event rows."""
        self._connection.execute("ALTER TABLE events RENAME TO events_legacy_timestamp")
        self._create_events_table()
        rows = self._connection.execute(
            "SELECT tenant_id, event_id, policy_id, decision_result, occurred_at, payload "
            "FROM events_legacy_timestamp"
        ).fetchall()
        for tenant_id, event_id, policy_id, decision_result, occurred_at, payload in rows:
            self._connection.execute(
                "INSERT INTO events(tenant_id, event_id, policy_id, decision_result, "
                "occurred_at, occurred_at_epoch_us, payload) VALUES (?, ?, ?, ?, ?, ?, ?)",
                (
                    tenant_id, event_id, policy_id, decision_result, occurred_at,
                    _timestamp_to_epoch_us(occurred_at), payload,
                ),
            )
        self._connection.execute("DROP TABLE events_legacy_timestamp")

    @overload
    def put(self, event_id: str, decision_record: dict[str, Any]) -> bool: ...

    @overload
    def put(
        self, tenant_id: str, event_id: str, decision_record: dict[str, Any]
    ) -> bool: ...

    def put(
        self,
        tenant_id_or_event_id: str,
        event_id_or_record: str | dict[str, Any],
        decision_record: dict[str, Any] | None = None,
    ) -> bool:
        if decision_record is None:
            tenant_id = "local"
            event_id = tenant_id_or_event_id
            if not isinstance(event_id_or_record, dict):
                raise TypeError("legacy put requires a decision record")
            record = event_id_or_record
        else:
            tenant_id = tenant_id_or_event_id
            if not isinstance(event_id_or_record, str):
                raise TypeError("tenant-scoped put requires an event ID")
            event_id = event_id_or_record
            record = decision_record

        decision = record["decision"]
        policy = record["policyContext"]
        with self._lock:
            tombstone = self._connection.execute(
                "SELECT 1 FROM event_tombstones WHERE tenant_id = ? AND event_id = ?",
                (tenant_id, event_id),
            ).fetchone()
            if tombstone is not None:
                return False
            cursor = self._connection.execute(
                """
                INSERT OR IGNORE INTO events(
                    tenant_id, event_id, policy_id, decision_result, occurred_at,
                    occurred_at_epoch_us, payload
                ) VALUES (?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    tenant_id,
                    event_id,
                    policy["policyId"],
                    decision["result"],
                    record["occurredAt"],
                    _timestamp_to_epoch_us(record["occurredAt"]),
                    json.dumps(record, sort_keys=True, separators=(",", ":")),
                ),
            )
            self._connection.commit()
            return cursor.rowcount == 1

    def query(
        self,
        tenant_id: str = "local",
        *,
        limit: int,
        offset: int,
        policy_id: str | None = None,
        decision_result: str | None = None,
    ) -> tuple[list[dict[str, Any]], int]:
        clauses = ["tenant_id = ?"]
        parameters: list[Any] = [tenant_id]
        if policy_id is not None:
            clauses.append("policy_id = ?")
            parameters.append(policy_id)
        if decision_result is not None:
            clauses.append("decision_result = ?")
            parameters.append(decision_result)
        where = f" WHERE {' AND '.join(clauses)}"
        with self._lock:
            total = self._connection.execute(
                f"SELECT COUNT(*) FROM events{where}", parameters
            ).fetchone()[0]
            rows = self._connection.execute(
                f"""
                SELECT event_id, payload FROM events{where}
                ORDER BY occurred_at_epoch_us DESC, event_id ASC LIMIT ? OFFSET ?
                """,
                [*parameters, limit, offset],
            ).fetchall()
        return [
            {"eventId": event_id, "decisionRecord": json.loads(payload)}
            for event_id, payload in rows
        ], total

    @staticmethod
    def _require_archive_permission(
        actor: Principal, tenant_id: str, permission: str
    ) -> None:
        if (
            not isinstance(actor, Principal)
            or actor.tenant_id != tenant_id
            or not actor.allows(permission)
        ):
            raise PermissionError(f"{permission} permission for this tenant is required")

    def export_tenant_archive(
        self, actor: Principal, tenant_id: str, archive_path: str | Path
    ) -> dict[str, Any]:
        """Export one tenant's validated metadata to a deterministic JSONL archive.

        This trusted maintenance method is not an HTTP endpoint. Callers that
        expose export remotely must enforce a dedicated events:export permission.
        """
        self._require_archive_permission(actor, tenant_id, "events:export")
        if not isinstance(tenant_id, str) or not _EVENT_ID.fullmatch(tenant_id):
            raise ValueError("invalid tenant_id")
        destination = Path(archive_path).expanduser()
        if str(destination) == ":memory:":
            raise ValueError("archive destination must be a filesystem path")
        if destination.exists():
            raise FileExistsError(destination)
        if not destination.parent.is_dir():
            raise FileNotFoundError(destination.parent)

        data_fd, data_path = tempfile.mkstemp(
            prefix=f".{destination.name}.", suffix=".records", dir=destination.parent
        )
        archive_fd = None
        archive_temp_path = None
        try:
            archive_fd, archive_temp_path = tempfile.mkstemp(
                prefix=f".{destination.name}.", suffix=".tmp", dir=destination.parent
            )
            digest = hashlib.sha256()
            count = 0
            data_file_handle = os.fdopen(data_fd, "w", encoding="utf-8", newline="")
            data_fd = None
            with data_file_handle as data_file:
                with self._lock:
                    rows = self._connection.execute(
                        "SELECT event_id, payload FROM events WHERE tenant_id = ? "
                        "ORDER BY occurred_at_epoch_us ASC, event_id ASC",
                        (tenant_id,),
                    )
                    for event_id, payload in rows:
                        record = {"eventId": event_id, "decisionRecord": json.loads(payload)}
                        line = _archive_line(record)
                        _parse_archive_record(line)
                        data_file.write(line)
                        digest.update(line.encode("utf-8"))
                        count += 1
            manifest = {
                "archiveVersion": _ARCHIVE_VERSION,
                "tenantId": tenant_id,
                "recordCount": count,
                "sha256": digest.hexdigest(),
            }
            archive_file_handle = os.fdopen(archive_fd, "w", encoding="utf-8", newline="")
            archive_fd = None
            with archive_file_handle as archive_file:
                archive_file.write(_archive_line(manifest))
                with open(data_path, "r", encoding="utf-8", newline="") as data_file:
                    shutil.copyfileobj(data_file, archive_file)
            # Atomic publication; an existing archive is never overwritten.
            os.link(archive_temp_path, destination)
            return manifest
        finally:
            if data_fd is not None:
                os.close(data_fd)
            if archive_fd is not None:
                os.close(archive_fd)
            for path in (data_path, archive_temp_path):
                if path is None:
                    continue
                try:
                    os.unlink(path)
                except FileNotFoundError:
                    pass

    @staticmethod
    def verify_tenant_archive(archive_path: str | Path) -> dict[str, Any]:
        """Verify canonical encoding, schema, order, count, uniqueness, and digest."""
        digest = hashlib.sha256()
        count = 0
        seen: set[str] = set()
        previous_sort_key: tuple[int, str] | None = None
        with open(Path(archive_path).expanduser(), "r", encoding="utf-8", newline="") as archive:
            manifest_line = archive.readline()
            if not manifest_line.endswith("\n"):
                raise ValueError("archive manifest is truncated")
            manifest = _parse_archive_manifest(manifest_line)
            for line in archive:
                if not line.endswith("\n"):
                    raise ValueError("archive record is truncated")
                record, canonical, sort_key = _parse_archive_record(line)
                event_id = record["eventId"]
                if event_id in seen:
                    raise ValueError("archive contains a duplicate event ID")
                if previous_sort_key is not None and sort_key < previous_sort_key:
                    raise ValueError("archive records are not in canonical event order")
                seen.add(event_id)
                previous_sort_key = sort_key
                digest.update(canonical.encode("utf-8"))
                count += 1
        if count != manifest["recordCount"] or digest.hexdigest() != manifest["sha256"]:
            raise ValueError("archive count or checksum mismatch")
        return manifest

    def export_tenant_tombstones(
        self, actor: Principal, tenant_id: str, tombstone_path: str | Path
    ) -> dict[str, Any]:
        """Export metadata-only deletion markers for one tenant."""
        self._require_archive_permission(actor, tenant_id, "events:export")
        if not isinstance(tenant_id, str) or not _EVENT_ID.fullmatch(tenant_id):
            raise ValueError("invalid tenant_id")
        destination = Path(tombstone_path).expanduser()
        if destination.exists():
            raise FileExistsError(destination)
        if not destination.parent.is_dir():
            raise FileNotFoundError(destination.parent)
        descriptor, temporary_path = tempfile.mkstemp(
            prefix=f".{destination.name}.", suffix=".tmp", dir=destination.parent
        )
        try:
            digest = hashlib.sha256()
            count = 0
            with os.fdopen(descriptor, "w", encoding="utf-8", newline="") as output:
                descriptor = -1
                output.write("")
            with self._lock:
                rows = self._connection.execute(
                    "SELECT event_id, deleted_at_epoch_us FROM event_tombstones "
                    "WHERE tenant_id = ? ORDER BY deleted_at_epoch_us ASC, event_id ASC",
                    (tenant_id,),
                ).fetchall()
            with open(temporary_path, "w", encoding="utf-8", newline="") as output:
                for event_id, deleted_at_epoch_us in rows:
                    record = {
                        "eventId": event_id,
                        "deletedAt": _epoch_us_to_timestamp(deleted_at_epoch_us),
                    }
                    line = _archive_line(record)
                    _parse_tombstone_record(line)
                    output.write(line)
                    digest.update(line.encode("utf-8"))
                    count += 1
            manifest = {
                "archiveVersion": _ARCHIVE_VERSION,
                "tenantId": tenant_id,
                "recordCount": count,
                "sha256": digest.hexdigest(),
            }
            final_descriptor, final_path = tempfile.mkstemp(
                prefix=f".{destination.name}.", suffix=".publish", dir=destination.parent
            )
            try:
                with os.fdopen(final_descriptor, "w", encoding="utf-8", newline="") as output:
                    output.write(_archive_line(manifest))
                    with open(temporary_path, "r", encoding="utf-8", newline="") as records:
                        shutil.copyfileobj(records, output)
                os.link(final_path, destination)
            finally:
                try:
                    os.unlink(final_path)
                except FileNotFoundError:
                    pass
            return manifest
        finally:
            if descriptor >= 0:
                os.close(descriptor)
            try:
                os.unlink(temporary_path)
            except FileNotFoundError:
                pass

    @staticmethod
    def verify_tenant_tombstones(tombstone_path: str | Path) -> dict[str, Any]:
        """Verify tenant tombstone manifest, canonical records, order, count, and digest."""
        digest = hashlib.sha256()
        count = 0
        seen: set[str] = set()
        previous_sort_key: tuple[int, str] | None = None
        with open(Path(tombstone_path).expanduser(), "r", encoding="utf-8", newline="") as archive:
            manifest_line = archive.readline()
            if not manifest_line.endswith("\n"):
                raise ValueError("tombstone manifest is truncated")
            manifest = _parse_archive_manifest(manifest_line)
            for line in archive:
                if not line.endswith("\n"):
                    raise ValueError("tombstone record is truncated")
                record, canonical, sort_key = _parse_tombstone_record(line)
                event_id = record["eventId"]
                if event_id in seen:
                    raise ValueError("tombstone archive contains a duplicate event ID")
                if previous_sort_key is not None and sort_key < previous_sort_key:
                    raise ValueError("tombstone records are not in canonical order")
                seen.add(event_id)
                previous_sort_key = sort_key
                digest.update(canonical.encode("utf-8"))
                count += 1
        if count != manifest["recordCount"] or digest.hexdigest() != manifest["sha256"]:
            raise ValueError("tombstone count or checksum mismatch")
        return manifest

    def import_tenant_tombstones(
        self, actor: Principal, tombstone_path: str | Path, target_tenant_id: str
    ) -> dict[str, int | str]:
        """Apply a same-tenant tombstone sidecar atomically before restoring old archives."""
        self._require_archive_permission(actor, target_tenant_id, "events:import")
        if not isinstance(target_tenant_id, str) or not _EVENT_ID.fullmatch(target_tenant_id):
            raise ValueError("invalid target_tenant_id")
        digest = hashlib.sha256()
        count = 0
        deleted_events = 0
        seen: set[str] = set()
        previous_sort_key: tuple[int, str] | None = None
        with open(Path(tombstone_path).expanduser(), "r", encoding="utf-8", newline="") as archive:
            manifest_line = archive.readline()
            if not manifest_line.endswith("\n"):
                raise ValueError("tombstone manifest is truncated")
            manifest = _parse_archive_manifest(manifest_line)
            if manifest["tenantId"] != target_tenant_id:
                raise ValueError("cross-tenant tombstone import is prohibited")
            with self._lock:
                self._connection.execute("BEGIN IMMEDIATE")
                try:
                    for line in archive:
                        if not line.endswith("\n"):
                            raise ValueError("tombstone record is truncated")
                        record, canonical, sort_key = _parse_tombstone_record(line)
                        event_id = record["eventId"]
                        if event_id in seen:
                            raise ValueError("tombstone archive contains a duplicate event ID")
                        if previous_sort_key is not None and sort_key < previous_sort_key:
                            raise ValueError("tombstone records are not in canonical order")
                        seen.add(event_id)
                        previous_sort_key = sort_key
                        digest.update(canonical.encode("utf-8"))
                        count += 1
                        deleted_at_epoch_us = sort_key[0]
                        self._connection.execute(
                            "INSERT INTO event_tombstones(tenant_id, event_id, deleted_at_epoch_us) "
                            "VALUES (?, ?, ?) ON CONFLICT(tenant_id, event_id) DO UPDATE SET "
                            "deleted_at_epoch_us = MAX(event_tombstones.deleted_at_epoch_us, "
                            "excluded.deleted_at_epoch_us)",
                            (target_tenant_id, event_id, deleted_at_epoch_us),
                        )
                        cursor = self._connection.execute(
                            "DELETE FROM events WHERE tenant_id = ? AND event_id = ?",
                            (target_tenant_id, event_id),
                        )
                        deleted_events += cursor.rowcount
                    if count != manifest["recordCount"] or digest.hexdigest() != manifest["sha256"]:
                        raise ValueError("tombstone count or checksum mismatch")
                    self._connection.commit()
                except Exception:
                    self._connection.rollback()
                    raise
        return {
            "tenantId": target_tenant_id,
            "tombstones": count,
            "deletedEvents": deleted_events,
        }

    def import_tenant_archive(
        self, actor: Principal, archive_path: str | Path, target_tenant_id: str
    ) -> dict[str, int | str]:
        """Import an archive only into its original tenant, atomically and idempotently."""
        self._require_archive_permission(actor, target_tenant_id, "events:import")
        if not isinstance(target_tenant_id, str) or not _EVENT_ID.fullmatch(target_tenant_id):
            raise ValueError("invalid target_tenant_id")
        inserted = 0
        duplicates = 0
        tombstoned = 0
        digest = hashlib.sha256()
        count = 0
        seen: set[str] = set()
        previous_sort_key: tuple[int, str] | None = None
        with open(Path(archive_path).expanduser(), "r", encoding="utf-8", newline="") as archive:
            manifest_line = archive.readline()
            if not manifest_line.endswith("\n"):
                raise ValueError("archive manifest is truncated")
            manifest = _parse_archive_manifest(manifest_line)
            if manifest["tenantId"] != target_tenant_id:
                raise ValueError("cross-tenant archive import is prohibited")
            with self._lock:
                self._connection.execute("BEGIN IMMEDIATE")
                try:
                    for line in archive:
                        if not line.endswith("\n"):
                            raise ValueError("archive record is truncated")
                        record, canonical, sort_key = _parse_archive_record(line)
                        event_id = record["eventId"]
                        decision_record = record["decisionRecord"]
                        if event_id in seen:
                            raise ValueError("archive contains a duplicate event ID")
                        if previous_sort_key is not None and sort_key < previous_sort_key:
                            raise ValueError("archive records are not in canonical event order")
                        seen.add(event_id)
                        previous_sort_key = sort_key
                        digest.update(canonical.encode("utf-8"))
                        count += 1
                        payload = json.dumps(
                            decision_record, sort_keys=True, separators=(",", ":")
                        )
                        tombstone = self._connection.execute(
                            "SELECT 1 FROM event_tombstones WHERE tenant_id = ? AND event_id = ?",
                            (target_tenant_id, event_id),
                        ).fetchone()
                        if tombstone is not None:
                            tombstoned += 1
                            continue
                        existing = self._connection.execute(
                            "SELECT payload FROM events WHERE tenant_id = ? AND event_id = ?",
                            (target_tenant_id, event_id),
                        ).fetchone()
                        if existing is not None:
                            if existing[0] != payload:
                                raise ValueError(
                                    "archive event conflicts with existing tenant data"
                                )
                            duplicates += 1
                            continue
                        policy = decision_record["policyContext"]
                        decision = decision_record["decision"]
                        self._connection.execute(
                            "INSERT INTO events(tenant_id, event_id, policy_id, decision_result, "
                            "occurred_at, occurred_at_epoch_us, payload) "
                            "VALUES (?, ?, ?, ?, ?, ?, ?)",
                            (
                                target_tenant_id,
                                event_id,
                                policy["policyId"],
                                decision["result"],
                                decision_record["occurredAt"],
                                _timestamp_to_epoch_us(decision_record["occurredAt"]),
                                payload,
                            ),
                        )
                        inserted += 1
                    if (
                        count != manifest["recordCount"]
                        or digest.hexdigest() != manifest["sha256"]
                    ):
                        raise ValueError("archive count or checksum mismatch")
                    self._connection.commit()
                except Exception:
                    self._connection.rollback()
                    raise
        return {
            "tenantId": target_tenant_id,
            "inserted": inserted,
            "duplicates": duplicates,
            "tombstoned": tombstoned,
        }

    def apply_retention_policy(
        self,
        tenant_id: str,
        policy: TenantRetentionPolicy,
        *,
        now: datetime | None = None,
    ) -> int:
        """Apply one caller-configured tenant retention policy.

        This is a trusted maintenance primitive, not an HTTP endpoint. Policy
        storage, scheduling, actor authorization, and audit belong to the
        deployment control plane. Disabled policies are a no-op.
        """
        if not isinstance(policy, TenantRetentionPolicy):
            raise TypeError("policy must be a TenantRetentionPolicy")
        if not policy.enabled:
            return 0
        return self.delete_before(tenant_id, policy.cutoff(now))

    def delete_before(self, tenant_id: str, occurred_before: str) -> int:
        """Delete only this tenant's events older than an offset-aware cutoff.

        This is a trusted maintenance primitive, not an HTTP endpoint. A caller
        exposing it remotely must add a dedicated authorization and audit path.
        """
        cutoff_epoch_us = _timestamp_to_epoch_us(occurred_before)
        deleted_at_epoch_us = _timestamp_to_epoch_us(
            datetime.now(timezone.utc).isoformat(timespec="microseconds").replace("+00:00", "Z")
        )
        with self._lock:
            self._connection.execute("BEGIN IMMEDIATE")
            try:
                rows = self._connection.execute(
                    "SELECT event_id FROM events WHERE tenant_id = ? AND occurred_at_epoch_us < ?",
                    (tenant_id, cutoff_epoch_us),
                ).fetchall()
                self._connection.executemany(
                    "INSERT INTO event_tombstones(tenant_id, event_id, deleted_at_epoch_us) "
                    "VALUES (?, ?, ?) ON CONFLICT(tenant_id, event_id) DO UPDATE SET "
                    "deleted_at_epoch_us = MAX(event_tombstones.deleted_at_epoch_us, "
                    "excluded.deleted_at_epoch_us)",
                    [(tenant_id, row[0], deleted_at_epoch_us) for row in rows],
                )
                cursor = self._connection.execute(
                    "DELETE FROM events WHERE tenant_id = ? AND occurred_at_epoch_us < ?",
                    (tenant_id, cutoff_epoch_us),
                )
                self._connection.commit()
                return cursor.rowcount
            except Exception:
                self._connection.rollback()
                raise

    def backup_to(self, destination_path: str | Path) -> None:
        """Write a consistent, integrity-checked snapshot without overwriting."""
        with self._lock:
            _atomic_backup(self._connection, destination_path)

    @classmethod
    def restore_from(
        cls, backup_path: str | Path, destination_path: str | Path
    ) -> "SQLiteEventStore":
        """Restore a verified tenant-scoped backup to a new database path."""
        source_path = Path(backup_path).expanduser()
        destination = Path(destination_path).expanduser()
        if not source_path.is_file():
            raise FileNotFoundError(source_path)
        if source_path.resolve() == destination.resolve():
            raise ValueError("restore destination must differ from backup source")
        source = sqlite3.connect(f"{source_path.resolve().as_uri()}?mode=ro", uri=True)
        try:
            _atomic_backup(source, destination)
        finally:
            source.close()
        return cls(str(destination))

    def health(self) -> bool:
        try:
            with self._lock:
                self._connection.execute("SELECT 1").fetchone()
            return True
        except sqlite3.Error:
            return False

    def close(self) -> None:
        with self._lock:
            self._connection.close()
