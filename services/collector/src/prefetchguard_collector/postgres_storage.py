"""Opt-in PostgreSQL TenantEventStore prototype with transaction-local RLS scope."""

from __future__ import annotations

import json
import math
from typing import Any

from .schemas import DECISION_RECORD_VALIDATOR
from .storage import _EVENT_ID, _timestamp_to_epoch_us


class PostgresEventStore:
    """Bounded PostgreSQL pool implementing the tenant-scoped storage contract.

    Schema creation requires a migration/owner role. Runtime deployments should
    use a separate non-owner, non-superuser role and set initialize_schema=False.
    """

    tenant_scoped = True

    def __init__(
        self,
        conninfo: str,
        *,
        pool_size: int = 4,
        pool_timeout: float = 1.0,
        statement_timeout_ms: int = 5000,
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
        if type(statement_timeout_ms) is not int or not 1 <= statement_timeout_ms <= 120000:
            raise ValueError("statement_timeout_ms must be between 1 and 120000")
        try:
            import psycopg
            from psycopg.types.json import Jsonb
            from psycopg_pool import ConnectionPool, PoolTimeout, TooManyRequests
        except ImportError as exc:
            raise RuntimeError(
                "install the PostgreSQL extra: pip install "
                "'prefetchguard-collector[postgres]'"
            ) from exc

        self._psycopg_error = psycopg.Error
        self._pool_timeout_error = PoolTimeout
        self._pool_overload_error = TooManyRequests
        self._jsonb = Jsonb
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
                raise RuntimeError("PostgreSQL storage initialization failed") from exc
            raise

    def _set_transaction_context(self, connection, tenant_id: str | None = None) -> None:
        connection.execute(
            "SELECT set_config('statement_timeout', %s, true)",
            (f"{self._statement_timeout_ms}ms",),
        )
        if tenant_id is not None:
            connection.execute(
                "SELECT set_config('prefetchguard.tenant_id', %s, true)",
                (tenant_id,),
            )

    def _initialize_schema(self) -> None:
        with self._pool.connection(timeout=self._pool_timeout) as connection:
            with connection.transaction():
                connection.execute(
                    """
                    CREATE TABLE IF NOT EXISTS prefetchguard_schema_version (
                        component TEXT PRIMARY KEY,
                        version INTEGER NOT NULL
                    )
                    """
                )
                connection.execute(
                    """
                    INSERT INTO prefetchguard_schema_version(component, version)
                    VALUES ('events', 1)
                    ON CONFLICT (component) DO NOTHING
                    """
                )
                version = connection.execute(
                    "SELECT version FROM prefetchguard_schema_version "
                    "WHERE component = 'events'"
                ).fetchone()[0]
                if version != 1:
                    raise RuntimeError(
                        f"unsupported PostgreSQL event schema version: {version}"
                    )
                connection.execute(
                    """
                    CREATE TABLE IF NOT EXISTS events (
                        tenant_id TEXT NOT NULL CHECK (
                            tenant_id ~ '^[A-Za-z0-9][A-Za-z0-9._:-]{0,127}$'
                        ),
                        event_id TEXT NOT NULL CHECK (
                            event_id ~ '^[A-Za-z0-9][A-Za-z0-9._:-]{0,127}$'
                        ),
                        policy_id TEXT NOT NULL,
                        decision_result TEXT NOT NULL CHECK (
                            decision_result IN ('allow', 'deny', 'defer')
                        ),
                        occurred_at TEXT NOT NULL,
                        occurred_at_epoch_us BIGINT NOT NULL,
                        payload JSONB NOT NULL,
                        PRIMARY KEY (tenant_id, event_id)
                    )
                    """
                )
                connection.execute(
                    "CREATE INDEX IF NOT EXISTS events_tenant_policy_idx "
                    "ON events (tenant_id, policy_id, occurred_at_epoch_us DESC, event_id ASC)"
                )
                connection.execute(
                    "CREATE INDEX IF NOT EXISTS events_tenant_result_idx "
                    "ON events (tenant_id, decision_result, occurred_at_epoch_us DESC, event_id ASC)"
                )
                connection.execute(
                    "CREATE INDEX IF NOT EXISTS events_tenant_time_idx "
                    "ON events (tenant_id, occurred_at_epoch_us DESC, event_id ASC)"
                )
                connection.execute("ALTER TABLE events ENABLE ROW LEVEL SECURITY")
                connection.execute("ALTER TABLE events FORCE ROW LEVEL SECURITY")
                role = connection.execute(
                    """
                    SELECT rolsuper, rolbypassrls
                    FROM pg_roles
                    WHERE rolname = current_user
                    """
                ).fetchone()
                if role is None or role[0] or role[1]:
                    raise RuntimeError(
                        "PostgreSQL schema role must not be superuser or BYPASSRLS"
                    )
                connection.execute(
                    """
                    DO $$
                    BEGIN
                        IF NOT EXISTS (
                            SELECT 1 FROM pg_policies
                            WHERE schemaname = current_schema()
                              AND tablename = 'events'
                              AND policyname = 'prefetchguard_tenant_isolation'
                        ) THEN
                            EXECUTE 'CREATE POLICY prefetchguard_tenant_isolation ON events USING (tenant_id = current_setting(''prefetchguard.tenant_id'', true)) WITH CHECK (tenant_id = current_setting(''prefetchguard.tenant_id'', true))';
                        END IF;
                    END;
                    $$
                    """
                )
                rls = connection.execute(
                    """
                    SELECT relrowsecurity, relforcerowsecurity
                    FROM pg_class
                    WHERE oid = to_regclass('events')
                    """
                ).fetchone()
                policy = connection.execute(
                    """
                    SELECT qual, with_check
                    FROM pg_policies
                    WHERE schemaname = current_schema()
                      AND tablename = 'events'
                      AND policyname = 'prefetchguard_tenant_isolation'
                    """
                ).fetchone()
                policy_count = connection.execute(
                    """
                    SELECT COUNT(*)
                    FROM pg_policies
                    WHERE schemaname = current_schema()
                      AND tablename = 'events'
                    """
                ).fetchone()[0]
                if (
                    rls != (True, True)
                    or policy_count != 1
                    or policy is None
                    or "tenant_id" not in (policy[0] or "")
                    or "current_setting" not in (policy[0] or "")
                    or "prefetchguard.tenant_id" not in (policy[0] or "")
                    or "tenant_id" not in (policy[1] or "")
                    or "current_setting" not in (policy[1] or "")
                    or "prefetchguard.tenant_id" not in (policy[1] or "")
                    or " OR " in (policy[0] or "").upper()
                    or " OR " in (policy[1] or "").upper()
                ):
                    raise RuntimeError("PostgreSQL tenant RLS policy is missing or invalid")

    def _verify_schema(self) -> None:
        with self._pool.connection(timeout=self._pool_timeout) as connection:
            with connection.transaction():
                schema = connection.execute(
                    """
                    SELECT
                        relrowsecurity,
                        relforcerowsecurity,
                        pg_get_userbyid(relowner),
                        current_user
                    FROM pg_class
                    WHERE oid = to_regclass('events')
                    """
                ).fetchone()
                if schema is None or schema[0] is not True or schema[1] is not True:
                    raise RuntimeError(
                        "PostgreSQL events table must enforce row-level security"
                    )
                if schema[2] == schema[3]:
                    raise RuntimeError(
                        "PostgreSQL runtime role must not own the events table"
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
                        "PostgreSQL runtime role must not be superuser or BYPASSRLS"
                    )
                policy = connection.execute(
                    """
                    SELECT qual, with_check
                    FROM pg_policies
                    WHERE schemaname = current_schema()
                      AND tablename = 'events'
                      AND policyname = 'prefetchguard_tenant_isolation'
                    """
                ).fetchone()
                if (
                    policy is None
                    or "tenant_id" not in (policy[0] or "")
                    or "current_setting" not in (policy[0] or "")
                    or "prefetchguard.tenant_id" not in (policy[0] or "")
                    or "tenant_id" not in (policy[1] or "")
                    or "current_setting" not in (policy[1] or "")
                    or "prefetchguard.tenant_id" not in (policy[1] or "")
                    or " OR " in (policy[0] or "").upper()
                    or " OR " in (policy[1] or "").upper()
                ):
                    raise RuntimeError("PostgreSQL tenant RLS policy is missing or invalid")
                version = connection.execute(
                    "SELECT version FROM prefetchguard_schema_version "
                    "WHERE component = 'events'"
                ).fetchone()
                if version is None or version[0] != 1:
                    raise RuntimeError("PostgreSQL event schema version is unsupported")

    @staticmethod
    def _validate_tenant(tenant_id: str) -> None:
        if not isinstance(tenant_id, str) or not _EVENT_ID.fullmatch(tenant_id):
            raise ValueError("invalid tenant_id")

    def _translate_database_error(self, exc: Exception) -> RuntimeError:
        return RuntimeError("PostgreSQL storage unavailable")

    def put(
        self, tenant_id: str, event_id: str, decision_record: dict[str, Any]
    ) -> bool:
        self._validate_tenant(tenant_id)
        if not isinstance(event_id, str) or not _EVENT_ID.fullmatch(event_id):
            raise ValueError("invalid event_id")
        if not isinstance(decision_record, dict) or list(
            DECISION_RECORD_VALIDATOR.iter_errors(decision_record)
        ):
            raise ValueError("invalid decision_record")
        occurred_at = decision_record["occurredAt"]
        occurred_at_epoch_us = _timestamp_to_epoch_us(occurred_at)
        policy_id = decision_record["policyContext"]["policyId"]
        decision_result = decision_record["decision"]["result"]
        try:
            with self._pool.connection(timeout=self._pool_timeout) as connection:
                with connection.transaction():
                    self._set_transaction_context(connection, tenant_id)
                    inserted = connection.execute(
                        """
                        INSERT INTO events (
                            tenant_id, event_id, policy_id, decision_result,
                            occurred_at, occurred_at_epoch_us, payload
                        )
                        VALUES (%s, %s, %s, %s, %s, %s, %s)
                        ON CONFLICT (tenant_id, event_id) DO NOTHING
                        RETURNING event_id
                        """,
                        (
                            tenant_id,
                            event_id,
                            policy_id,
                            decision_result,
                            occurred_at,
                            occurred_at_epoch_us,
                            self._jsonb(decision_record),
                        ),
                    ).fetchone()
                    if inserted is not None:
                        return True
                    existing = connection.execute(
                        "SELECT payload FROM events "
                        "WHERE tenant_id = %s AND event_id = %s",
                        (tenant_id, event_id),
                    ).fetchone()
                    if existing is None:
                        raise RuntimeError(
                            "event conflict could not be resolved in the tenant scope"
                        )
                    if existing[0] != decision_record:
                        raise ValueError(
                            "event_id already exists with different decision content"
                        )
                    return False
        except (
            self._psycopg_error,
            self._pool_timeout_error,
            self._pool_overload_error,
        ) as exc:
            raise self._translate_database_error(exc) from exc

    def query(
        self,
        tenant_id: str,
        *,
        limit: int,
        offset: int,
        policy_id: str | None = None,
        decision_result: str | None = None,
    ) -> tuple[list[dict[str, Any]], int]:
        self._validate_tenant(tenant_id)
        if type(limit) is not int or limit < 1:
            raise ValueError("limit must be a positive integer")
        if type(offset) is not int or offset < 0:
            raise ValueError("offset must be a non-negative integer")
        if policy_id is not None and (
            not isinstance(policy_id, str) or not _EVENT_ID.fullmatch(policy_id)
        ):
            raise ValueError("invalid policy_id")
        if decision_result is not None and decision_result not in {
            "allow",
            "deny",
            "defer",
        }:
            raise ValueError("invalid decision_result")

        clauses = ["tenant_id = %s"]
        parameters: list[Any] = [tenant_id]
        if policy_id is not None:
            clauses.append("policy_id = %s")
            parameters.append(policy_id)
        if decision_result is not None:
            clauses.append("decision_result = %s")
            parameters.append(decision_result)
        where = " WHERE " + " AND ".join(clauses)
        try:
            with self._pool.connection(timeout=self._pool_timeout) as connection:
                with connection.transaction():
                    self._set_transaction_context(connection, tenant_id)
                    total = connection.execute(
                        "SELECT COUNT(*) FROM events" + where, parameters
                    ).fetchone()[0]
                    rows = connection.execute(
                        "SELECT event_id, payload FROM events"
                        + where
                        + " ORDER BY occurred_at_epoch_us DESC, event_id ASC "
                        "LIMIT %s OFFSET %s",
                        [*parameters, limit, offset],
                    ).fetchall()
            return [
                {"eventId": event_id, "decisionRecord": payload}
                for event_id, payload in rows
            ], total
        except (self._psycopg_error, self._pool_timeout_error) as exc:
            raise self._translate_database_error(exc) from exc

    def health(self) -> bool:
        try:
            with self._pool.connection(timeout=self._pool_timeout) as connection:
                with connection.transaction():
                    connection.execute("SELECT COUNT(*) FROM events").fetchone()
            return True
        except (
            self._psycopg_error,
            self._pool_timeout_error,
            self._pool_overload_error,
        ):
            return False

    def pool_stats(self) -> dict[str, int]:
        """Return bounded pool counters for diagnostics and qualification."""
        stats = self._pool.get_stats()
        return {
            key: int(stats.get(key, 0) or 0)
            for key in ("pool_size", "pool_available", "requests_waiting", "requests_queued")
        }

    def close(self) -> None:
        self._pool.close()

                        ),
                        event_id TEXT NOT NULL CHECK (
                            event_id ~ '^[A-Za-z0-9][A-Za-z0-9._:-]{0,127}                        occurred_at TEXT NOT NULL,
                        occurred_at_epoch_us BIGINT NOT NULL,
                        payload JSONB NOT NULL,
                        PRIMARY KEY (tenant_id, event_id)
                    )
                    """
                )
                connection.execute(
                    "CREATE INDEX IF NOT EXISTS events_tenant_policy_idx "
                    "ON events (tenant_id, policy_id, occurred_at_epoch_us DESC, event_id ASC)"
                )
                connection.execute(
                    "CREATE INDEX IF NOT EXISTS events_tenant_result_idx "
                    "ON events (tenant_id, decision_result, occurred_at_epoch_us DESC, event_id ASC)"
                )
                connection.execute(
                    "CREATE INDEX IF NOT EXISTS events_tenant_time_idx "
                    "ON events (tenant_id, occurred_at_epoch_us DESC, event_id ASC)"
                )
                connection.execute("ALTER TABLE events ENABLE ROW LEVEL SECURITY")
                connection.execute("ALTER TABLE events FORCE ROW LEVEL SECURITY")
                role = connection.execute(
                    """
                    SELECT rolsuper, rolbypassrls
                    FROM pg_roles
                    WHERE rolname = current_user
                    """
                ).fetchone()
                if role is None or role[0] or role[1]:
                    raise RuntimeError(
                        "PostgreSQL schema role must not be superuser or BYPASSRLS"
                    )
                connection.execute(
                    """
                    DO $
                    BEGIN
                        IF NOT EXISTS (
                            SELECT 1 FROM pg_policies
                            WHERE schemaname = current_schema()
                              AND tablename = 'events'
                              AND policyname = 'prefetchguard_tenant_isolation'
                        ) THEN
                            EXECUTE 'CREATE POLICY prefetchguard_tenant_isolation '
                                'ON events '
                                'USING (tenant_id = current_setting(''prefetchguard.tenant_id'', true)) '
                                'WITH CHECK (tenant_id = current_setting(''prefetchguard.tenant_id'', true))';
                        END IF;
                    END
                    $$
                    """
                )

    def _verify_schema(self) -> None:
        with self._pool.connection(timeout=self._pool_timeout) as connection:
            with connection.transaction():
                schema = connection.execute(
                    """
                    SELECT
                        relrowsecurity,
                        relforcerowsecurity,
                        pg_get_userbyid(relowner),
                        current_user
                    FROM pg_class
                    WHERE oid = to_regclass('events')
                    """
                ).fetchone()
                if schema is None or schema[0] is not True or schema[1] is not True:
                    raise RuntimeError(
                        "PostgreSQL events table must enforce row-level security"
                    )
                if schema[2] == schema[3]:
                    raise RuntimeError(
                        "PostgreSQL runtime role must not own the events table"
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
                        "PostgreSQL runtime role must not be superuser or BYPASSRLS"
                    )
                policy = connection.execute(
                    """
                    SELECT qual, with_check
                    FROM pg_policies
                    WHERE schemaname = current_schema()
                      AND tablename = 'events'
                      AND policyname = 'prefetchguard_tenant_isolation'
                    """
                ).fetchone()
                if (
                    policy is None
                    or "tenant_id" not in (policy[0] or "")
                    or "current_setting" not in (policy[0] or "")
                    or "prefetchguard.tenant_id" not in (policy[0] or "")
                    or "tenant_id" not in (policy[1] or "")
                    or "current_setting" not in (policy[1] or "")
                    or "prefetchguard.tenant_id" not in (policy[1] or "")
                    or " OR " in (policy[0] or "").upper()
                    or " OR " in (policy[1] or "").upper()
                ):
                    raise RuntimeError("PostgreSQL tenant RLS policy is missing or invalid")
                version = connection.execute(
                    "SELECT version FROM prefetchguard_schema_version "
                    "WHERE component = 'events'"
                ).fetchone()
                if version is None or version[0] != 1:
                    raise RuntimeError("PostgreSQL event schema version is unsupported")

    @staticmethod
    def _validate_tenant(tenant_id: str) -> None:
        if not isinstance(tenant_id, str) or not _EVENT_ID.fullmatch(tenant_id):
            raise ValueError("invalid tenant_id")

    def _translate_database_error(self, exc: Exception) -> RuntimeError:
        return RuntimeError("PostgreSQL storage unavailable")

    def put(
        self, tenant_id: str, event_id: str, decision_record: dict[str, Any]
    ) -> bool:
        self._validate_tenant(tenant_id)
        if not isinstance(event_id, str) or not _EVENT_ID.fullmatch(event_id):
            raise ValueError("invalid event_id")
        if not isinstance(decision_record, dict) or list(
            DECISION_RECORD_VALIDATOR.iter_errors(decision_record)
        ):
            raise ValueError("invalid decision_record")
        occurred_at = decision_record["occurredAt"]
        occurred_at_epoch_us = _timestamp_to_epoch_us(occurred_at)
        policy_id = decision_record["policyContext"]["policyId"]
        decision_result = decision_record["decision"]["result"]
        try:
            with self._pool.connection(timeout=self._pool_timeout) as connection:
                with connection.transaction():
                    self._set_transaction_context(connection, tenant_id)
                    inserted = connection.execute(
                        """
                        INSERT INTO events (
                            tenant_id, event_id, policy_id, decision_result,
                            occurred_at, occurred_at_epoch_us, payload
                        )
                        VALUES (%s, %s, %s, %s, %s, %s, %s)
                        ON CONFLICT (tenant_id, event_id) DO NOTHING
                        RETURNING event_id
                        """,
                        (
                            tenant_id,
                            event_id,
                            policy_id,
                            decision_result,
                            occurred_at,
                            occurred_at_epoch_us,
                            self._jsonb(decision_record),
                        ),
                    ).fetchone()
                    if inserted is not None:
                        return True
                    existing = connection.execute(
                        "SELECT payload FROM events "
                        "WHERE tenant_id = %s AND event_id = %s",
                        (tenant_id, event_id),
                    ).fetchone()
                    if existing is None:
                        raise RuntimeError(
                            "event conflict could not be resolved in the tenant scope"
                        )
                    if existing[0] != decision_record:
                        raise ValueError(
                            "event_id already exists with different decision content"
                        )
                    return False
        except (self._psycopg_error, self._pool_timeout_error) as exc:
            raise self._translate_database_error(exc) from exc

    def query(
        self,
        tenant_id: str,
        *,
        limit: int,
        offset: int,
        policy_id: str | None = None,
        decision_result: str | None = None,
    ) -> tuple[list[dict[str, Any]], int]:
        self._validate_tenant(tenant_id)
        if type(limit) is not int or limit < 1:
            raise ValueError("limit must be a positive integer")
        if type(offset) is not int or offset < 0:
            raise ValueError("offset must be a non-negative integer")
        if policy_id is not None and (
            not isinstance(policy_id, str) or not _EVENT_ID.fullmatch(policy_id)
        ):
            raise ValueError("invalid policy_id")
        if decision_result is not None and decision_result not in {
            "allow",
            "deny",
            "defer",
        }:
            raise ValueError("invalid decision_result")

        clauses = ["tenant_id = %s"]
        parameters: list[Any] = [tenant_id]
        if policy_id is not None:
            clauses.append("policy_id = %s")
            parameters.append(policy_id)
        if decision_result is not None:
            clauses.append("decision_result = %s")
            parameters.append(decision_result)
        where = " WHERE " + " AND ".join(clauses)
        try:
            with self._pool.connection(timeout=self._pool_timeout) as connection:
                with connection.transaction():
                    self._set_transaction_context(connection, tenant_id)
                    total = connection.execute(
                        "SELECT COUNT(*) FROM events" + where, parameters
                    ).fetchone()[0]
                    rows = connection.execute(
                        "SELECT event_id, payload FROM events"
                        + where
                        + " ORDER BY occurred_at_epoch_us DESC, event_id ASC "
                        "LIMIT %s OFFSET %s",
                        [*parameters, limit, offset],
                    ).fetchall()
            return [
                {"eventId": event_id, "decisionRecord": payload}
                for event_id, payload in rows
            ], total
        except (self._psycopg_error, self._pool_timeout_error) as exc:
            raise self._translate_database_error(exc) from exc

    def health(self) -> bool:
        try:
            with self._pool.connection(timeout=self._pool_timeout) as connection:
                with connection.transaction():
                    connection.execute("SELECT 1").fetchone()
            return True
        except (self._psycopg_error, self._pool_timeout_error):
            return False

    def pool_stats(self) -> dict[str, int]:
        """Return bounded pool counters for diagnostics and qualification."""
        stats = self._pool.get_stats()
        return {
            key: int(stats.get(key, 0) or 0)
            for key in ("pool_size", "pool_available", "requests_waiting", "requests_queued")
        }

    def close(self) -> None:
        self._pool.close()

                        ),
                        policy_id TEXT NOT NULL,
                        decision_result TEXT NOT NULL CHECK (
                            decision_result IN ('allow', 'deny', 'defer')
                        ),
                        occurred_at TEXT NOT NULL,
                        occurred_at_epoch_us BIGINT NOT NULL,
                        payload JSONB NOT NULL,
                        PRIMARY KEY (tenant_id, event_id)
                    )
                    """
                )
                connection.execute(
                    "CREATE INDEX IF NOT EXISTS events_tenant_policy_idx "
                    "ON events (tenant_id, policy_id, occurred_at_epoch_us DESC, event_id ASC)"
                )
                connection.execute(
                    "CREATE INDEX IF NOT EXISTS events_tenant_result_idx "
                    "ON events (tenant_id, decision_result, occurred_at_epoch_us DESC, event_id ASC)"
                )
                connection.execute(
                    "CREATE INDEX IF NOT EXISTS events_tenant_time_idx "
                    "ON events (tenant_id, occurred_at_epoch_us DESC, event_id ASC)"
                )
                connection.execute("ALTER TABLE events ENABLE ROW LEVEL SECURITY")
                connection.execute("ALTER TABLE events FORCE ROW LEVEL SECURITY")
                role = connection.execute(
                    """
                    SELECT rolsuper, rolbypassrls
                    FROM pg_roles
                    WHERE rolname = current_user
                    """
                ).fetchone()
                if role is None or role[0] or role[1]:
                    raise RuntimeError(
                        "PostgreSQL schema role must not be superuser or BYPASSRLS"
                    )
                connection.execute(
                    """
                    DO $
                    BEGIN
                        IF NOT EXISTS (
                            SELECT 1 FROM pg_policies
                            WHERE schemaname = current_schema()
                              AND tablename = 'events'
                              AND policyname = 'prefetchguard_tenant_isolation'
                        ) THEN
                            EXECUTE 'CREATE POLICY prefetchguard_tenant_isolation '
                                'ON events '
                                'USING (tenant_id = current_setting(''prefetchguard.tenant_id'', true)) '
                                'WITH CHECK (tenant_id = current_setting(''prefetchguard.tenant_id'', true))';
                        END IF;
                    END
                    $$
                    """
                )

    def _verify_schema(self) -> None:
        with self._pool.connection(timeout=self._pool_timeout) as connection:
            with connection.transaction():
                schema = connection.execute(
                    """
                    SELECT
                        relrowsecurity,
                        relforcerowsecurity,
                        pg_get_userbyid(relowner),
                        current_user
                    FROM pg_class
                    WHERE oid = to_regclass('events')
                    """
                ).fetchone()
                if schema is None or schema[0] is not True or schema[1] is not True:
                    raise RuntimeError(
                        "PostgreSQL events table must enforce row-level security"
                    )
                if schema[2] == schema[3]:
                    raise RuntimeError(
                        "PostgreSQL runtime role must not own the events table"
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
                        "PostgreSQL runtime role must not be superuser or BYPASSRLS"
                    )
                policy = connection.execute(
                    """
                    SELECT qual, with_check
                    FROM pg_policies
                    WHERE schemaname = current_schema()
                      AND tablename = 'events'
                      AND policyname = 'prefetchguard_tenant_isolation'
                    """
                ).fetchone()
                if (
                    policy is None
                    or "tenant_id" not in (policy[0] or "")
                    or "current_setting" not in (policy[0] or "")
                    or "prefetchguard.tenant_id" not in (policy[0] or "")
                    or "tenant_id" not in (policy[1] or "")
                    or "current_setting" not in (policy[1] or "")
                    or "prefetchguard.tenant_id" not in (policy[1] or "")
                    or " OR " in (policy[0] or "").upper()
                    or " OR " in (policy[1] or "").upper()
                ):
                    raise RuntimeError("PostgreSQL tenant RLS policy is missing or invalid")
                version = connection.execute(
                    "SELECT version FROM prefetchguard_schema_version "
                    "WHERE component = 'events'"
                ).fetchone()
                if version is None or version[0] != 1:
                    raise RuntimeError("PostgreSQL event schema version is unsupported")

    @staticmethod
    def _validate_tenant(tenant_id: str) -> None:
        if not isinstance(tenant_id, str) or not _EVENT_ID.fullmatch(tenant_id):
            raise ValueError("invalid tenant_id")

    def _translate_database_error(self, exc: Exception) -> RuntimeError:
        return RuntimeError("PostgreSQL storage unavailable")

    def put(
        self, tenant_id: str, event_id: str, decision_record: dict[str, Any]
    ) -> bool:
        self._validate_tenant(tenant_id)
        if not isinstance(event_id, str) or not _EVENT_ID.fullmatch(event_id):
            raise ValueError("invalid event_id")
        if not isinstance(decision_record, dict) or list(
            DECISION_RECORD_VALIDATOR.iter_errors(decision_record)
        ):
            raise ValueError("invalid decision_record")
        occurred_at = decision_record["occurredAt"]
        occurred_at_epoch_us = _timestamp_to_epoch_us(occurred_at)
        policy_id = decision_record["policyContext"]["policyId"]
        decision_result = decision_record["decision"]["result"]
        try:
            with self._pool.connection(timeout=self._pool_timeout) as connection:
                with connection.transaction():
                    self._set_transaction_context(connection, tenant_id)
                    inserted = connection.execute(
                        """
                        INSERT INTO events (
                            tenant_id, event_id, policy_id, decision_result,
                            occurred_at, occurred_at_epoch_us, payload
                        )
                        VALUES (%s, %s, %s, %s, %s, %s, %s)
                        ON CONFLICT (tenant_id, event_id) DO NOTHING
                        RETURNING event_id
                        """,
                        (
                            tenant_id,
                            event_id,
                            policy_id,
                            decision_result,
                            occurred_at,
                            occurred_at_epoch_us,
                            self._jsonb(decision_record),
                        ),
                    ).fetchone()
                    if inserted is not None:
                        return True
                    existing = connection.execute(
                        "SELECT payload FROM events "
                        "WHERE tenant_id = %s AND event_id = %s",
                        (tenant_id, event_id),
                    ).fetchone()
                    if existing is None:
                        raise RuntimeError(
                            "event conflict could not be resolved in the tenant scope"
                        )
                    if existing[0] != decision_record:
                        raise ValueError(
                            "event_id already exists with different decision content"
                        )
                    return False
        except (self._psycopg_error, self._pool_timeout_error) as exc:
            raise self._translate_database_error(exc) from exc

    def query(
        self,
        tenant_id: str,
        *,
        limit: int,
        offset: int,
        policy_id: str | None = None,
        decision_result: str | None = None,
    ) -> tuple[list[dict[str, Any]], int]:
        self._validate_tenant(tenant_id)
        if type(limit) is not int or limit < 1:
            raise ValueError("limit must be a positive integer")
        if type(offset) is not int or offset < 0:
            raise ValueError("offset must be a non-negative integer")
        if policy_id is not None and (
            not isinstance(policy_id, str) or not _EVENT_ID.fullmatch(policy_id)
        ):
            raise ValueError("invalid policy_id")
        if decision_result is not None and decision_result not in {
            "allow",
            "deny",
            "defer",
        }:
            raise ValueError("invalid decision_result")

        clauses = ["tenant_id = %s"]
        parameters: list[Any] = [tenant_id]
        if policy_id is not None:
            clauses.append("policy_id = %s")
            parameters.append(policy_id)
        if decision_result is not None:
            clauses.append("decision_result = %s")
            parameters.append(decision_result)
        where = " WHERE " + " AND ".join(clauses)
        try:
            with self._pool.connection(timeout=self._pool_timeout) as connection:
                with connection.transaction():
                    self._set_transaction_context(connection, tenant_id)
                    total = connection.execute(
                        "SELECT COUNT(*) FROM events" + where, parameters
                    ).fetchone()[0]
                    rows = connection.execute(
                        "SELECT event_id, payload FROM events"
                        + where
                        + " ORDER BY occurred_at_epoch_us DESC, event_id ASC "
                        "LIMIT %s OFFSET %s",
                        [*parameters, limit, offset],
                    ).fetchall()
            return [
                {"eventId": event_id, "decisionRecord": payload}
                for event_id, payload in rows
            ], total
        except (self._psycopg_error, self._pool_timeout_error) as exc:
            raise self._translate_database_error(exc) from exc

    def health(self) -> bool:
        try:
            with self._pool.connection(timeout=self._pool_timeout) as connection:
                with connection.transaction():
                    connection.execute("SELECT 1").fetchone()
            return True
        except (self._psycopg_error, self._pool_timeout_error):
            return False

    def pool_stats(self) -> dict[str, int]:
        """Return bounded pool counters for diagnostics and qualification."""
        stats = self._pool.get_stats()
        return {
            key: int(stats.get(key, 0) or 0)
            for key in ("pool_size", "pool_available", "requests_waiting", "requests_queued")
        }

    def close(self) -> None:
        self._pool.close()
