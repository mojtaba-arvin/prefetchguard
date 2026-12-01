"""Tenant-scoped SQLite storage with a local-only legacy adapter."""
from __future__ import annotations

import json
import sqlite3
from threading import RLock
from typing import Any, Protocol, overload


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

    @staticmethod
    def _require_local(tenant_id: str) -> None:
        if tenant_id != "local":
            raise PermissionError("legacy EventStore supports only the local tenant")

    def put(
        self, tenant_id: str, event_id: str, decision_record: dict[str, Any]
    ) -> bool:
        self._require_local(tenant_id)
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
        return self._legacy_store.query(
            limit=limit,
            offset=offset,
            policy_id=policy_id,
            decision_result=decision_result,
        )

    def health(self) -> bool:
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
        self._connection.execute(
            "CREATE INDEX IF NOT EXISTS idx_events_tenant_policy "
            "ON events(tenant_id, policy_id, occurred_at)"
        )
        self._connection.execute(
            "CREATE INDEX IF NOT EXISTS idx_events_tenant_result "
            "ON events(tenant_id, decision_result, occurred_at)"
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
                payload TEXT NOT NULL,
                PRIMARY KEY (tenant_id, event_id)
            )
            """
        )

    def _migrate_legacy_local_table(self) -> None:
        self._connection.execute("ALTER TABLE events RENAME TO events_legacy_local")
        self._create_events_table()
        self._connection.execute(
            """
            INSERT INTO events(
                tenant_id, event_id, policy_id, decision_result, occurred_at, payload
            )
            SELECT 'local', event_id, policy_id, decision_result, occurred_at, payload
            FROM events_legacy_local
            """
        )
        self._connection.execute("DROP TABLE events_legacy_local")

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
            cursor = self._connection.execute(
                """
                INSERT OR IGNORE INTO events(
                    tenant_id, event_id, policy_id, decision_result, occurred_at, payload
                ) VALUES (?, ?, ?, ?, ?, ?)
                """,
                (
                    tenant_id,
                    event_id,
                    policy["policyId"],
                    decision["result"],
                    record["occurredAt"],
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
                ORDER BY occurred_at DESC, event_id ASC LIMIT ? OFFSET ?
                """,
                [*parameters, limit, offset],
            ).fetchall()
        return [
            {"eventId": event_id, "decisionRecord": json.loads(payload)}
            for event_id, payload in rows
        ], total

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
