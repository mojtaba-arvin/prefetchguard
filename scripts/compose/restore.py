#!/usr/bin/env python3
"""Restore a verified SQLite backup into the single-node Compose Collector.

Run from the repository root:
    python3 scripts/compose/restore.py --input ./backups/prefetchguard.sqlite3
"""

from __future__ import annotations

import argparse
import json
import sqlite3
import subprocess
import sys
import uuid
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from scripts.compose.backup import (  # noqa: E402, I001
    DEFAULT_COMPOSE,
    DEFAULT_ENV,
    compose_command,
    verify_backup,
)

REMOTE_RESTORE = """import json, os, pathlib, sqlite3, sys
backup_path, token, database_path = sys.argv[1], sys.argv[2], sys.argv[3]
database = pathlib.Path(database_path)
rollback = database.parent / f'{database.name}.pre-restore-{token}.sqlite3'
staged = database.parent / f'.{database.name}.restore-{token}.tmp'

def check(path):
    connection = sqlite3.connect(path)
    try:
        result = connection.execute('PRAGMA integrity_check').fetchone()[0]
        if result != 'ok':
            raise RuntimeError(f'integrity_check failed for {path}: {result}')
    finally:
        connection.close()

try:
    source = sqlite3.connect(pathlib.Path(backup_path).as_uri() + '?mode=ro', uri=True)
    try:
        result = source.execute('PRAGMA integrity_check').fetchone()[0]
        if result != 'ok':
            raise RuntimeError('input backup failed integrity_check: ' + str(result))
        target = sqlite3.connect(staged)
        try:
            source.backup(target)
        finally:
            target.close()
    finally:
        source.close()
    check(staged)
    os.chmod(staged, 0o600)

    had_database = database.is_file()
    if had_database:
        current = sqlite3.connect(database)
        snapshot = sqlite3.connect(rollback)
        try:
            current.backup(snapshot)
        finally:
            snapshot.close()
            current.close()
        check(rollback)

    try:
        for suffix in ('-wal', '-shm'):
            pathlib.Path(str(database) + suffix).unlink(missing_ok=True)
        os.replace(staged, database)
        check(database)
    except BaseException:
        # The independent snapshot is the recovery source if publication or
        # post-publication verification fails at any point.
        if had_database and rollback.exists():
            recovery = database.parent / f'.{database.name}.rollback-{token}.tmp'
            try:
                old = sqlite3.connect(rollback)
                restored = sqlite3.connect(recovery)
                try:
                    old.backup(restored)
                finally:
                    restored.close()
                    old.close()
                check(recovery)
                for suffix in ('-wal', '-shm'):
                    pathlib.Path(str(database) + suffix).unlink(missing_ok=True)
                os.replace(recovery, database)
            finally:
                recovery.unlink(missing_ok=True)
        elif not had_database:
            database.unlink(missing_ok=True)
        raise

    print(json.dumps({
        'status': 'restored',
        'integrity': 'ok',
        'rollback_snapshot': str(rollback) if had_database else None,
        'rollback_snapshot_integrity': 'ok' if had_database else None,
    }, sort_keys=True))
finally:
    staged.unlink(missing_ok=True)
"""


def collector_was_running(base: list[str]) -> bool:
    """Return whether Compose reports the collector as running before restore."""
    result = subprocess.run(
        [*base, "ps", "--status", "running", "--services", "collector"],
        cwd=ROOT,
        check=True,
        capture_output=True,
        text=True,
    )
    return "collector" in result.stdout.splitlines()


def restore_backup(
    source: Path,
    compose_file: Path = DEFAULT_COMPOSE,
    env_file: Path = DEFAULT_ENV,
) -> dict:
    """Restore a verified input backup and retain a pre-restore snapshot."""
    source = source.expanduser().resolve()
    compose_file = compose_file.expanduser().resolve()
    env_file = env_file.expanduser().resolve()
    if not source.is_file():
        raise FileNotFoundError(f"Backup file not found: {source}")
    if not compose_file.is_file():
        raise FileNotFoundError(f"Compose file not found: {compose_file}")
    if not env_file.is_file():
        raise FileNotFoundError(
            f"Compose env file not found: {env_file}. Copy deploy/compose/.env.example first."
        )

    # Verify the exact host file before stopping the service.
    source_metadata = verify_backup(source)
    token = uuid.uuid4().hex
    remote_source = "/tmp/prefetchguard-restore.sqlite3"
    base = compose_command(compose_file, env_file)
    was_running = collector_was_running(base)
    stopped = False
    try:
        # Set before invoking stop so a partial stop failure can be recovered.
        stopped = True
        subprocess.run([*base, "stop", "collector"], cwd=ROOT, check=True)
        result = subprocess.run(
            [
                *base,
                "run",
                "--rm",
                "--no-deps",
                "-T",
                "--entrypoint",
                "python",
                "-v",
                f"{source}:{remote_source}:ro",
                "collector",
                "-c",
                REMOTE_RESTORE,
                remote_source,
                token,
                "/data/events.sqlite3",
            ],
            cwd=ROOT,
            check=True,
            capture_output=True,
            text=True,
        )
        lines = [line for line in result.stdout.splitlines() if line.strip()]
        if not lines:
            raise RuntimeError("Restore container returned no JSON result")
        remote_report = json.loads(lines[-1])
        if remote_report.get("status") != "restored" or remote_report.get("integrity") != "ok":
            raise RuntimeError("Restore container did not confirm an integrity-checked restore")
        return {
            "input_backup": str(source),
            "input_sha256": source_metadata["sha256"],
            "input_size_bytes": source_metadata["size_bytes"],
            **remote_report,
        }
    finally:
        if stopped and was_running:
            subprocess.run([*base, "start", "collector"], cwd=ROOT, check=True)


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Restore a verified SQLite backup into the Compose Collector."
    )
    parser.add_argument("--input", required=True, type=Path, help="Existing verified SQLite backup")
    parser.add_argument("--compose-file", type=Path, default=DEFAULT_COMPOSE)
    parser.add_argument("--env-file", type=Path, default=DEFAULT_ENV)
    args = parser.parse_args()
    try:
        report = restore_backup(args.input, args.compose_file, args.env_file)
    except (
        OSError,
        RuntimeError,
        ValueError,
        sqlite3.DatabaseError,
        subprocess.CalledProcessError,
    ) as error:
        print(f"restore failed: {error}", file=sys.stderr)
        return 1
    print(json.dumps(report, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
