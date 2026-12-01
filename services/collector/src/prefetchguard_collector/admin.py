"""Out-of-band bootstrap commands for the optional collector grant registry."""

from __future__ import annotations

import argparse
import os
import stat
import sys
from pathlib import Path

from .grant_registry import SQLiteGrantRegistry


def issue_bootstrap_token(database_path: str, token_file: str | Path) -> None:
    """Write a one-time bootstrap token to a new owner-only file."""
    target = Path(token_file).expanduser()
    if target.exists() or target.is_symlink():
        raise FileExistsError(target)
    if not target.parent.is_dir():
        raise FileNotFoundError(target.parent)

    descriptor = os.open(
        target,
        os.O_WRONLY | os.O_CREAT | os.O_EXCL,
        0o600,
    )
    registry = SQLiteGrantRegistry(database_path)
    try:
        token = registry.issue_bootstrap_token()
        with os.fdopen(descriptor, "w", encoding="utf-8") as stream:
            descriptor = -1
            stream.write(token + "\n")
            stream.flush()
            os.fsync(stream.fileno())
    except Exception:
        if descriptor >= 0:
            os.close(descriptor)
        try:
            target.unlink()
        except FileNotFoundError:
            pass
        raise
    finally:
        registry.close()


def _read_owner_only_token(token_file: str | Path) -> str:
    target = Path(token_file).expanduser()
    if target.is_symlink():
        raise PermissionError("bootstrap token file must not be a symlink")
    flags = os.O_RDONLY | getattr(os, "O_NOFOLLOW", 0)
    descriptor = os.open(target, flags)
    try:
        metadata = os.fstat(descriptor)
        if not stat.S_ISREG(metadata.st_mode):
            raise PermissionError("bootstrap token must be a regular file")
        if os.name == "posix":
            if metadata.st_uid != os.getuid():
                raise PermissionError(
                    "bootstrap token file must be owned by the current user"
                )
            if stat.S_IMODE(metadata.st_mode) & 0o077:
                raise PermissionError("bootstrap token file permissions must be 0600")
        with os.fdopen(descriptor, "r", encoding="utf-8") as stream:
            descriptor = -1
            token = stream.read().strip()
    finally:
        if descriptor >= 0:
            os.close(descriptor)
    if not token:
        raise PermissionError("bootstrap token file is empty")
    return token


def bootstrap_admin_from_file(
    database_path: str,
    token_file: str | Path,
    *,
    issuer: str,
    subject: str,
    tenant_id: str,
    role: str,
) -> bool:
    """Consume the protected token file; remove it only after committed bootstrap."""
    token = _read_owner_only_token(token_file)
    registry = SQLiteGrantRegistry(database_path)
    try:
        changed = registry.bootstrap_admin(
            token, issuer, subject, tenant_id, role
        )
    finally:
        registry.close()
    Path(token_file).expanduser().unlink()
    return changed


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--database",
        default=os.environ.get(
            "PREFETCHGUARD_GRANTS_DB", "prefetchguard-grants.sqlite3"
        ),
        help="grant-registry SQLite database path",
    )
    subparsers = parser.add_subparsers(dest="command", required=True)

    issue = subparsers.add_parser(
        "issue-bootstrap-token",
        help="create a one-time bootstrap token in a new 0600 file",
    )
    issue.add_argument("--token-file", required=True)

    bootstrap = subparsers.add_parser(
        "bootstrap-admin",
        help="consume a one-time token file and seed the first administrator",
    )
    bootstrap.add_argument("--token-file", required=True)

    args = parser.parse_args(argv)
    try:
        if args.command == "issue-bootstrap-token":
            issue_bootstrap_token(args.database, args.token_file)
            print("One-time bootstrap token created in the protected token file.")
            return 0

        issuer = input("OIDC issuer (HTTPS URL): ").strip()
        subject = input("Verified administrator subject: ").strip()
        tenant_id = input("Control-plane tenant ID: ").strip()
        role = input("Administrator role name: ").strip()
        bootstrap_admin_from_file(
            args.database,
            args.token_file,
            issuer=issuer,
            subject=subject,
            tenant_id=tenant_id,
            role=role,
        )
        print("Initial administrator bootstrap committed; token file consumed.")
        return 0
    except (OSError, RuntimeError, ValueError) as exc:
        print(f"Bootstrap failed: {exc.__class__.__name__}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
