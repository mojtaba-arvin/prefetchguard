#!/usr/bin/env python3
"""Disposable PostgreSQL primary/standby failover drill for CI.

This is synthetic, single-run qualification evidence. It does not establish an
availability target, zero data loss, RPO/RTO, or production readiness.
"""
from __future__ import annotations

import json
import os
import subprocess
import sys
import time
from datetime import datetime, timezone
from pathlib import Path
from uuid import uuid4

import psycopg
from psycopg import sql
from psycopg.conninfo import make_conninfo

ROOT = Path(__file__).resolve().parents[2]
COMPOSE = ROOT / "deploy/collector/postgres-ha/compose.yaml"
ADMIN_DSN = os.environ.get(
    "PREFETCHGUARD_HA_ADMIN_DSN",
    "postgresql://postgres:postgres@127.0.0.1:55432/prefetchguard_ha",
)
STANDBY_ADMIN_DSN = os.environ.get(
    "PREFETCHGUARD_HA_STANDBY_DSN",
    "postgresql://postgres:postgres@127.0.0.1:55433/prefetchguard_ha",
)
ARTIFACT_DIR = Path(os.environ.get("PREFETCHGUARD_HA_ARTIFACT_DIR", "artifacts/postgres-ha"))
FIXTURE = ROOT / "schemas/decision/fixtures/valid/allow.json"


def compose(*args: str) -> str:
    result = subprocess.run(
        ["docker", "compose", "-f", str(COMPOSE), *args],
        cwd=ROOT,
        check=True,
        text=True,
        capture_output=True,
    )
    return result.stdout.strip()


def wait_until(description: str, predicate, timeout: float = 90.0) -> None:
    deadline = time.monotonic() + timeout
    last_error = None
    while time.monotonic() < deadline:
        try:
            if predicate():
                return
        except Exception as exc:  # transient startup/replication errors
            last_error = str(exc)
        time.sleep(1)
    raise RuntimeError(f"timed out waiting for {description}: {last_error or 'condition false'}")


def create_roles() -> tuple[str, str]:
    suffix = uuid4().hex[:12]
    migrator = f"pg_migrator_{suffix}"
    runtime = f"pg_runtime_{suffix}"
    with psycopg.connect(ADMIN_DSN, autocommit=True) as conn:
        conn.execute(sql.SQL("CREATE ROLE {} LOGIN PASSWORD %s").format(sql.Identifier(migrator)), ("migration-secret",))
        conn.execute(sql.SQL("CREATE ROLE {} LOGIN PASSWORD %s").format(sql.Identifier(runtime)), ("runtime-secret",))
        for role in (migrator, runtime):
            conn.execute(sql.SQL("GRANT CONNECT ON DATABASE prefetchguard_ha TO {}").format(sql.Identifier(role)))
        conn.execute(sql.SQL("GRANT USAGE, CREATE ON SCHEMA public TO {}").format(sql.Identifier(migrator)))
        conn.execute(sql.SQL("GRANT USAGE ON SCHEMA public TO {}").format(sql.Identifier(runtime)))
        conn.execute(
            sql.SQL("ALTER DEFAULT PRIVILEGES FOR ROLE {} IN SCHEMA public GRANT SELECT, INSERT, UPDATE, DELETE ON TABLES TO {}").format(
                sql.Identifier(migrator), sql.Identifier(runtime)
            )
        )
    return migrator, runtime


def wait_for_replica() -> None:
    def caught_up() -> bool:
        with psycopg.connect(ADMIN_DSN) as primary, psycopg.connect(STANDBY_ADMIN_DSN) as standby:
            flush_lsn = primary.execute("SELECT pg_current_wal_flush_lsn()").fetchone()[0]
            lag = standby.execute("SELECT pg_wal_lsn_diff(%s, pg_last_wal_replay_lsn())", (flush_lsn,)).fetchone()[0]
            return lag is not None and lag <= 0
    wait_until("standby replay to catch up with primary flush LSN", caught_up)


def main() -> int:
    from prefetchguard_collector import PostgresEventStore
    import copy

    report: dict = {
        "schema_version": 1,
        "kind": "synthetic_postgres_primary_standby_failover_drill",
        "source_sha": os.environ.get("GITHUB_SHA", "unknown"),
        "started_at": datetime.now(timezone.utc).isoformat(),
        "postgres_image": "postgres:16 (resolved digest captured by workflow)",
        "topology": {"postgres_nodes": 2, "independent_store_clients": 2, "replication": "streaming asynchronous"},
        "claims": {"zero_data_loss": False, "sla": False, "rpo_rto": False, "production_readiness": False},
        "cases": [],
    }
    started = time.monotonic()
    migrator, runtime = create_roles()
    migrator_dsn = make_conninfo(ADMIN_DSN, user=migrator, password="migration-secret")
    runtime_primary_dsn = make_conninfo(ADMIN_DSN, user=runtime, password="runtime-secret")
    runtime_standby_dsn = make_conninfo(STANDBY_ADMIN_DSN, user=runtime, password="runtime-secret")
    stores: list[PostgresEventStore] = []
    try:
        migration_store = PostgresEventStore(migrator_dsn, pool_size=1, initialize_schema=True)
        migration_store.close()
        first = PostgresEventStore(runtime_primary_dsn, pool_size=2, pool_timeout=1, initialize_schema=False)
        second = PostgresEventStore(runtime_primary_dsn, pool_size=2, pool_timeout=1, initialize_schema=False)
        stores = [first, second]
        tenant_a, tenant_b = "tenant-" + uuid4().hex[:12], "tenant-" + uuid4().hex[:12]
        event_a, event_b = "event-" + uuid4().hex[:12], "event-" + uuid4().hex[:12]
        record = json.loads(FIXTURE.read_text(encoding="utf-8"))
        first.put(tenant_a, event_a, record)
        second.put(tenant_b, event_b, record)
        assert first.query(tenant_a, limit=10, offset=0)[1] == 1
        assert first.query(tenant_b, limit=10, offset=0)[1] == 0
        assert second.query(tenant_b, limit=10, offset=0)[1] == 1
        wait_for_replica()
        report["cases"].append({"case": "two_independent_clients_and_tenant_isolation", "result": "passed", "events_acknowledged": 2})
        for store in stores:
            store.close()
        stores = []

        compose("stop", "primary")
        compose("exec", "-T", "standby", "bash", "-ec", 'pg_ctl -D "$PGDATA" promote -w')
        def is_promoted() -> bool:
            with psycopg.connect(STANDBY_ADMIN_DSN) as connection:
                return connection.execute(
                    "SELECT NOT pg_is_in_recovery()"
                ).fetchone()[0]

        wait_until("standby promotion", is_promoted)
        recovered_a = PostgresEventStore(runtime_standby_dsn, pool_size=2, pool_timeout=1, initialize_schema=False)
        recovered_b = PostgresEventStore(runtime_standby_dsn, pool_size=2, pool_timeout=1, initialize_schema=False)
        stores = [recovered_a, recovered_b]
        assert recovered_a.query(tenant_a, limit=10, offset=0)[1] == 1
        assert recovered_b.query(tenant_b, limit=10, offset=0)[1] == 1
        assert recovered_a.put(tenant_a, event_a, record) is False
        conflicting = copy.deepcopy(record)
        conflicting["occurredAt"] = "2026-01-02T00:00:00Z"
        try:
            recovered_b.put(tenant_a, event_a, conflicting)
        except ValueError:
            pass
        else:
            raise AssertionError("conflicting retry under the same tenant/event ID was accepted")
        report["cases"].append({"case": "promote_standby_and_recover_two_clients", "result": "passed", "previously_acknowledged_events_recovered": 2, "duplicate_retry": "idempotently_rejected", "conflicting_retry": "rejected"})
        report["cases"].append({"case": "network_partition_and_ambiguous_commit", "result": "not_exercised", "reason": "requires an independently controlled proxy/fencing fault injector"})
        report["cases"].append({"case": "replica_process_drain_and_http_readiness", "result": "not_exercised", "reason": "this drill validates independent storage clients, not separately deployed ASGI containers"})
        report["elapsed_seconds"] = round(time.monotonic() - started, 3)
        report["result"] = "partial_pass"
        report["limitations"] = [
            "Single CI run; no repeated three-run sample.",
            "Asynchronous streaming replication; only writes observed replayed before promotion are asserted.",
            "No network partition, fencing, ambiguous-commit response loss, pool exhaustion, slow-query injection, or ASGI container restart.",
            "No deployment-owned host, storage, CPU, memory, or managed database qualification.",
        ]
        return 0
    finally:
        for store in stores:
            store.close()
        report["finished_at"] = datetime.now(timezone.utc).isoformat()
        report["elapsed_seconds"] = round(time.monotonic() - started, 3)
        ARTIFACT_DIR.mkdir(parents=True, exist_ok=True)
        (ARTIFACT_DIR / "postgres-ha-drill.json").write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except Exception as exc:
        print(f"PostgreSQL HA drill failed: {exc}", file=sys.stderr)
        raise
