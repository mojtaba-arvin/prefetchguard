"""Durable, tenant-scoped grant and token-revocation registry."""

from __future__ import annotations

import hashlib
import re
import sqlite3
from datetime import datetime, timezone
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
        if database_path != ":memory:":
            self._connection.execute("PRAGMA journal_mode = WAL")
        self._initialize_schema()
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
        actor: Principal,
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
            (action, actor.principal_id, target_key, tenant_id, role, token_key, occurred_at),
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
                    "INSERT OR IGNORE INTO principal_status(principal_key, disabled) VALUES (?, 0)",
                    (target_key,),
                )
                cursor = self._connection.execute(
                    "INSERT OR IGNORE INTO tenant_role_grants(principal_key, tenant_id, role) "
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

    def audit_entries(self) -> list[dict[str, Any]]:
        """Return sanitized audit metadata; raw subjects and token IDs are never stored."""
        with self._lock:
            rows = self._connection.execute(
                "SELECT action, actor_principal_id, target_principal_key, tenant_id, "
                "role, token_key, occurred_at FROM grant_audit ORDER BY audit_id"
            ).fetchall()
        keys = (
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
