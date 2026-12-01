"""Durable, tenant-scoped grant and token-revocation registry."""

from __future__ import annotations

import hashlib
import hmac
import os
import re
import secrets
import sqlite3
import tempfile
from datetime import datetime, timezone
from pathlib import Path
from threading import RLock
from typing import Any

from .auth import Principal
from .oidc import TenantGrant

_IDENTIFIER = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._:-]{0,127}$")
_ADMIN_PERMISSION = "identity:admin"


def _digest(value: str) -> str:
    return hashlib.sha256(value.encode("utf-8")).hexdigest()


def _principal_key(issuer: str, subject: str) -> str:
    return _digest(f"{issuer}\0{subject}")


def _issuer_key(issuer: str) -> str:
    return _digest(issuer)


def _token_key(issuer: str, token_id: str) -> str:
    return _digest(f"{issuer}\0{token_id}")


def _atomic_registry_backup(
    source: sqlite3.Connection, destination_path: str | Path
) -> None:
    destination = Path(destination_path).expanduser()
    if str(destination) == ":memory:":
        raise ValueError("backup destination must be a filesystem path")
    if destination.exists():
        raise FileExistsError(destination)
    if not destination.parent.is_dir():
        raise FileNotFoundError(destination.parent)
    integrity = source.execute("PRAGMA integrity_check").fetchone()
    version = source.execute("PRAGMA user_version").fetchone()[0]
    if not integrity or integrity[0] != "ok" or version != 1:
        raise sqlite3.DatabaseError("grant registry is not a valid version-1 database")
    required_tables = {
        "principal_status",
        "tenant_role_grants",
        "revoked_tokens",
        "grant_audit",
        "bootstrap_state",
    }
    tables = {
        row[0]
        for row in source.execute(
            "SELECT name FROM sqlite_master WHERE type = 'table'"
        ).fetchall()
    }
    if not required_tables.issubset(tables):
        raise sqlite3.DatabaseError("grant registry schema is incomplete")

    descriptor, temporary_path = tempfile.mkstemp(
        prefix=f".{destination.name}.", suffix=".tmp", dir=destination.parent
    )
    os.close(descriptor)
    try:
        target = sqlite3.connect(temporary_path)
        try:
            source.backup(target)
            copied_integrity = target.execute("PRAGMA integrity_check").fetchone()
            copied_version = target.execute("PRAGMA user_version").fetchone()[0]
            if (
                not copied_integrity
                or copied_integrity[0] != "ok"
                or copied_version != 1
            ):
                raise sqlite3.DatabaseError("grant registry backup failed validation")
        finally:
            target.close()
        os.link(temporary_path, destination)
    finally:
        try:
            os.unlink(temporary_path)
        except FileNotFoundError:
            pass


class SQLiteGrantRegistry:
    """Trusted grant resolver and admin service backed by a separate SQLite DB.

    Admin mutations require a trusted Principal with identity:admin. This class
    is an internal service, not an HTTP router; callers must authenticate the
    actor before invoking administrative methods.
    """

    def __init__(self, database_path: str = "prefetchguard-grants.sqlite3") -> None:
        self.database_path = database_path
        self._lock = RLock()
        self._connection = sqlite3.connect(
            database_path, check_same_thread=False, timeout=5.0
        )
        self._connection.execute("PRAGMA busy_timeout = 5000")
        version = self._connection.execute("PRAGMA user_version").fetchone()[0]
        if version not in (0, 1):
            self._connection.close()
            raise RuntimeError(f"unsupported grant registry schema version: {version}")
        if database_path != ":memory:":
            self._connection.execute("PRAGMA journal_mode = WAL")
        self._initialize_schema()
        self._connection.execute("PRAGMA user_version = 1")
        self._connection.commit()

    def _initialize_schema(self) -> None:
        self._connection.executescript(
            """
            CREATE TABLE IF NOT EXISTS principal_status (
                principal_key TEXT PRIMARY KEY,
                disabled INTEGER NOT NULL DEFAULT 0 CHECK (disabled IN (0, 1))
            );
            CREATE TABLE IF NOT EXISTS tenant_role_grants (
                principal_key TEXT NOT NULL,
                tenant_id TEXT NOT NULL,
                role TEXT NOT NULL,
                PRIMARY KEY (principal_key, tenant_id, role)
            );
            CREATE INDEX IF NOT EXISTS idx_tenant_role_grants_principal
                ON tenant_role_grants(principal_key, tenant_id);
            CREATE TABLE IF NOT EXISTS revoked_tokens (
                issuer_key TEXT NOT NULL,
                token_key TEXT NOT NULL,
                PRIMARY KEY (issuer_key, token_key)
            );
            CREATE TABLE IF NOT EXISTS bootstrap_state (
                singleton_id INTEGER PRIMARY KEY CHECK (singleton_id = 1),
                token_hash TEXT NOT NULL,
                consumed INTEGER NOT NULL DEFAULT 0 CHECK (consumed IN (0, 1)),
                consumed_at TEXT
            );
            CREATE TABLE IF NOT EXISTS grant_audit (
                audit_id INTEGER PRIMARY KEY AUTOINCREMENT,
                action TEXT NOT NULL,
                actor_principal_id TEXT NOT NULL,
                target_principal_key TEXT,
                tenant_id TEXT,
                role TEXT,
                token_key TEXT,
                occurred_at TEXT NOT NULL
            );
            """
        )

    @staticmethod
    def _validate_issuer(issuer: str) -> None:
        if not isinstance(issuer, str) or not issuer.startswith("https://"):
            raise ValueError("issuer must be an HTTPS identifier")

    @classmethod
    def _validate_identity(cls, issuer: str, subject: str) -> None:
        cls._validate_issuer(issuer)
        if not isinstance(subject, str) or not subject:
            raise ValueError("subject must be non-empty")

    @staticmethod
    def _validate_tenant_role(tenant_id: str, role: str) -> None:
        if not isinstance(tenant_id, str) or not _IDENTIFIER.fullmatch(tenant_id):
            raise ValueError("invalid tenant_id")
        if not isinstance(role, str) or not _IDENTIFIER.fullmatch(role):
            raise ValueError("invalid role")

    @staticmethod
    def _require_admin(actor: Principal) -> None:
        if not isinstance(actor, Principal) or not actor.allows(_ADMIN_PERMISSION):
            raise PermissionError("identity administration permission required")

    @staticmethod
    def _self_target(actor: Principal, issuer: str, subject: str) -> bool:
        return actor.principal_id == "oidc-" + _principal_key(issuer, subject)

    def _audit(
        self,
        action: str,
        actor: Principal | str,
        target_key: str | None = None,
        tenant_id: str | None = None,
        role: str | None = None,
        token_key: str | None = None,
    ) -> None:
        occurred_at = (
            datetime.now(timezone.utc).isoformat(timespec="microseconds").replace("+00:00", "Z")
        )
        self._connection.execute(
            """
            INSERT INTO grant_audit(
                action, actor_principal_id, target_principal_key,
                tenant_id, role, token_key, occurred_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?)
            """,
            (
                action,
                actor.principal_id if isinstance(actor, Principal) else actor,
                target_key,
                tenant_id,
                role,
                token_key,
                occurred_at,
            ),
        )

    def grant_role(
        self, actor: Principal, issuer: str, subject: str, tenant_id: str, role: str
    ) -> bool:
        """Grant a role to another principal; self-grant is prohibited."""
        self._require_admin(actor)
        self._validate_identity(issuer, subject)
        self._validate_tenant_role(tenant_id, role)
        target_key = _principal_key(issuer, subject)
        if self._self_target(actor, issuer, subject):
            raise PermissionError("self-grant is prohibited")
        with self._lock:
            self._connection.execute("BEGIN IMMEDIATE")
            try:
                self._connection.execute(
                    "INSERT OR IGNORE INTO principal_status(principal_key, disabled) "
                    "VALUES (?, 0)",
                    (target_key,),
                )
                cursor = self._connection.execute(
                    "INSERT OR IGNORE INTO tenant_role_grants("
                    "principal_key, tenant_id, role) "
                    "VALUES (?, ?, ?)",
                    (target_key, tenant_id, role),
                )
                if cursor.rowcount:
                    self._audit("grant_role", actor, target_key, tenant_id, role)
                self._connection.commit()
                return cursor.rowcount == 1
            except Exception:
                self._connection.rollback()
                raise

    def revoke_role(
        self, actor: Principal, issuer: str, subject: str, tenant_id: str, role: str
    ) -> bool:
        """Revoke one tenant role; repeated revocation is idempotent."""
        self._require_admin(actor)
        self._validate_identity(issuer, subject)
        self._validate_tenant_role(tenant_id, role)
        target_key = _principal_key(issuer, subject)
        with self._lock:
            self._connection.execute("BEGIN IMMEDIATE")
            try:
                cursor = self._connection.execute(
                    "DELETE FROM tenant_role_grants "
                    "WHERE principal_key = ? AND tenant_id = ? AND role = ?",
                    (target_key, tenant_id, role),
                )
                if cursor.rowcount:
                    self._audit("revoke_role", actor, target_key, tenant_id, role)
                self._connection.commit()
                return cursor.rowcount == 1
            except Exception:
                self._connection.rollback()
                raise

    def disable_principal(self, actor: Principal, issuer: str, subject: str) -> bool:
        """Disable a principal across all tenants."""
        self._require_admin(actor)
        self._validate_identity(issuer, subject)
        target_key = _principal_key(issuer, subject)
        with self._lock:
            self._connection.execute("BEGIN IMMEDIATE")
            try:
                cursor = self._connection.execute(
                    """
                    INSERT INTO principal_status(principal_key, disabled) VALUES (?, 1)
                    ON CONFLICT(principal_key) DO UPDATE SET disabled = 1
                    WHERE disabled != 1
                    """,
                    (target_key,),
                )
                if cursor.rowcount:
                    self._audit("disable_principal", actor, target_key)
                self._connection.commit()
                return cursor.rowcount == 1
            except Exception:
                self._connection.rollback()
                raise

    def enable_principal(self, actor: Principal, issuer: str, subject: str) -> bool:
        """Re-enable a principal without restoring any previously revoked grants."""
        self._require_admin(actor)
        self._validate_identity(issuer, subject)
        target_key = _principal_key(issuer, subject)
        with self._lock:
            self._connection.execute("BEGIN IMMEDIATE")
            try:
                cursor = self._connection.execute(
                    """
                    INSERT INTO principal_status(principal_key, disabled) VALUES (?, 0)
                    ON CONFLICT(principal_key) DO UPDATE SET disabled = 0
                    WHERE disabled != 0
                    """,
                    (target_key,),
                )
                if cursor.rowcount:
                    self._audit("enable_principal", actor, target_key)
                self._connection.commit()
                return cursor.rowcount == 1
            except Exception:
                self._connection.rollback()
                raise

    def revoke_token(
        self, actor: Principal, issuer: str, token_id: str
    ) -> bool:
        """Revoke a token ID without storing the raw identifier."""
        self._require_admin(actor)
        self._validate_issuer(issuer)
        if not isinstance(token_id, str) or not token_id:
            raise ValueError("token_id must be non-empty")
        issuer_key = _issuer_key(issuer)
        token_key = _token_key(issuer, token_id)
        with self._lock:
            self._connection.execute("BEGIN IMMEDIATE")
            try:
                cursor = self._connection.execute(
                    "INSERT OR IGNORE INTO revoked_tokens(issuer_key, token_key) VALUES (?, ?)",
                    (issuer_key, token_key),
                )
                if cursor.rowcount:
                    self._audit("revoke_token", actor, token_key=token_key)
                self._connection.commit()
                return cursor.rowcount == 1
            except Exception:
                self._connection.rollback()
                raise


    def issue_bootstrap_token(self) -> str:
        """Issue a one-time bootstrap secret from a trusted local control-plane process."""
        token = secrets.token_urlsafe(32)
        token_hash = _digest(token)
        with self._lock:
            self._connection.execute("BEGIN IMMEDIATE")
            try:
                populated = self._connection.execute(
                    "SELECT EXISTS(SELECT 1 FROM principal_status) OR "
                    "EXISTS(SELECT 1 FROM tenant_role_grants)"
                ).fetchone()[0]
                if populated:
                    raise RuntimeError("bootstrap is only available before the first grant")
                state = self._connection.execute(
                    "SELECT consumed FROM bootstrap_state WHERE singleton_id = 1"
                ).fetchone()
                if state is not None and state[0] == 1:
                    raise RuntimeError("grant registry bootstrap has already been consumed")
                self._connection.execute(
                    "INSERT INTO bootstrap_state(singleton_id, token_hash, consumed) "
                    "VALUES (1, ?, 0) ON CONFLICT(singleton_id) DO UPDATE "
                    "SET token_hash = excluded.token_hash",
                    (token_hash,),
                )
                self._audit("bootstrap_token_issued", "filesystem-bootstrap")
                self._connection.commit()
            except Exception:
                self._connection.rollback()
                raise
        return token

    def bootstrap_admin(
        self, token: str, issuer: str, subject: str, tenant_id: str, role: str
    ) -> bool:
        """Consume the one-time local bootstrap token to seed the first admin role."""
        if not isinstance(token, str) or not token:
            raise PermissionError("valid bootstrap token required")
        self._validate_identity(issuer, subject)
        self._validate_tenant_role(tenant_id, role)
        target_key = _principal_key(issuer, subject)
        token_hash = _digest(token)
        with self._lock:
            self._connection.execute("BEGIN IMMEDIATE")
            try:
                state = self._connection.execute(
                    "SELECT token_hash, consumed FROM bootstrap_state WHERE singleton_id = 1"
                ).fetchone()
                if (
                    state is None
                    or state[1] != 0
                    or not hmac.compare_digest(state[0], token_hash)
                ):
                    raise PermissionError("valid unused bootstrap token required")
                populated = self._connection.execute(
                    "SELECT EXISTS(SELECT 1 FROM principal_status) OR "
                    "EXISTS(SELECT 1 FROM tenant_role_grants)"
                ).fetchone()[0]
                if populated:
                    raise RuntimeError("bootstrap is only available before the first grant")
                self._connection.execute(
                    "INSERT INTO principal_status(principal_key, disabled) VALUES (?, 0)",
                    (target_key,),
                )
                self._connection.execute(
                    "INSERT INTO tenant_role_grants(principal_key, tenant_id, role) "
                    "VALUES (?, ?, ?)",
                    (target_key, tenant_id, role),
                )
                consumed_at = (
                    datetime.now(timezone.utc)
                    .isoformat(timespec="microseconds")
                    .replace("+00:00", "Z")
                )
                self._connection.execute(
                    "UPDATE bootstrap_state SET consumed = 1, consumed_at = ? "
                    "WHERE singleton_id = 1",
                    (consumed_at,),
                )
                self._audit(
                    "bootstrap_admin", "filesystem-bootstrap", target_key, tenant_id, role
                )
                self._connection.commit()
                return True
            except Exception:
                self._connection.rollback()
                raise


    def _apply_break_glass_admin(
        self,
        payload: dict[str, str],
        approver_key_ids: tuple[str, ...],
        allowed_admin_roles: frozenset[str],
    ) -> bool:
        """Apply an already verified offline approval; never exposed over HTTP."""
        if (
            not isinstance(payload, dict)
            or set(payload)
            != {
                "nonce",
                "issuedAt",
                "expiresAt",
                "issuer",
                "subject",
                "tenantId",
                "role",
                "incidentId",
            }
            or not isinstance(approver_key_ids, tuple)
            or len(approver_key_ids) < 2
            or len(set(approver_key_ids)) != len(approver_key_ids)
            or not isinstance(allowed_admin_roles, frozenset)
            or payload.get("role") not in allowed_admin_roles
        ):
            raise ValueError("invalid verified recovery request")
        issuer = payload["issuer"]
        subject = payload["subject"]
        tenant_id = payload["tenantId"]
        role = payload["role"]
        self._validate_identity(issuer, subject)
        self._validate_tenant_role(tenant_id, role)
        target_key = _principal_key(issuer, subject)
        placeholders = ",".join("?" for _ in allowed_admin_roles)
        with self._lock:
            self._connection.execute("BEGIN IMMEDIATE")
            try:
                existing_admin = self._connection.execute(
                    "SELECT 1 FROM tenant_role_grants AS grants "
                    "LEFT JOIN principal_status AS status "
                    "ON status.principal_key = grants.principal_key "
                    f"WHERE grants.role IN ({placeholders}) "
                    "AND COALESCE(status.disabled, 0) = 0 LIMIT 1",
                    tuple(sorted(allowed_admin_roles)),
                ).fetchone()
                if existing_admin is not None:
                    raise RuntimeError(
                        "break-glass recovery is prohibited "
                        "while an active admin exists"
                    )
                target_status = self._connection.execute(
                    "SELECT disabled FROM principal_status WHERE principal_key = ?",
                    (target_key,),
                ).fetchone()
                if target_status is not None and target_status[0] != 0:
                    raise RuntimeError(
                        "break-glass recovery cannot re-enable a disabled principal"
                    )
                self._connection.execute(
                    "INSERT OR IGNORE INTO principal_status(principal_key, disabled) "
                    "VALUES (?, 0)",
                    (target_key,),
                )
                inserted = self._connection.execute(
                    "INSERT OR IGNORE INTO tenant_role_grants(principal_key, tenant_id, role) "
                    "VALUES (?, ?, ?)",
                    (target_key, tenant_id, role),
                )
                if inserted.rowcount != 1:
                    raise RuntimeError("recovery grant already exists")
                approver_digest = _digest("\\0".join(sorted(approver_key_ids)))[:24]
                self._audit(
                    "break_glass_admin_recovered",
                    f"offline-recovery:{approver_digest}:"
                    f"incident:{payload['incidentId']}",
                    target_key,
                    tenant_id,
                    role,
                )
                self._connection.commit()
                return True
            except Exception:
                self._connection.rollback()
                raise

    def backup_to(self, destination_path: str | Path) -> None:
        """Create an integrity-checked, no-overwrite grant-registry snapshot."""
        with self._lock:
            _atomic_registry_backup(self._connection, destination_path)

    @classmethod
    def restore_from(
        cls, backup_path: str | Path, destination_path: str | Path
    ) -> "SQLiteGrantRegistry":
        """Restore a verified grant-registry snapshot to a new database path."""
        source_path = Path(backup_path).expanduser()
        destination = Path(destination_path).expanduser()
        if not source_path.is_file():
            raise FileNotFoundError(source_path)
        if source_path.resolve() == destination.resolve():
            raise ValueError("restore destination must differ from backup source")
        source = sqlite3.connect(f"{source_path.resolve().as_uri()}?mode=ro", uri=True)
        try:
            _atomic_registry_backup(source, destination)
        finally:
            source.close()
        return cls(str(destination))

    def resolve_grants(
        self, issuer: str, subject: str, token_id: str
    ) -> list[TenantGrant]:
        """Resolve active grants after checking principal and token revocation."""
        self._validate_identity(issuer, subject)
        if not isinstance(token_id, str) or not token_id:
            return []
        principal_key = _principal_key(issuer, subject)
        issuer_key = _issuer_key(issuer)
        token_key = _token_key(issuer, token_id)
        with self._lock:
            revoked = self._connection.execute(
                "SELECT 1 FROM revoked_tokens WHERE issuer_key = ? AND token_key = ?",
                (issuer_key, token_key),
            ).fetchone()
            if revoked:
                return []
            status = self._connection.execute(
                "SELECT disabled FROM principal_status WHERE principal_key = ?",
                (principal_key,),
            ).fetchone()
            if status is None or status[0] != 0:
                return []
            rows = self._connection.execute(
                "SELECT tenant_id, role FROM tenant_role_grants "
                "WHERE principal_key = ? ORDER BY tenant_id, role",
                (principal_key,),
            ).fetchall()
        roles_by_tenant: dict[str, set[str]] = {}
        for tenant_id, role in rows:
            roles_by_tenant.setdefault(tenant_id, set()).add(role)
        return [
            TenantGrant(tenant_id, frozenset(roles))
            for tenant_id, roles in roles_by_tenant.items()
        ]

    def audit_entries(
        self, *, limit: int = 100, after_id: int = 0
    ) -> list[dict[str, Any]]:
        """Return bounded, cursor-ordered audit metadata without raw identities."""
        if not isinstance(limit, int) or not 1 <= limit <= 1001:
            raise ValueError("audit limit must be between 1 and 1001")
        if not isinstance(after_id, int) or after_id < 0:
            raise ValueError("audit cursor must be a non-negative integer")
        with self._lock:
            rows = self._connection.execute(
                "SELECT audit_id, action, actor_principal_id, target_principal_key, "
                "tenant_id, role, token_key, occurred_at FROM grant_audit "
                "WHERE audit_id > ? ORDER BY audit_id ASC LIMIT ?",
                (after_id, limit),
            ).fetchall()
        keys = (
            "audit_id",
            "action",
            "actor_principal_id",
            "target_principal_key",
            "tenant_id",
            "role",
            "token_key",
            "occurred_at",
        )
        return [dict(zip(keys, row)) for row in rows]

    def close(self) -> None:
        with self._lock:
            self._connection.close()
