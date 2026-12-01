"""Shared PostgreSQL grant, principal-status, and token-revocation registry."""

from __future__ import annotations

import hashlib
import hmac
import math
import secrets
from datetime import datetime, timezone
from typing import Any

from .auth import Principal
from .grant_registry import (
    _ADMIN_PERMISSION,
    _IDENTIFIER,
    _digest,
    _issuer_key,
    _principal_key,
    _token_key,
)
from .oidc import TenantGrant


class PostgresGrantRegistry:
    """Bounded shared registry with transaction-local authorization contexts.

    Schema creation requires a non-superuser migration role. Runtime deployments
    must use a separate non-owner, non-superuser role and set initialize_schema=False.
    """

    def __init__(
        self,
        conninfo: str,
        *,
        pool_size: int = 4,
        pool_timeout: float = 1.0,
        statement_timeout_ms: int = 3000,
        initialize_schema: bool = True,
    ) -> None:
        if not isinstance(conninfo, str) or not conninfo.strip():
            raise ValueError("PostgreSQL conninfo is required")
        if type(pool_size) is not int or not 1 <= pool_size <= 32:
            raise ValueError("pool_size must be an integer between 1 and 32")
        if (
            not isinstance(pool_timeout, (int, float))
            or isinstance(pool_timeout, bool)
            or not math.isfinite(pool_timeout)
            or not 0 < pool_timeout <= 60
        ):
            raise ValueError("pool_timeout must be greater than 0 and at most 60 seconds")
        if (
            type(statement_timeout_ms) is not int
            or not 1 <= statement_timeout_ms <= 120000
        ):
            raise ValueError("statement_timeout_ms must be between 1 and 120000")
        try:
            import psycopg
            from psycopg_pool import ConnectionPool, PoolTimeout, TooManyRequests
        except ImportError as exc:
            raise RuntimeError(
                "install the PostgreSQL extra with pip install "
                "'prefetchguard-collector[postgres]'"
            ) from exc

        self._psycopg_error = psycopg.Error
        self._pool_timeout_error = PoolTimeout
        self._pool_overload_error = TooManyRequests
        self._pool_timeout = float(pool_timeout)
        self._statement_timeout_ms = statement_timeout_ms
        self._pool = ConnectionPool(
            conninfo,
            min_size=1,
            max_size=pool_size,
            max_waiting=pool_size,
            timeout=self._pool_timeout,
            open=False,
            kwargs={"autocommit": False},
        )
        try:
            self._pool.open(wait=True)
            if initialize_schema:
                self._initialize_schema()
            else:
                self._verify_schema()
        except Exception as exc:
            self._pool.close()
            if isinstance(
                exc,
                (
                    self._psycopg_error,
                    self._pool_timeout_error,
                    self._pool_overload_error,
                ),
            ):
                raise RuntimeError("PostgreSQL grant registry initialization failed") from exc
            raise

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

    def _set_context(
        self,
        connection,
        *,
        tenant_id: str | None = None,
        identity_lookup: bool = False,
        identity_admin: bool = False,
    ) -> None:
        connection.execute(
            "SELECT set_config('statement_timeout', %s, true)",
            (f"{self._statement_timeout_ms}ms",),
        )
        if tenant_id is not None:
            connection.execute(
                "SELECT set_config('prefetchguard.tenant_id', %s, true)",
                (tenant_id,),
            )
        if identity_lookup:
            connection.execute(
                "SELECT set_config('prefetchguard.identity_lookup', 'true', true)"
            )
        if identity_admin:
            connection.execute(
                "SELECT set_config('prefetchguard.identity_admin', 'true', true)"
            )

    @staticmethod
    def _occurred_at() -> str:
        return (
            datetime.now(timezone.utc)
            .isoformat(timespec="microseconds")
            .replace("+00:00", "Z")
        )

    def _audit(
        self,
        connection,
        action: str,
        actor: Principal | str,
        target_key: str | None = None,
        tenant_id: str | None = None,
        role: str | None = None,
        token_key: str | None = None,
    ) -> None:
        connection.execute(
            """
            INSERT INTO grant_audit(
                action, actor_principal_id, target_principal_key,
                tenant_id, role, token_key, occurred_at
            ) VALUES (%s, %s, %s, %s, %s, %s, %s)
            """,
            (
                action,
                actor.principal_id if isinstance(actor, Principal) else actor,
                target_key,
                tenant_id,
                role,
                token_key,
                self._occurred_at(),
            ),
        )

    def _initialize_schema(self) -> None:
        policies = {
            "grant_principal_status": (
                "current_setting('prefetchguard.identity_lookup', true) = 'true' "
                "OR current_setting('prefetchguard.identity_admin', true) = 'true'",
                "current_setting('prefetchguard.identity_admin', true) = 'true'",
            ),
            "grant_tenant_role_grants": (
                "tenant_id = current_setting('prefetchguard.tenant_id', true) "
                "OR current_setting('prefetchguard.identity_lookup', true) = 'true' "
                "OR current_setting('prefetchguard.identity_admin', true) = 'true'",
                "tenant_id = current_setting('prefetchguard.tenant_id', true) "
                "OR current_setting('prefetchguard.identity_admin', true) = 'true'",
            ),
            "grant_revoked_tokens": (
                "current_setting('prefetchguard.identity_lookup', true) = 'true' "
                "OR current_setting('prefetchguard.identity_admin', true) = 'true'",
                "current_setting('prefetchguard.identity_admin', true) = 'true'",
            ),
            "grant_bootstrap_state": (
                "current_setting('prefetchguard.identity_admin', true) = 'true'",
                "current_setting('prefetchguard.identity_admin', true) = 'true'",
            ),
            "grant_audit": (
                "current_setting('prefetchguard.identity_admin', true) = 'true'",
                "current_setting('prefetchguard.identity_admin', true) = 'true'",
            ),
        }
        tables = (
            "grant_principal_status",
            "grant_tenant_role_grants",
            "grant_revoked_tokens",
            "grant_bootstrap_state",
            "grant_audit",
        )
        with self._pool.connection(timeout=self._pool_timeout) as connection:
            with connection.transaction():
                connection.execute(
                    """
                    CREATE TABLE IF NOT EXISTS grant_registry_schema_version (
                        component TEXT PRIMARY KEY,
                        version INTEGER NOT NULL
                    )
                    """
                )
                connection.execute(
                    """
                    INSERT INTO grant_registry_schema_version(component, version)
                    VALUES ('grants', 1)
                    ON CONFLICT (component) DO NOTHING
                    """
                )
                version = connection.execute(
                    "SELECT version FROM grant_registry_schema_version "
                    "WHERE component = 'grants'"
                ).fetchone()[0]
                if version != 1:
                    raise RuntimeError(
                        f"unsupported PostgreSQL grant schema version: {version}"
                    )
                connection.execute(
                    """
                    CREATE TABLE IF NOT EXISTS grant_principal_status (
                        principal_key TEXT PRIMARY KEY,
                        disabled BOOLEAN NOT NULL DEFAULT FALSE
                    )
                    """
                )
                connection.execute(
                    """
                    CREATE TABLE IF NOT EXISTS grant_tenant_role_grants (
                        principal_key TEXT NOT NULL,
                        tenant_id TEXT NOT NULL,
                        role TEXT NOT NULL,
                        PRIMARY KEY (principal_key, tenant_id, role)
                    )
                    """
                )
                connection.execute(
                    "CREATE INDEX IF NOT EXISTS grant_tenant_role_principal_idx "
                    "ON grant_tenant_role_grants(principal_key, tenant_id)"
                )
                connection.execute(
                    """
                    CREATE TABLE IF NOT EXISTS grant_revoked_tokens (
                        issuer_key TEXT NOT NULL,
                        token_key TEXT NOT NULL,
                        PRIMARY KEY (issuer_key, token_key)
                    )
                    """
                )
                connection.execute(
                    """
                    CREATE TABLE IF NOT EXISTS grant_bootstrap_state (
                        singleton_id SMALLINT PRIMARY KEY CHECK (singleton_id = 1),
                        token_hash TEXT NOT NULL,
                        consumed BOOLEAN NOT NULL DEFAULT FALSE,
                        consumed_at TIMESTAMPTZ
                    )
                    """
                )
                connection.execute(
                    """
                    CREATE TABLE IF NOT EXISTS grant_audit (
                        audit_id BIGSERIAL PRIMARY KEY,
                        action TEXT NOT NULL,
                        actor_principal_id TEXT NOT NULL,
                        target_principal_key TEXT,
                        tenant_id TEXT,
                        role TEXT,
                        token_key TEXT,
                        occurred_at TEXT NOT NULL
                    )
                    """
                )
                role = connection.execute(
                    """
                    SELECT rolsuper, rolbypassrls
                    FROM pg_roles
                    WHERE rolname = current_user
                    """
                ).fetchone()
                if role is None or role[0] or role[1]:
                    raise RuntimeError(
                        "PostgreSQL grant schema role must not be superuser or BYPASSRLS"
                    )
                for table in tables:
                    connection.execute(
                        f"ALTER TABLE {table} ENABLE ROW LEVEL SECURITY"
                    )
                    connection.execute(
                        f"ALTER TABLE {table} FORCE ROW LEVEL SECURITY"
                    )
                    policy_name = f"{table}_policy"
                    exists = connection.execute(
                        """
                        SELECT 1 FROM pg_policies
                        WHERE schemaname = current_schema()
                          AND tablename = %s
                          AND policyname = %s
                        """,
                        (table, policy_name),
                    ).fetchone()
                    if exists is None:
                        using, check = policies[table]
                        connection.execute(
                            f"CREATE POLICY {policy_name} ON {table} "
                            f"USING ({using}) WITH CHECK ({check})"
                        )
                self._verify_rls(connection, policies)

    @staticmethod
    def _verify_rls(connection, policies: dict[str, tuple[str, str]]) -> None:
        for table, expected in policies.items():
            flags = connection.execute(
                """
                SELECT relrowsecurity, relforcerowsecurity
                FROM pg_class
                WHERE oid = to_regclass(%s)
                """,
                (table,),
            ).fetchone()
            rows = connection.execute(
                """
                SELECT policyname, qual, with_check
                FROM pg_policies
                WHERE schemaname = current_schema() AND tablename = %s
                """,
                (table,),
            ).fetchall()
            if flags != (True, True) or len(rows) != 1:
                raise RuntimeError(f"PostgreSQL RLS is not enforced for {table}")
            name, qual, with_check = rows[0]
            if (
                name != f"{table}_policy"
                or any(
                    token not in (qual or "")
                    for token in expected[0].split(" ")
                    if token.startswith("prefetchguard.")
                )
                or any(
                    token not in (with_check or "")
                    for token in expected[1].split(" ")
                    if token.startswith("prefetchguard.")
                )
            ):
                raise RuntimeError(f"PostgreSQL RLS policy is invalid for {table}")

    def _verify_schema(self) -> None:
        policies = {
            "grant_principal_status": (
                "prefetchguard.identity_lookup prefetchguard.identity_admin",
                "prefetchguard.identity_admin",
            ),
            "grant_tenant_role_grants": (
                "prefetchguard.tenant_id prefetchguard.identity_lookup "
                "prefetchguard.identity_admin",
                "prefetchguard.tenant_id prefetchguard.identity_admin",
            ),
            "grant_revoked_tokens": (
                "prefetchguard.identity_lookup prefetchguard.identity_admin",
                "prefetchguard.identity_admin",
            ),
            "grant_bootstrap_state": (
                "prefetchguard.identity_admin",
                "prefetchguard.identity_admin",
            ),
            "grant_audit": (
                "prefetchguard.identity_admin",
                "prefetchguard.identity_admin",
            ),
        }
        with self._pool.connection(timeout=self._pool_timeout) as connection:
            with connection.transaction():
                role = connection.execute(
                    """
                    SELECT rolsuper, rolbypassrls
                    FROM pg_roles
                    WHERE rolname = current_user
                    """
                ).fetchone()
                if role is None or role[0] or role[1]:
                    raise RuntimeError(
                        "PostgreSQL grant runtime role must not be superuser or BYPASSRLS"
                    )
                for table, expected in policies.items():
                    owner = connection.execute(
                        """
                        SELECT pg_get_userbyid(relowner), current_user
                        FROM pg_class
                        WHERE oid = to_regclass(%s)
                        """,
                        (table,),
                    ).fetchone()
                    if owner is None or owner[0] == owner[1]:
                        raise RuntimeError(
                            f"PostgreSQL grant runtime role must not own {table}"
                        )
                    flags = connection.execute(
                        """
                        SELECT relrowsecurity, relforcerowsecurity
                        FROM pg_class
                        WHERE oid = to_regclass(%s)
                        """,
                        (table,),
                    ).fetchone()
                    rows = connection.execute(
                        """
                        SELECT policyname, qual, with_check
                        FROM pg_policies
                        WHERE schemaname = current_schema() AND tablename = %s
                        """,
                        (table,),
                    ).fetchall()
                    if flags != (True, True) or len(rows) != 1:
                        raise RuntimeError(
                            f"PostgreSQL RLS is not enforced for {table}"
                        )
                    name, qual, with_check = rows[0]
                    if (
                        name != f"{table}_policy"
                        or any(token not in (qual or "") for token in expected[0].split())
                        or any(
                            token not in (with_check or "")
                            for token in expected[1].split()
                        )
                    ):
                        raise RuntimeError(
                            f"PostgreSQL RLS policy is invalid for {table}"
                        )
                version = connection.execute(
                    "SELECT version FROM grant_registry_schema_version "
                    "WHERE component = 'grants'"
                ).fetchone()
                if version is None or version[0] != 1:
                    raise RuntimeError("PostgreSQL grant schema version is unsupported")

    def grant_role(
        self, actor: Principal, issuer: str, subject: str, tenant_id: str, role: str
    ) -> bool:
        self._require_admin(actor)
        self._validate_identity(issuer, subject)
        self._validate_tenant_role(tenant_id, role)
        target_key = _principal_key(issuer, subject)
        if self._self_target(actor, issuer, subject):
            raise PermissionError("self-grant is prohibited")
        try:
            with self._pool.connection(timeout=self._pool_timeout) as connection:
                with connection.transaction():
                    self._set_context(connection, identity_admin=True)
                    connection.execute(
                        """
                        INSERT INTO grant_principal_status(principal_key, disabled)
                        VALUES (%s, FALSE)
                        ON CONFLICT (principal_key) DO NOTHING
                        """,
                        (target_key,),
                    )
                    inserted = connection.execute(
                        """
                        INSERT INTO grant_tenant_role_grants(
                            principal_key, tenant_id, role
                        )
                        VALUES (%s, %s, %s)
                        ON CONFLICT (principal_key, tenant_id, role) DO NOTHING
                        RETURNING principal_key
                        """,
                        (target_key, tenant_id, role),
                    ).fetchone()
                    if inserted is not None:
                        self._audit(
                            connection, "grant_role", actor, target_key, tenant_id, role
                        )
                    return inserted is not None
        except (self._psycopg_error, self._pool_timeout_error, self._pool_overload_error) as exc:
            raise RuntimeError("PostgreSQL grant registry unavailable") from exc

    def revoke_role(
        self, actor: Principal, issuer: str, subject: str, tenant_id: str, role: str
    ) -> bool:
        self._require_admin(actor)
        self._validate_identity(issuer, subject)
        self._validate_tenant_role(tenant_id, role)
        target_key = _principal_key(issuer, subject)
        try:
            with self._pool.connection(timeout=self._pool_timeout) as connection:
                with connection.transaction():
                    self._set_context(connection, identity_admin=True)
                    removed = connection.execute(
                        """
                        DELETE FROM grant_tenant_role_grants
                        WHERE principal_key = %s AND tenant_id = %s AND role = %s
                        RETURNING principal_key
                        """,
                        (target_key, tenant_id, role),
                    ).fetchone()
                    if removed is not None:
                        self._audit(
                            connection, "revoke_role", actor, target_key, tenant_id, role
                        )
                    return removed is not None
        except (self._psycopg_error, self._pool_timeout_error, self._pool_overload_error) as exc:
            raise RuntimeError("PostgreSQL grant registry unavailable") from exc

    def _set_principal_disabled(
        self, actor: Principal, issuer: str, subject: str, disabled: bool
    ) -> bool:
        self._require_admin(actor)
        self._validate_identity(issuer, subject)
        target_key = _principal_key(issuer, subject)
        action = "disable_principal" if disabled else "enable_principal"
        try:
            with self._pool.connection(timeout=self._pool_timeout) as connection:
                with connection.transaction():
                    self._set_context(connection, identity_admin=True)
                    changed = connection.execute(
                        """
                        INSERT INTO grant_principal_status(principal_key, disabled)
                        VALUES (%s, %s)
                        ON CONFLICT (principal_key) DO UPDATE
                        SET disabled = EXCLUDED.disabled
                        WHERE grant_principal_status.disabled
                            IS DISTINCT FROM EXCLUDED.disabled
                        RETURNING principal_key
                        """,
                        (target_key, disabled),
                    ).fetchone()
                    if changed is not None:
                        self._audit(connection, action, actor, target_key)
                    return changed is not None
        except (self._psycopg_error, self._pool_timeout_error, self._pool_overload_error) as exc:
            raise RuntimeError("PostgreSQL grant registry unavailable") from exc

    def disable_principal(self, actor: Principal, issuer: str, subject: str) -> bool:
        return self._set_principal_disabled(actor, issuer, subject, True)

    def enable_principal(self, actor: Principal, issuer: str, subject: str) -> bool:
        return self._set_principal_disabled(actor, issuer, subject, False)

    def revoke_token(self, actor: Principal, issuer: str, token_id: str) -> bool:
        self._require_admin(actor)
        self._validate_issuer(issuer)
        if not isinstance(token_id, str) or not token_id:
            raise ValueError("token_id must be non-empty")
        issuer_key = _issuer_key(issuer)
        token_key = _token_key(issuer, token_id)
        try:
            with self._pool.connection(timeout=self._pool_timeout) as connection:
                with connection.transaction():
                    self._set_context(connection, identity_admin=True)
                    inserted = connection.execute(
                        """
                        INSERT INTO grant_revoked_tokens(issuer_key, token_key)
                        VALUES (%s, %s)
                        ON CONFLICT (issuer_key, token_key) DO NOTHING
                        RETURNING token_key
                        """,
                        (issuer_key, token_key),
                    ).fetchone()
                    if inserted is not None:
                        self._audit(connection, "revoke_token", actor, token_key=token_key)
                    return inserted is not None
        except (self._psycopg_error, self._pool_timeout_error, self._pool_overload_error) as exc:
            raise RuntimeError("PostgreSQL grant registry unavailable") from exc

    def resolve_grants(
        self, issuer: str, subject: str, token_id: str
    ) -> list[TenantGrant]:
        self._validate_identity(issuer, subject)
        if not isinstance(token_id, str) or not token_id:
            return []
        principal_key = _principal_key(issuer, subject)
        issuer_key = _issuer_key(issuer)
        token_key = _token_key(issuer, token_id)
        try:
            with self._pool.connection(timeout=self._pool_timeout) as connection:
                with connection.transaction():
                    self._set_context(connection, identity_lookup=True)
                    revoked = connection.execute(
                        """
                        SELECT 1 FROM grant_revoked_tokens
                        WHERE issuer_key = %s AND token_key = %s
                        """,
                        (issuer_key, token_key),
                    ).fetchone()
                    if revoked is not None:
                        return []
                    status = connection.execute(
                        """
                        SELECT disabled FROM grant_principal_status
                        WHERE principal_key = %s
                        """,
                        (principal_key,),
                    ).fetchone()
                    if status is None or status[0]:
                        return []
                    rows = connection.execute(
                        """
                        SELECT tenant_id, role FROM grant_tenant_role_grants
                        WHERE principal_key = %s
                        ORDER BY tenant_id, role
                        """,
                        (principal_key,),
                    ).fetchall()
            roles_by_tenant: dict[str, set[str]] = {}
            for tenant_id, role in rows:
                roles_by_tenant.setdefault(tenant_id, set()).add(role)
            return [
                TenantGrant(tenant_id, frozenset(roles))
                for tenant_id, roles in roles_by_tenant.items()
            ]
        except (self._psycopg_error, self._pool_timeout_error, self._pool_overload_error) as exc:
            raise RuntimeError("PostgreSQL grant registry unavailable") from exc

    def audit_entries(
        self, *, limit: int = 100, after_id: int = 0
    ) -> list[dict[str, Any]]:
        if type(limit) is not int or not 1 <= limit <= 1001:
            raise ValueError("audit limit must be between 1 and 1001")
        if type(after_id) is not int or after_id < 0:
            raise ValueError("audit cursor must be a non-negative integer")
        try:
            with self._pool.connection(timeout=self._pool_timeout) as connection:
                with connection.transaction():
                    self._set_context(connection, identity_admin=True)
                    rows = connection.execute(
                        """
                        SELECT audit_id, action, actor_principal_id,
                               target_principal_key, tenant_id, role, token_key,
                               occurred_at
                        FROM grant_audit
                        WHERE audit_id > %s
                        ORDER BY audit_id ASC
                        LIMIT %s
                        """,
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
        except (self._psycopg_error, self._pool_timeout_error, self._pool_overload_error) as exc:
            raise RuntimeError("PostgreSQL grant registry unavailable") from exc

    def issue_bootstrap_token(self) -> str:
        token = secrets.token_urlsafe(32)
        token_hash = _digest(token)
        try:
            with self._pool.connection(timeout=self._pool_timeout) as connection:
                with connection.transaction():
                    self._set_context(connection, identity_admin=True)
                    populated = connection.execute(
                        """
                        SELECT
                            EXISTS(SELECT 1 FROM grant_principal_status)
                            OR EXISTS(SELECT 1 FROM grant_tenant_role_grants)
                        """
                    ).fetchone()[0]
                    if populated:
                        raise RuntimeError(
                            "bootstrap is only available before the first grant"
                        )
                    state = connection.execute(
                        """
                        SELECT consumed FROM grant_bootstrap_state
                        WHERE singleton_id = 1 FOR UPDATE
                        """
                    ).fetchone()
                    if state is not None and state[0]:
                        raise RuntimeError(
                            "grant registry bootstrap has already been consumed"
                        )
                    connection.execute(
                        """
                        INSERT INTO grant_bootstrap_state(
                            singleton_id, token_hash, consumed
                        )
                        VALUES (1, %s, FALSE)
                        ON CONFLICT (singleton_id) DO UPDATE
                        SET token_hash = EXCLUDED.token_hash
                        """,
                        (token_hash,),
                    )
                    self._audit(
                        connection, "bootstrap_token_issued", "filesystem-bootstrap"
                    )
            return token
        except (self._psycopg_error, self._pool_timeout_error, self._pool_overload_error) as exc:
            raise RuntimeError("PostgreSQL grant registry unavailable") from exc

    def bootstrap_admin(
        self, token: str, issuer: str, subject: str, tenant_id: str, role: str
    ) -> bool:
        if not isinstance(token, str) or not token:
            raise PermissionError("valid bootstrap token required")
        self._validate_identity(issuer, subject)
        self._validate_tenant_role(tenant_id, role)
        target_key = _principal_key(issuer, subject)
        try:
            with self._pool.connection(timeout=self._pool_timeout) as connection:
                with connection.transaction():
                    self._set_context(connection, identity_admin=True)
                    state = connection.execute(
                        """
                        SELECT token_hash, consumed FROM grant_bootstrap_state
                        WHERE singleton_id = 1 FOR UPDATE
                        """
                    ).fetchone()
                    if (
                        state is None
                        or state[1]
                        or not hmac.compare_digest(state[0], _digest(token))
                    ):
                        raise PermissionError("valid unused bootstrap token required")
                    populated = connection.execute(
                        """
                        SELECT
                            EXISTS(SELECT 1 FROM grant_principal_status)
                            OR EXISTS(SELECT 1 FROM grant_tenant_role_grants)
                        """
                    ).fetchone()[0]
                    if populated:
                        raise RuntimeError(
                            "bootstrap is only available before the first grant"
                        )
                    connection.execute(
                        """
                        INSERT INTO grant_principal_status(principal_key, disabled)
                        VALUES (%s, FALSE)
                        """,
                        (target_key,),
                    )
                    connection.execute(
                        """
                        INSERT INTO grant_tenant_role_grants(
                            principal_key, tenant_id, role
                        )
                        VALUES (%s, %s, %s)
                        """,
                        (target_key, tenant_id, role),
                    )
                    connection.execute(
                        """
                        UPDATE grant_bootstrap_state
                        SET consumed = TRUE, consumed_at = %s
                        WHERE singleton_id = 1
                        """,
                        (self._occurred_at(),),
                    )
                    self._audit(
                        connection,
                        "bootstrap_admin",
                        "filesystem-bootstrap",
                        target_key,
                        tenant_id,
                        role,
                    )
            return True
        except (self._psycopg_error, self._pool_timeout_error, self._pool_overload_error) as exc:
            raise RuntimeError("PostgreSQL grant registry unavailable") from exc

    def _apply_break_glass_admin(
        self,
        payload: dict[str, str],
        approver_key_ids: tuple[str, ...],
        allowed_admin_roles: frozenset[str],
    ) -> bool:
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
            or not allowed_admin_roles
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
        try:
            with self._pool.connection(timeout=self._pool_timeout) as connection:
                with connection.transaction():
                    self._set_context(connection, identity_admin=True)
                    placeholders = ", ".join(["%s"] * len(allowed_admin_roles))
                    existing_admin = connection.execute(
                        """
                        SELECT 1
                        FROM grant_tenant_role_grants AS grants
                        LEFT JOIN grant_principal_status AS status
                          ON status.principal_key = grants.principal_key
                        WHERE grants.role IN ("""
                        + placeholders
                        + """)
                          AND COALESCE(status.disabled, FALSE) = FALSE
                        LIMIT 1
                        """,
                        tuple(sorted(allowed_admin_roles)),
                    ).fetchone()
                    if existing_admin is not None:
                        raise RuntimeError(
                            "break-glass recovery is prohibited while an active admin exists"
                        )
                    target_status = connection.execute(
                        """
                        SELECT disabled FROM grant_principal_status
                        WHERE principal_key = %s
                        """,
                        (target_key,),
                    ).fetchone()
                    if target_status is not None and target_status[0]:
                        raise RuntimeError(
                            "break-glass recovery cannot re-enable a disabled principal"
                        )
                    connection.execute(
                        """
                        INSERT INTO grant_principal_status(principal_key, disabled)
                        VALUES (%s, FALSE)
                        ON CONFLICT (principal_key) DO NOTHING
                        """,
                        (target_key,),
                    )
                    inserted = connection.execute(
                        """
                        INSERT INTO grant_tenant_role_grants(
                            principal_key, tenant_id, role
                        )
                        VALUES (%s, %s, %s)
                        ON CONFLICT (principal_key, tenant_id, role) DO NOTHING
                        RETURNING principal_key
                        """,
                        (target_key, tenant_id, role),
                    ).fetchone()
                    if inserted is None:
                        raise RuntimeError("recovery grant already exists")
                    approver_digest = _digest("\0".join(sorted(approver_key_ids)))[:24]
                    self._audit(
                        connection,
                        "break_glass_admin_recovered",
                        f"offline-recovery:{approver_digest}:incident:{payload['incidentId']}",
                        target_key,
                        tenant_id,
                        role,
                    )
            return True
        except (self._psycopg_error, self._pool_timeout_error, self._pool_overload_error) as exc:
            raise RuntimeError("PostgreSQL grant registry unavailable") from exc

    def health(self) -> bool:
        try:
            with self._pool.connection(timeout=self._pool_timeout) as connection:
                with connection.transaction():
                    connection.execute(
                        "SELECT COUNT(*) FROM grant_tenant_role_grants"
                    ).fetchone()
            return True
        except (self._psycopg_error, self._pool_timeout_error, self._pool_overload_error):
            return False

    def pool_stats(self) -> dict[str, int]:
        stats = self._pool.get_stats()
        return {
            key: int(stats.get(key, 0) or 0)
            for key in (
                "pool_size",
                "pool_available",
                "requests_waiting",
                "requests_queued",
            )
        }

    def close(self) -> None:
        self._pool.close()
