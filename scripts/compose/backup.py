#!/usr/bin/env python3
"""Export and verify a live Compose Collector SQLite backup.

Run from the repository root:
    python3 scripts/compose/backup.py --output ./backups/prefetchguard.sqlite3
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import sqlite3
import subprocess
import sys
import tempfile
import uuid
from pathlib import Path
from urllib.parse import quote

ROOT = Path(__file__).resolve().parents[2]
DEFAULT_COMPOSE = ROOT / "deploy/compose/compose.yaml"
DEFAULT_ENV = ROOT / "deploy/compose/.env"

REMOTE_BACKUP = """import sqlite3, sys
source = sqlite3.connect('/data/events.sqlite3', timeout=10)
target = sqlite3.connect(sys.argv[1], timeout=10)
try:
    source.backup(target)
    result = target.execute('PRAGMA integrity_check').fetchone()[0]
    if result != 'ok':
        raise SystemExit('backup integrity_check failed: ' + str(result))
finally:
    target.close()
    source.close()
"""


def compose_command(compose_file: Path, env_file: Path, *args: str) -> list[str]:
    return [
        "docker",
        "compose",
        "--env-file",
        str(env_file),
        "-f",
        str(compose_file),
        *args,
    ]


def verify_backup(path: Path) -> dict:
    """Open a copied SQLite backup read-only and return integrity metadata."""
    uri = path.resolve().as_uri() + "?mode=ro"
    connection = sqlite3.connect(uri, uri=True)
    try:
        integrity = connection.execute("PRAGMA integrity_check").fetchone()[0]
        if integrity != "ok":
            raise RuntimeError(f"SQLite integrity_check failed: {integrity}")
        page_count = connection.execute("PRAGMA page_count").fetchone()[0]
        user_version = connection.execute("PRAGMA user_version").fetchone()[0]
    finally:
        connection.close()

    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(chunk)
    return {
        "integrity": integrity,
        "sha256": digest.hexdigest(),
        "size_bytes": path.stat().st_size,
        "page_count": page_count,
        "user_version": user_version,
    }


def publish_without_overwrite(temporary: Path, destination: Path) -> None:
    """Atomically publish on the same filesystem without replacing a file."""
    os.link(temporary, destination)
    temporary.unlink()


def export_backup(
    destination: Path,
    compose_file: Path = DEFAULT_COMPOSE,
    env_file: Path = DEFAULT_ENV,
) -> dict:
    destination = destination.expanduser().absolute()
    compose_file = compose_file.expanduser().resolve()
    env_file = env_file.expanduser().resolve()
    if destination.exists():
        raise FileExistsError(f"Refusing to overwrite existing backup: {destination}")
    if not compose_file.is_file():
        raise FileNotFoundError(f"Compose file not found: {compose_file}")
    if not env_file.is_file():
        raise FileNotFoundError(
            f"Compose env file not found: {env_file}. Copy deploy/compose/.env.example first."
        )
    if not destination.parent.is_dir():
        raise FileNotFoundError(f"Output directory does not exist: {destination.parent}")

    token = uuid.uuid4().hex
    remote_path = f"/data/.prefetchguard-backup-{token}.sqlite3"
    local_fd, local_name = tempfile.mkstemp(
        prefix=f".{destination.name}.", suffix=".tmp", dir=destination.parent
    )
    os.close(local_fd)
    temporary = Path(local_name)
    os.chmod(temporary, 0o600)
    base = compose_command(compose_file, env_file)
    remote_created = False
    try:
        remote_created = True
        subprocess.run(
            [*base, "exec", "-T", "collector", "python", "-c", REMOTE_BACKUP, remote_path],
            cwd=ROOT,
            check=True,
        )
        subprocess.run(
            [*base, "cp", f"collector:{remote_path}", str(temporary)],
            cwd=ROOT,
            check=True,
        )
        os.chmod(temporary, 0o600)
        metadata = verify_backup(temporary)
        publish_without_overwrite(temporary, destination)
        return {
            "backup": str(destination),
            "status": "verified",
            **metadata,
        }
    finally:
        temporary.unlink(missing_ok=True)
        if remote_created:
            subprocess.run(
                [
                    *base,
                    "exec",
                    "-T",
                    "collector",
                    "python",
                    "-c",
                    "import pathlib,sys; pathlib.Path(sys.argv[1]).unlink(missing_ok=True)",
                    remote_path,
                ],
                cwd=ROOT,
                check=False,
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
            )


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Create and verify an online SQLite backup from the Compose Collector."
    )
    parser.add_argument("--output", required=True, type=Path, help="New local backup file path")
    parser.add_argument("--compose-file", type=Path, default=DEFAULT_COMPOSE)
    parser.add_argument("--env-file", type=Path, default=DEFAULT_ENV)
    args = parser.parse_args()
    try:
        report = export_backup(args.output, args.compose_file, args.env_file)
    except (OSError, RuntimeError, subprocess.CalledProcessError) as error:
        print(f"backup failed: {error}", file=sys.stderr)
        return 1
    print(json.dumps(report, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
