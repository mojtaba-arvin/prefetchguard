#!/usr/bin/env python3
"""Disposable PostgreSQL HA fault-injection and multi-replica drill.

The report is synthetic qualification evidence, not an SLA, RPO/RTO guarantee,
zero-data-loss claim, or production-readiness certification.
"""
from __future__ import annotations

import json
import os
import subprocess
import sys
import time
import urllib.error
import urllib.request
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
ARTIFACT_DIR = Path(
    os.environ.get("PREFETCHGUARD_HA_ARTIFACT_DIR", "artifacts/postgres-ha")
)
FIXTURE = ROOT / "schemas/decision/fixtures/valid/allow.json"
API_TOKEN = "synthetic-ha-drill-token"


def compose(*args: str) -> str:
    result = subprocess.run(
        ["docker", "compose", "-f", str(COMPOSE), *args],
        cwd=ROOT,
        check=True,
        text=True,
        capture_output=True,
    )
    return result.stdout.strip()


def docker(*args: str) -> str:
    result = subprocess.run(
        ["docker", *args], cwd=ROOT, check=True, text=True, capture_output=True
    )
    return result.stdout.strip()


def wait_until(description: str, predicate, timeout: float = 90.0) -> None:
    deadline = time.monotonic() + timeout
    last_error = None
    while time.monotonic() < deadline:
        try:
            if predicate():
                return
        except Exception as exc:
            last_error = str(exc)
        time.sleep(1)
    raise RuntimeError(
        f"timed out waiting for {description}: {last_error or 'condition false'}"
    )


def create_roles() -> tuple[str, str]:
    suffix = uuid4().hex[:12]
    migrator = f"pg_migrator_{suffix}"
    runtime = f"pg_runtime_{suffix}"
    with psycopg.connect(ADMIN_DSN, autocommit=True) as conn:
        conn.execute(
            sql.SQL("CREATE ROLE {} LOGIN PASSWORD %s").format(
                sql.Identifier(migrator)
            ),
            ("migration-secret",),
        )
        conn.execute(
            sql.SQL("CREATE ROLE {} LOGIN PASSWORD %s").format(sql.Identifier(runtime)),
            ("runtime-secret",),
        )
        for role in (migrator, runtime):
            conn.execute(
                sql.SQL("GRANT CONNECT ON DATABASE prefetchguard_ha TO {}").format(
                    sql.Identifier(role)
                )
            )
        conn.execute(
            sql.SQL("GRANT USAGE, CREATE ON SCHEMA public TO {}").format(
                sql.Identifier(migrator)
            )
        )
        conn.execute(
            sql.SQL("GRANT USAGE ON SCHEMA public TO {}").format(
                sql.Identifier(runtime)
            )
        )
        conn.execute(
            sql.SQL(
                "ALTER DEFAULT PRIVILEGES FOR ROLE {} IN SCHEMA public "
                "GRANT SELECT, INSERT, UPDATE, DELETE ON TABLES TO {}"
            ).format(sql.Identifier(migrator), sql.Identifier(runtime))
        )
    return migrator, runtime


def wait_for_replica() -> None:
    def caught_up() -> bool:
        with psycopg.connect(ADMIN_DSN) as primary, psycopg.connect(
            STANDBY_ADMIN_DSN
        ) as standby:
            flush_lsn = primary.execute(
                "SELECT pg_current_wal_flush_lsn()"
            ).fetchone()[0]
            replay_lsn = standby.execute(
                "SELECT pg_last_wal_replay_lsn()"
            ).fetchone()[0]
            if replay_lsn is None:
                return False
            return standby.execute(
                "SELECT pg_wal_lsn_diff(%s, %s) <= 0", (flush_lsn, replay_lsn)
            ).fetchone()[0]
    wait_until("standby replay to catch up with primary flush LSN", caught_up)


def request_json(port: int, path: str, *, method: str = "GET", payload=None):
    data = None if payload is None else json.dumps(payload).encode("utf-8")
    request = urllib.request.Request(
        f"http://127.0.0.1:{port}{path}",
        data=data,
        method=method,
        headers={
            "Authorization": f"Bearer {API_TOKEN}",
            "Content-Type": "application/json",
        },
    )
    try:
        with urllib.request.urlopen(request, timeout=5) as response:
            return response.status, json.loads(response.read().decode("utf-8"))
    except urllib.error.HTTPError as exc:
        return exc.code, json.loads(exc.read().decode("utf-8"))


def run_two_asgi_replicas(runtime_dsn: str, event_id: str, record: dict) -> None:
    processes: dict[int, subprocess.Popen] = {}
    ports = (58081, 58082)

    def launch(port: int) -> subprocess.Popen:
        environment = os.environ.copy()
        environment.update(
            {
                "PYTHONPATH": str(ROOT / "services/collector/src"),
                "PREFETCHGUARD_STORAGE_BACKEND": "postgres",
                "PREFETCHGUARD_POSTGRES_DSN": runtime_dsn,
                "PREFETCHGUARD_POSTGRES_POOL_SIZE": "2",
                "PREFETCHGUARD_API_TOKEN": API_TOKEN,
                "PREFETCHGUARD_DB": "/tmp/prefetchguard-unused.sqlite3",
            }
        )
        return subprocess.Popen(
            [
                sys.executable,
                "-m",
                "uvicorn",
                "prefetchguard_collector.asgi:app",
                "--host",
                "127.0.0.1",
                "--port",
                str(port),
                "--log-level",
                "warning",
            ],
            cwd=ROOT,
            env=environment,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.STDOUT,
        )

    try:
        for port in ports:
            processes[port] = launch(port)
            wait_until(
                f"ASGI replica on port {port} readiness",
                lambda p=port: (
                    processes[p].poll() is None and request_json(p, "/readyz")[0] == 200
                ),
                timeout=60,
            )

        envelope = {
            "schemaVersion": "1.0.0",
            "events": [{"eventId": event_id, "decisionRecord": record}],
        }
        write_status, write_body = request_json(
            ports[0], "/v1/events:batch", method="POST", payload=envelope
        )
        if write_status != 200 or event_id not in write_body.get("accepted", []):
            raise AssertionError(
                f"replica A failed to ingest: {write_status} {write_body}"
            )
        read_status, read_body = request_json(ports[1], "/v1/events")
        if read_status != 200 or read_body.get("total") != 1:
            raise AssertionError(
                f"replica B did not observe replica A write: {read_status} {read_body}"
            )

        processes[ports[0]].terminate()
        processes[ports[0]].wait(timeout=10)
        read_status, read_body = request_json(ports[1], "/v1/events")
        if read_status != 200 or read_body.get("total") != 1:
            raise AssertionError(
                "surviving replica did not remain available after peer drain"
            )

        processes[ports[0]] = launch(ports[0])
        wait_until(
            "restarted ASGI replica readiness",
            lambda: (
                processes[ports[0]].poll() is None
                and request_json(ports[0], "/readyz")[0] == 200
            ),
            timeout=60,
        )
        read_status, read_body = request_json(ports[0], "/v1/events")
        if read_status != 200 or read_body.get("total") != 1:
            raise AssertionError(
                "restarted replica did not recover shared persisted state"
            )
    finally:
        for process in processes.values():
            if process.poll() is None:
                process.terminate()
        for process in processes.values():
            try:
                process.wait(timeout=10)
            except subprocess.TimeoutExpired:
                process.kill()
                process.wait(timeout=5)


def main() -> int:
    import copy

    from prefetchguard_collector import PostgresEventStore

    report: dict = {
        "schema_version": 1,
        "kind": "synthetic_postgres_ha_fault_injection_and_multi_replica_drill",
        "source_sha": os.environ.get("GITHUB_SHA", "unknown"),
        "started_at": datetime.now(timezone.utc).isoformat(),
        "postgres_image": "postgres:16",
        "postgres_image_digest": (
            (ROOT / "postgres-image-digest.txt").read_text(encoding="utf-8").strip()
            if (ROOT / "postgres-image-digest.txt").exists()
            else "not-captured"
        ),
        "qualification_attempt": os.environ.get("QUALIFICATION_ATTEMPT", "local"),
        "topology": {
            "postgres_nodes": 2,
            "collector_asgi_replicas": 2,
            "storage_clients": 2,
            "replication": "streaming asynchronous",
        },
        "claims": {
            "zero_data_loss": False,
            "sla": False,
            "rpo_rto": False,
            "production_readiness": False,
        },
        "cases": [],
    }
    started = time.monotonic()
    stores: list[PostgresEventStore] = []
    try:
        migrator, runtime = create_roles()
        migrator_dsn = make_conninfo(
            ADMIN_DSN, user=migrator, password="migration-secret"
        )
        runtime_primary_dsn = make_conninfo(
            ADMIN_DSN, user=runtime, password="runtime-secret"
        )
        runtime_standby_dsn = make_conninfo(
            STANDBY_ADMIN_DSN, user=runtime, password="runtime-secret"
        )
        migration_store = PostgresEventStore(
            migrator_dsn, pool_size=1, initialize_schema=True
        )
        migration_store.close()

        first = PostgresEventStore(
            runtime_primary_dsn, pool_size=2, pool_timeout=1, initialize_schema=False
        )
        second = PostgresEventStore(
            runtime_primary_dsn, pool_size=2, pool_timeout=1, initialize_schema=False
        )
        stores = [first, second]
        tenant_a = "tenant-" + uuid4().hex[:12]
        tenant_b = "tenant-" + uuid4().hex[:12]
        event_a = "event-" + uuid4().hex[:12]
        event_b = "event-" + uuid4().hex[:12]
        record = json.loads(FIXTURE.read_text(encoding="utf-8"))
        first.put(tenant_a, event_a, record)
        second.put(tenant_b, event_b, record)
        if first.query(tenant_a, limit=10, offset=0)[1] != 1:
            raise AssertionError("tenant A event missing on primary")
        if first.query(tenant_b, limit=10, offset=0)[1] != 0:
            raise AssertionError("tenant B event leaked into tenant A")
        if second.query(tenant_b, limit=10, offset=0)[1] != 1:
            raise AssertionError("tenant B event missing on primary")
        wait_for_replica()
        report["cases"].append(
            {
                "case": "independent_storage_clients_and_tenant_isolation",
                "result": "passed",
                "acknowledged_events": 2,
            }
        )

        ambiguous_event = "event-" + uuid4().hex[:12]
        first.put(tenant_a, ambiguous_event, record)
        if second.put(tenant_a, ambiguous_event, record) is not False:
            raise AssertionError(
                "retry after simulated lost acknowledgement was not idempotent"
            )
        report["cases"].append(
            {
                "case": "ambiguous_commit_lost_response_retry",
                "result": "passed",
                "simulation": (
                    "commit completed; test intentionally discarded first return value"
                ),
                "retry_created_duplicate": False,
            }
        )

        limited_pool = PostgresEventStore(
            runtime_primary_dsn, pool_size=1, pool_timeout=0.2,
            statement_timeout_ms=100, initialize_schema=False,
        )
        try:
            with limited_pool._pool.connection(timeout=1):
                try:
                    limited_pool.query(tenant_a, limit=1, offset=0)
                except RuntimeError as exc:
                    if "unavailable" not in str(exc):
                        raise
                else:
                    raise AssertionError(
                        "pool exhaustion did not fail within its configured bound"
                    )
        finally:
            limited_pool.close()
        report["cases"].append(
            {
                "case": "bounded_pool_exhaustion",
                "result": "passed",
                "configured_pool_size": 1,
                "configured_pool_timeout_seconds": 0.2,
            }
        )

        locked_store = PostgresEventStore(
            runtime_primary_dsn, pool_size=1, pool_timeout=1,
            statement_timeout_ms=100, initialize_schema=False,
        )
        try:
            with psycopg.connect(ADMIN_DSN) as lock_connection:
                lock_connection.execute("LOCK TABLE events IN ACCESS EXCLUSIVE MODE")
                try:
                    try:
                        locked_store.query(tenant_a, limit=1, offset=0)
                    except RuntimeError as exc:
                        if "unavailable" not in str(exc):
                            raise
                    else:
                        raise AssertionError(
                            "lock contention ignored statement timeout"
                        )
                finally:
                    lock_connection.rollback()
        finally:
            locked_store.close()
        report["cases"].append(
            {
                "case": "slow_storage_lock_contention_statement_timeout",
                "result": "passed",
                "configured_statement_timeout_ms": 100,
            }
        )

        standby_id = compose("ps", "-q", "standby")
        inspect = json.loads(docker("inspect", standby_id))[0]
        network = next(iter(inspect["NetworkSettings"]["Networks"]))
        docker("network", "disconnect", network, standby_id)
        partition_event = "event-" + uuid4().hex[:12]
        try:
            if not first.put(tenant_a, partition_event, record):
                raise AssertionError("partition test event unexpectedly existed")
            report["cases"].append(
                {
                    "case": "standby_network_partition_while_primary_remains_writable",
                    "result": "passed",
                    "primary_acknowledged_event": partition_event,
                }
            )
        finally:
            docker("network", "connect", "--alias", "standby", network, standby_id)
        wait_for_replica()
        if first.query(tenant_a, limit=20, offset=0)[1] != 3:
            raise AssertionError("primary did not retain both tenant A events")
        with psycopg.connect(STANDBY_ADMIN_DSN) as standby:
            replayed = standby.execute(
                "SELECT COUNT(*) FROM events WHERE tenant_id = %s",
                (tenant_a,),
            ).fetchone()[0]
        if replayed != 3:
            raise AssertionError(
                "standby did not replay the acknowledged event after reconnect"
            )
        report["cases"].append(
            {
                "case": "standby_reconnect_and_wal_catchup",
                "result": "passed",
                "replayed_tenant_a_events": replayed,
            }
        )

        for store in stores:
            store.close()
        stores = []
        primary_id = compose("ps", "-q", "primary")
        docker("network", "disconnect", network, primary_id)
        if docker("inspect", "-f", "{{.State.Running}}", primary_id) != "true":
            raise AssertionError("old primary stopped before the partition/fencing case")
        report["cases"].append(
            {
                "case": "old_primary_network_partition_before_manual_fencing",
                "result": "passed",
                "old_primary_still_running_while_isolated": True,
            }
        )
        compose("kill", "-s", "SIGKILL", "primary")
        if docker("inspect", "-f", "{{.State.Running}}", primary_id) != "false":
            raise AssertionError("old primary was not fenced before standby promotion")
        report["cases"].append(
            {
                "case": "old_primary_fenced_before_standby_promotion",
                "result": "passed",
                "old_primary_running_at_promotion": False,
            }
        )
        compose(
            "exec", "-T", "standby", "bash", "-ec", 'pg_ctl -D "$PGDATA" promote -w'
        )

        def is_promoted() -> bool:
            with psycopg.connect(STANDBY_ADMIN_DSN) as connection:
                return connection.execute(
                    "SELECT NOT pg_is_in_recovery()"
                ).fetchone()[0]

        wait_until("standby promotion", is_promoted)
        if compose("ps", "-q", "--status", "running", "primary"):
            raise AssertionError("old primary is still running after failover")
        report["cases"].append(
            {
                "case": "abrupt_primary_loss_and_standby_promotion",
                "result": "passed",
                "old_primary_running": False,
            }
        )

        recovered_a = PostgresEventStore(
            runtime_standby_dsn, pool_size=2, pool_timeout=1, initialize_schema=False
        )
        recovered_b = PostgresEventStore(
            runtime_standby_dsn, pool_size=2, pool_timeout=1, initialize_schema=False
        )
        stores = [recovered_a, recovered_b]
        if recovered_a.query(tenant_a, limit=20, offset=0)[1] != 3:
            raise AssertionError(
                "promoted standby lost a replay-confirmed tenant A event"
            )
        if recovered_b.query(tenant_b, limit=20, offset=0)[1] != 1:
            raise AssertionError("promoted standby lost tenant B event")
        if recovered_a.put(tenant_a, event_a, record) is not False:
            raise AssertionError("duplicate event was not idempotent after promotion")
        conflicting = copy.deepcopy(record)
        conflicting["occurredAt"] = "2026-01-02T00:00:00Z"
        try:
            recovered_b.put(tenant_a, event_a, conflicting)
        except ValueError:
            pass
        else:
            raise AssertionError(
                "conflicting retry under the same tenant/event ID was accepted"
            )
        report["cases"].append(
            {
                "case": "post_promotion_recovery_idempotency_and_conflict_rejection",
                "result": "passed",
                "recovered_acknowledged_events": 4,
            }
        )

        multi_replica_event = "event-" + uuid4().hex[:12]
        run_two_asgi_replicas(runtime_standby_dsn, multi_replica_event, record)
        report["cases"].append(
            {
                "case": "two_independent_asgi_replicas_share_promoted_storage",
                "result": "passed",
                "replicas": 2,
                "cross_replica_write_read": "passed",
            }
        )
        report["cases"].append(
            {
                "case": "asgi_replica_graceful_drain_restart_and_peer_continuity",
                "result": "passed",
                "replica_count": 2,
                "surviving_replica_served_reads": True,
                "restarted_replica_recovered_persisted_state": True,
            }
        )
        report["result"] = "passed"
        report["limitations"] = [
            (
                "The two PostgreSQL nodes and both ASGI processes run on one "
                "GitHub-hosted VM; this is not multi-host qualification."
            ),
            (
                "The partition isolates the standby from the primary; it does not "
                "inject client-to-primary partitions or prove an automated fencing "
                "controller."
            ),
            (
                "Ambiguous commit is simulated by discarding a successful store "
                "return value; it does not cut a TCP response after server commit."
            ),
            (
                "The two ASGI replicas use the local fixed-tenant token path; shared "
                "PostgreSQL grant-registry process conformance runs in the companion "
                "PostgreSQL conformance job."
            ),
            (
                "Only acknowledged writes replayed before promotion are asserted; "
                "asynchronous replication can lose writes not yet replayed."
            ),
            (
                "No managed database, storage-zone failure, long-duration soak, "
                "measured RPO/RTO, SLA, or production host qualification is performed."
            ),
        ]
        return 0
    except Exception as exc:
        report["result"] = "failed"
        report["error_class"] = type(exc).__name__
        report["error"] = str(exc)[:1000]
        raise
    finally:
        for store in stores:
            store.close()
        report["finished_at"] = datetime.now(timezone.utc).isoformat()
        report["elapsed_seconds"] = round(time.monotonic() - started, 3)
        ARTIFACT_DIR.mkdir(parents=True, exist_ok=True)
        (ARTIFACT_DIR / "postgres-ha-drill.json").write_text(
            json.dumps(report, indent=2) + "\n", encoding="utf-8"
        )


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except Exception as exc:
        print(f"PostgreSQL HA drill failed: {exc}", file=sys.stderr)
        raise
