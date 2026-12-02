#!/usr/bin/env python3
"""Disposable PostgreSQL HA fault-injection and multi-replica drill.

The report is synthetic qualification evidence, not an SLA, RPO/RTO guarantee,
zero-data-loss claim, or production-readiness certification.
"""

from __future__ import annotations

import hashlib
import ipaddress
import json
import os
import resource
import ssl
import subprocess
import sys
import tempfile
import threading
import time
import urllib.error
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta, timezone
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from uuid import uuid4

import psycopg
from postgres_commit_ack_proxy import DropCommitAckProxy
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
    result = subprocess.run(["docker", *args], cwd=ROOT, check=True, text=True, capture_output=True)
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
    raise RuntimeError(f"timed out waiting for {description}: {last_error or 'condition false'}")


def create_roles() -> tuple[str, str]:
    suffix = uuid4().hex[:12]
    migrator = f"prefetchguard_migrator_{suffix}"
    runtime = f"prefetchguard_runtime_{suffix}"
    with psycopg.connect(ADMIN_DSN, autocommit=True) as conn:
        conn.execute(
            sql.SQL("CREATE ROLE {} LOGIN PASSWORD {}").format(
                sql.Identifier(migrator), sql.Literal("migration-secret")
            )
        )
        conn.execute(
            sql.SQL("CREATE ROLE {} LOGIN PASSWORD {}").format(
                sql.Identifier(runtime), sql.Literal("runtime-secret")
            )
        )
        for role in (migrator, runtime):
            conn.execute(
                sql.SQL("GRANT CONNECT ON DATABASE prefetchguard_ha TO {}").format(
                    sql.Identifier(role)
                )
            )
        conn.execute(
            sql.SQL("GRANT USAGE, CREATE ON SCHEMA public TO {}").format(sql.Identifier(migrator))
        )
        conn.execute(sql.SQL("GRANT USAGE ON SCHEMA public TO {}").format(sql.Identifier(runtime)))
        conn.execute(
            sql.SQL(
                "ALTER DEFAULT PRIVILEGES FOR ROLE {} IN SCHEMA public "
                "GRANT SELECT, INSERT, UPDATE, DELETE ON TABLES TO {}"
            ).format(sql.Identifier(migrator), sql.Identifier(runtime))
        )
        conn.execute(
            sql.SQL(
                "ALTER DEFAULT PRIVILEGES FOR ROLE {} IN SCHEMA public "
                "GRANT USAGE, SELECT ON SEQUENCES TO {}"
            ).format(sql.Identifier(migrator), sql.Identifier(runtime))
        )
    return migrator, runtime


def wait_for_replica() -> None:
    def caught_up() -> bool:
        with psycopg.connect(ADMIN_DSN) as primary, psycopg.connect(STANDBY_ADMIN_DSN) as standby:
            flush_lsn = primary.execute("SELECT pg_current_wal_flush_lsn()").fetchone()[0]
            replay_lsn = standby.execute("SELECT pg_last_wal_replay_lsn()").fetchone()[0]
            if replay_lsn is None:
                return False
            return standby.execute(
                "SELECT pg_wal_lsn_diff(%s, %s) <= 0", (flush_lsn, replay_lsn)
            ).fetchone()[0]

    wait_until("standby replay to catch up with primary flush LSN", caught_up)


def request_json(
    port: int,
    path: str,
    *,
    method: str = "GET",
    payload=None,
    token: str = API_TOKEN,
    tenant_id: str | None = None,
    latency_samples: list[float] | None = None,
):
    data = None if payload is None else json.dumps(payload).encode("utf-8")
    headers = {
        "Authorization": f"Bearer {token}",
        "Content-Type": "application/json",
    }
    if tenant_id is not None:
        headers["X-PrefetchGuard-Tenant"] = tenant_id
    request = urllib.request.Request(
        f"http://127.0.0.1:{port}{path}",
        data=data,
        method=method,
        headers=headers,
    )
    started = time.perf_counter()
    try:
        with urllib.request.urlopen(request, timeout=5) as response:
            return response.status, json.loads(response.read().decode("utf-8"))
    except urllib.error.HTTPError as exc:
        return exc.code, json.loads(exc.read().decode("utf-8"))
    finally:
        if latency_samples is not None:
            latency_samples.append(round((time.perf_counter() - started) * 1000, 3))


def timed_call(samples: list[float], function, *args, **kwargs):
    started = time.perf_counter()
    result = function(*args, **kwargs)
    samples.append(round((time.perf_counter() - started) * 1000, 3))
    return result


def latency_summary(samples: list[float]) -> dict[str, float | int] | None:
    if not samples:
        return None
    ordered = sorted(samples)

    def percentile(value: float) -> float:
        index = max(0, min(len(ordered) - 1, int((len(ordered) - 1) * value + 0.999)))
        return round(ordered[index], 3)

    return {
        "samples": len(ordered),
        "min_ms": round(ordered[0], 3),
        "p50_ms": percentile(0.50),
        "p95_ms": percentile(0.95),
        "p99_ms": percentile(0.99),
        "max_ms": round(ordered[-1], 3),
    }


def process_resource_sample(pid: int) -> dict[str, int] | None:
    stat_path = Path(f"/proc/{pid}/stat")
    status_path = Path(f"/proc/{pid}/status")
    if not stat_path.exists() or not status_path.exists():
        return None
    stat_fields = stat_path.read_text(encoding="utf-8").rsplit(")", 1)[1].split()
    rss_kib = None
    for line in status_path.read_text(encoding="utf-8").splitlines():
        if line.startswith("VmRSS:"):
            rss_kib = int(line.split()[1])
            break
    if rss_kib is None:
        return None
    return {
        "rss_kib": rss_kib,
        "cpu_user_ticks": int(stat_fields[11]),
        "cpu_system_ticks": int(stat_fields[12]),
    }


def capture_database_snapshot(report: dict, phase: str, dsn: str, stores: list) -> None:
    with psycopg.connect(dsn) as connection:
        connection_count = connection.execute(
            "SELECT COUNT(*) FROM pg_stat_activity "
            "WHERE datname = current_database() AND backend_type = 'client backend'"
        ).fetchone()[0]
    report["metrics"]["postgres_connection_samples"].append(
        {"phase": phase, "client_connections": connection_count}
    )
    report["metrics"]["event_store_pool_samples"].append(
        {"phase": phase, "stores": [store.pool_stats() for store in stores]}
    )
    for service in ("primary", "standby"):
        container_id = compose("ps", "-q", service)
        if not container_id:
            continue
        try:
            sample = docker(
                "stats",
                "--no-stream",
                "--format",
                "{{.Name}}|{{.CPUPerc}}|{{.MemUsage}}|{{.PIDs}}",
                container_id,
            )
        except subprocess.CalledProcessError:
            continue
        report["metrics"]["postgres_container_resource_samples"].append(
            {"phase": phase, "service": service, "sample": sample}
        )


def run_two_asgi_replicas(
    runtime_dsn: str, event_id: str, record: dict, report: dict
) -> dict[str, list]:
    import jwt
    from cryptography import x509
    from cryptography.hazmat.primitives import hashes, serialization
    from cryptography.hazmat.primitives.asymmetric import rsa
    from cryptography.x509.oid import NameOID
    from prefetchguard_collector import PostgresGrantRegistry, Principal

    issuer = "https://identity.example.test/"
    audience = "prefetchguard-collector"
    admin_subject = "ha-drill-admin"
    subject = "ha-drill-writer"
    tenant_id = "tenant-ha-drill"
    key_id = "prefetchguard-ha-drill"
    registry = PostgresGrantRegistry(runtime_dsn, pool_size=2, initialize_schema=False)
    bootstrap_token = registry.issue_bootstrap_token()
    if not registry.bootstrap_admin(
        bootstrap_token, issuer, admin_subject, "control-plane", "collector-admin"
    ):
        raise AssertionError("grant registry did not bootstrap the synthetic administrator")
    admin_principal = Principal(
        principal_id="oidc-"
        + hashlib.sha256(f"{issuer}\0{admin_subject}".encode("utf-8")).hexdigest(),
        tenant_id="control-plane",
        permissions=frozenset({"identity:admin"}),
    )
    if not registry.grant_role(admin_principal, issuer, subject, tenant_id, "collector-writer"):
        raise AssertionError("grant registry did not grant the synthetic writer role")

    private_key = rsa.generate_private_key(public_exponent=65537, key_size=2048)
    public_jwk = json.loads(jwt.algorithms.RSAAlgorithm.to_jwk(private_key.public_key()))
    public_jwk.update({"kid": key_id, "use": "sig", "alg": "RS256"})
    jwks_payload = json.dumps({"keys": [public_jwk]}).encode("utf-8")

    class JwksHandler(BaseHTTPRequestHandler):
        def do_GET(self):
            if self.path != "/jwks.json":
                self.send_error(404)
                return
            self.send_response(200)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(jwks_payload)))
            self.end_headers()
            self.wfile.write(jwks_payload)

        def log_message(self, _format, *_args):
            return

    now = datetime.now(timezone.utc).replace(tzinfo=None)
    certificate = (
        x509.CertificateBuilder()
        .subject_name(x509.Name([x509.NameAttribute(NameOID.COMMON_NAME, "127.0.0.1")]))
        .issuer_name(x509.Name([x509.NameAttribute(NameOID.COMMON_NAME, "127.0.0.1")]))
        .public_key(private_key.public_key())
        .serial_number(x509.random_serial_number())
        .add_extension(x509.BasicConstraints(ca=True, path_length=None), critical=True)
        .not_valid_before(now - timedelta(minutes=1))
        .not_valid_after(now + timedelta(hours=1))
        .add_extension(
            x509.SubjectAlternativeName([x509.IPAddress(ipaddress.ip_address("127.0.0.1"))]),
            critical=False,
        )
        .sign(private_key, hashes.SHA256())
    )

    with tempfile.TemporaryDirectory(prefix="prefetchguard-jwks-") as temp_dir:
        cert_path = Path(temp_dir) / "jwks-cert.pem"
        key_path = Path(temp_dir) / "jwks-key.pem"
        cert_path.write_bytes(certificate.public_bytes(serialization.Encoding.PEM))
        key_path.write_bytes(
            private_key.private_bytes(
                serialization.Encoding.PEM,
                serialization.PrivateFormat.PKCS8,
                serialization.NoEncryption(),
            )
        )
        server = ThreadingHTTPServer(("127.0.0.1", 0), JwksHandler)
        tls = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
        tls.load_cert_chain(str(cert_path), str(key_path))
        server.socket = tls.wrap_socket(server.socket, server_side=True)
        server_thread = threading.Thread(target=server.serve_forever, daemon=True)
        server_thread.start()
        jwks_url = f"https://127.0.0.1:{server.server_port}/jwks.json"

        def issue_token() -> tuple[str, str]:
            token_id = uuid4().hex
            claims = {
                "iss": issuer,
                "aud": audience,
                "sub": subject,
                "exp": int(time.time()) + 600,
                "iat": int(time.time()),
                "jti": token_id,
            }
            token = jwt.encode(
                claims,
                private_key,
                algorithm="RS256",
                headers={"kid": key_id},
            )
            return token, token_id

        processes: dict[int, subprocess.Popen] = {}
        api_latencies: list[float] = []
        rss_samples: list[dict[str, int | str]] = []
        ports = (58081, 58082)

        def sample_process_rss(phase: str) -> None:
            for port, process in processes.items():
                if process.poll() is None:
                    sample = process_resource_sample(process.pid)
                    if sample is not None:
                        rss_samples.append({"phase": phase, "port": port, **sample})

        def launch(port: int) -> subprocess.Popen:
            environment = os.environ.copy()
            environment.update(
                {
                    "PYTHONPATH": str(ROOT / "services/collector/src"),
                    "PREFETCHGUARD_STORAGE_BACKEND": "postgres",
                    "PREFETCHGUARD_POSTGRES_DSN": runtime_dsn,
                    "PREFETCHGUARD_POSTGRES_POOL_SIZE": "2",
                    "PREFETCHGUARD_GRANTS_BACKEND": "postgres",
                    "PREFETCHGUARD_GRANTS_POSTGRES_DSN": runtime_dsn,
                    "PREFETCHGUARD_GRANTS_POSTGRES_POOL_SIZE": "2",
                    "PREFETCHGUARD_ADMIN_ENABLED": "false",
                    "PREFETCHGUARD_OIDC_ISSUER": issuer,
                    "PREFETCHGUARD_OIDC_AUDIENCE": audience,
                    "PREFETCHGUARD_OIDC_JWKS_URL": jwks_url,
                    "PREFETCHGUARD_OIDC_ROLE_PERMISSIONS": json.dumps(
                        {
                            "collector-reader": ["events:read"],
                            "collector-writer": ["events:read", "events:ingest"],
                            "collector-admin": ["identity:admin"],
                        }
                    ),
                    "PREFETCHGUARD_OIDC_JWKS_TIMEOUT_SECONDS": "5",
                    "PREFETCHGUARD_OIDC_JWKS_CACHE_SECONDS": "30",
                    "PREFETCHGUARD_OIDC_GRANT_TIMEOUT_SECONDS": "2",
                    "PREFETCHGUARD_DB": "/tmp/prefetchguard-unused.sqlite3",
                    "SSL_CERT_FILE": str(cert_path),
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
            token, token_id = issue_token()
            for port in ports:
                processes[port] = launch(port)
                wait_until(
                    f"OIDC/PostgreSQL ASGI replica on port {port} readiness",
                    lambda p=port: (
                        processes[p].poll() is None and request_json(p, "/readyz")[0] == 200
                    ),
                    timeout=60,
                )

            sample_process_rss("both_replicas_ready")
            envelope = {
                "schemaVersion": "1.0.0",
                "events": [{"eventId": event_id, "decisionRecord": record}],
            }
            write_status, write_body = request_json(
                ports[0],
                "/v1/events:batch",
                method="POST",
                payload=envelope,
                token=token,
                tenant_id=tenant_id,
                latency_samples=api_latencies,
            )
            if write_status != 200 or event_id not in write_body.get("accepted", []):
                raise AssertionError(f"replica A failed to ingest: {write_status} {write_body}")
            read_status, read_body = request_json(
                ports[1],
                "/v1/events",
                token=token,
                tenant_id=tenant_id,
                latency_samples=api_latencies,
            )
            if read_status != 200 or read_body.get("total") != 1:
                raise AssertionError(
                    f"replica B did not observe replica A write: {read_status} {read_body}"
                )

            concurrent_api_event = "event-" + uuid4().hex[:12]
            concurrent_envelope = {
                "schemaVersion": "1.0.0",
                "events": [
                    {
                        "eventId": concurrent_api_event,
                        "decisionRecord": record,
                    }
                ],
            }

            def concurrent_api_write(port: int):
                return request_json(
                    port,
                    "/v1/events:batch",
                    method="POST",
                    payload=concurrent_envelope,
                    token=token,
                    tenant_id=tenant_id,
                    latency_samples=api_latencies,
                )

            concurrent_api_ports = (ports[0], ports[1], ports[0], ports[1])
            with ThreadPoolExecutor(max_workers=4) as executor:
                concurrent_api_results = list(
                    executor.map(concurrent_api_write, concurrent_api_ports)
                )
            if any(status != 200 for status, _ in concurrent_api_results):
                raise AssertionError(f"concurrent ASGI writes failed: {concurrent_api_results}")
            read_status, read_body = request_json(
                ports[1],
                "/v1/events",
                token=token,
                tenant_id=tenant_id,
                latency_samples=api_latencies,
            )
            if read_status != 200 or read_body.get("total") != 2:
                raise AssertionError(
                    "concurrent writes across ASGI replicas did not converge to two logical events"
                )
            report["cases"].append(
                {
                    "case": "two_asgi_replicas_concurrent_duplicate_writes",
                    "result": "passed",
                    "replicas": 2,
                    "concurrent_requests": len(concurrent_api_results),
                    "unique_new_event_ids": 1,
                    "logical_total_after": 2,
                }
            )

            if not registry.revoke_token(admin_principal, issuer, token_id):
                raise AssertionError("grant registry did not revoke the active OIDC token")
            revoked_status, _ = request_json(
                ports[1],
                "/v1/events",
                token=token,
                tenant_id=tenant_id,
                latency_samples=api_latencies,
            )
            if revoked_status != 401:
                raise AssertionError(
                    "second replica accepted a token revoked through the shared registry"
                )
            refreshed_token, _ = issue_token()
            refreshed_status, refreshed_body = request_json(
                ports[1],
                "/v1/events",
                token=refreshed_token,
                tenant_id=tenant_id,
                latency_samples=api_latencies,
            )
            if refreshed_status != 200 or refreshed_body.get("total") != 2:
                raise AssertionError(
                    "fresh token with the shared tenant grant did not recover access"
                )
            for _ in range(20):
                sample_status, sample_body = request_json(
                    ports[1],
                    "/v1/events",
                    token=refreshed_token,
                    tenant_id=tenant_id,
                    latency_samples=api_latencies,
                )
                if sample_status != 200 or sample_body.get("total") != 2:
                    raise AssertionError("replica B failed during repeated read sampling")

            sample_process_rss("repeated_reads")
            capture_database_snapshot(report, "during_asgi_replicas", runtime_dsn, [])
            processes[ports[0]].terminate()
            processes[ports[0]].wait(timeout=10)
            surviving_status, surviving_body = request_json(
                ports[1],
                "/v1/events",
                token=refreshed_token,
                tenant_id=tenant_id,
                latency_samples=api_latencies,
            )
            if surviving_status != 200 or surviving_body.get("total") != 2:
                raise AssertionError("surviving replica did not remain available after peer drain")

            sample_process_rss("peer_drained")
            processes[ports[0]] = launch(ports[0])
            wait_until(
                "restarted OIDC/PostgreSQL ASGI replica readiness",
                lambda: (
                    processes[ports[0]].poll() is None
                    and request_json(ports[0], "/readyz")[0] == 200
                ),
                timeout=60,
            )
            restarted_status, restarted_body = request_json(
                ports[0],
                "/v1/events",
                token=refreshed_token,
                tenant_id=tenant_id,
                latency_samples=api_latencies,
            )
            if restarted_status != 200 or restarted_body.get("total") != 2:
                raise AssertionError(
                    "restarted replica did not recover shared grants and persisted state"
                )
            sample_process_rss("after_restart")
            return {
                "api_request_latency_ms": api_latencies,
                "asgi_process_resource_samples": rss_samples,
            }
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
            server.shutdown()
            server.server_close()
            server_thread.join(timeout=5)
            registry.close()


def main() -> int:
    import copy

    from prefetchguard_collector import PostgresEventStore, PostgresGrantRegistry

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
        "metrics": {
            "storage_operation_latency_ms": [],
            "fault_injection_latency_ms": [],
            "api_request_latency_ms": [],
            "replication_catchup_seconds": [],
            "failover_recovery_seconds": None,
            "postgres_connection_samples": [],
            "event_store_pool_samples": [],
            "postgres_container_resource_samples": [],
            "asgi_process_resource_samples": [],
            "cpu_clock_ticks_per_second": os.sysconf("SC_CLK_TCK"),
        },
        "cases": [],
    }
    started = time.monotonic()
    stores: list[PostgresEventStore] = []
    try:
        migrator, runtime = create_roles()
        migrator_dsn = make_conninfo(ADMIN_DSN, user=migrator, password="migration-secret")
        runtime_primary_dsn = make_conninfo(ADMIN_DSN, user=runtime, password="runtime-secret")
        runtime_standby_dsn = make_conninfo(
            STANDBY_ADMIN_DSN, user=runtime, password="runtime-secret"
        )
        migration_store = PostgresEventStore(migrator_dsn, pool_size=1, initialize_schema=True)
        migration_store.close()
        grant_migration_store = PostgresGrantRegistry(
            migrator_dsn, pool_size=1, initialize_schema=True
        )
        grant_migration_store.close()

        first = PostgresEventStore(
            runtime_primary_dsn, pool_size=2, pool_timeout=1, initialize_schema=False
        )
        second = PostgresEventStore(
            runtime_primary_dsn, pool_size=2, pool_timeout=1, initialize_schema=False
        )
        stores = [first, second]
        storage_latencies = report["metrics"]["storage_operation_latency_ms"]
        capture_database_snapshot(report, "before_fault_injection", ADMIN_DSN, stores)
        tenant_a = "tenant-" + uuid4().hex[:12]
        tenant_b = "tenant-" + uuid4().hex[:12]
        event_a = "event-" + uuid4().hex[:12]
        event_b = "event-" + uuid4().hex[:12]
        record = json.loads(FIXTURE.read_text(encoding="utf-8"))
        timed_call(storage_latencies, first.put, tenant_a, event_a, record)
        timed_call(storage_latencies, second.put, tenant_b, event_b, record)
        tenant_a_rows, tenant_a_total = timed_call(
            storage_latencies, first.query, tenant_a, limit=10, offset=0
        )
        tenant_b_rows, tenant_b_total = timed_call(
            storage_latencies, first.query, tenant_b, limit=10, offset=0
        )
        if tenant_a_total != 1 or [row["eventId"] for row in tenant_a_rows] != [event_a]:
            raise AssertionError("tenant A query returned an unexpected event set")
        if tenant_b_total != 1 or [row["eventId"] for row in tenant_b_rows] != [event_b]:
            raise AssertionError("tenant B query returned an unexpected event set")
        if timed_call(storage_latencies, second.query, tenant_b, limit=10, offset=0)[1] != 1:
            raise AssertionError("second storage client could not read tenant B event")

        reset_store = PostgresEventStore(
            runtime_primary_dsn, pool_size=1, pool_timeout=1, initialize_schema=False
        )
        try:
            reset_observed = False
            try:
                with reset_store._pool.connection() as connection:
                    backend_pid = connection.execute("SELECT pg_backend_pid()").fetchone()[0]
                    with psycopg.connect(ADMIN_DSN) as administrator:
                        terminated = administrator.execute(
                            "SELECT pg_terminate_backend(%s)", (backend_pid,)
                        ).fetchone()[0]
                    if not terminated:
                        raise AssertionError("PostgreSQL refused to terminate the test backend")

                    def backend_terminated() -> bool:
                        with psycopg.connect(ADMIN_DSN) as administrator:
                            return not administrator.execute(
                                "SELECT EXISTS (SELECT 1 FROM pg_stat_activity WHERE pid = %s)",
                                (backend_pid,),
                            ).fetchone()[0]

                    wait_until("terminated backend exit", backend_terminated, timeout=10)
                    try:
                        connection.execute("SELECT 1")
                    except psycopg.OperationalError:
                        reset_observed = True
            except psycopg.OperationalError:
                reset_observed = True
            if not reset_observed:
                raise AssertionError("terminated PostgreSQL backend did not reset its client")
            recovered_rows, recovered_total = timed_call(
                storage_latencies, reset_store.query, tenant_a, limit=10, offset=0
            )
            if recovered_total != 1 or recovered_rows[0]["eventId"] != event_a:
                raise AssertionError("storage pool did not recover after backend reset")
        finally:
            reset_store.close()
        report["cases"].append(
            {
                "case": "postgres_connection_termination_and_pool_recovery",
                "result": "passed",
                "terminated_backend": backend_pid,
                "pool_size": 1,
                "recovery_query": "passed",
            }
        )

        replication_started = time.monotonic()
        wait_for_replica()
        report["metrics"]["replication_catchup_seconds"].append(
            round(time.monotonic() - replication_started, 3)
        )
        report["cases"].append(
            {
                "case": "independent_storage_clients_and_tenant_isolation",
                "result": "passed",
                "acknowledged_events": 2,
            }
        )

        ambiguous_event = "event-" + uuid4().hex[:12]
        ack_proxy = DropCommitAckProxy("127.0.0.1", 55432)
        ack_proxy.start()
        proxy_dsn = make_conninfo(
            runtime_primary_dsn,
            host="127.0.0.1",
            port=ack_proxy.port,
            sslmode="disable",
        )
        proxy_store = PostgresEventStore(
            proxy_dsn, pool_size=1, pool_timeout=2, initialize_schema=False
        )
        ambiguous_error = None
        ambiguous_started = time.perf_counter()
        try:
            try:
                proxy_store.put(tenant_a, ambiguous_event, record)
            except RuntimeError as exc:
                ambiguous_error = type(exc).__name__
            else:
                raise AssertionError(
                    "commit acknowledgement proxy did not interrupt the client write"
                )
            report["metrics"]["fault_injection_latency_ms"].append(
                round((time.perf_counter() - ambiguous_started) * 1000, 3)
            )
            if not ack_proxy.wait_for_drop(timeout=5):
                raise AssertionError("proxy did not drop the post-commit ReadyForQuery")
        finally:
            proxy_store.close()
            ack_proxy.close()
        if not ack_proxy.dropped_commit_ack or ambiguous_error is None:
            raise AssertionError("ambiguous commit response loss was not observed")
        if first.put(tenant_a, ambiguous_event, record) is not False:
            raise AssertionError("retry after ambiguous commit was not idempotent")
        ambiguous_rows, ambiguous_total = timed_call(
            storage_latencies, first.query, tenant_a, limit=20, offset=0
        )
        if (
            ambiguous_total != 2
            or sum(row["eventId"] == ambiguous_event for row in ambiguous_rows) != 1
        ):
            raise AssertionError(
                "ambiguous commit retry did not preserve exactly one logical event"
            )
        report["cases"].append(
            {
                "case": "postgres_commit_ack_response_loss_and_idempotent_retry",
                "result": "passed",
                "proxy_dropped_post_commit_ready_for_query": True,
                "client_observed_error": ambiguous_error,
                "retry_created_duplicate": False,
                "logical_rows_for_event_id": 1,
            }
        )

        concurrent_event = "event-" + uuid4().hex[:12]
        concurrent_writers = (first, second, first, second)

        def concurrent_put(store: PostgresEventStore) -> bool:
            return timed_call(storage_latencies, store.put, tenant_a, concurrent_event, record)

        with ThreadPoolExecutor(max_workers=4) as executor:
            concurrent_results = list(executor.map(concurrent_put, concurrent_writers))
        concurrent_rows, concurrent_total = timed_call(
            storage_latencies, first.query, tenant_a, limit=20, offset=0
        )
        if (
            sum(result is True for result in concurrent_results) != 1
            or sum(result is False for result in concurrent_results) != 3
            or concurrent_total != 3
            or sum(row["eventId"] == concurrent_event for row in concurrent_rows) != 1
        ):
            raise AssertionError(
                "concurrent duplicate writes did not converge to one logical event"
            )
        report["cases"].append(
            {
                "case": "concurrent_duplicate_event_writes_exactly_once",
                "result": "passed",
                "concurrent_writers": len(concurrent_writers),
                "successful_inserts": sum(result is True for result in concurrent_results),
                "idempotent_duplicates": sum(result is False for result in concurrent_results),
                "logical_rows_for_event_id": 1,
            }
        )

        limited_pool = PostgresEventStore(
            runtime_primary_dsn,
            pool_size=1,
            pool_timeout=0.2,
            statement_timeout_ms=100,
            initialize_schema=False,
        )
        try:
            with limited_pool._pool.connection(timeout=1):
                pool_fault_started = time.perf_counter()
                try:
                    limited_pool.query(tenant_a, limit=1, offset=0)
                except RuntimeError as exc:
                    report["metrics"]["fault_injection_latency_ms"].append(
                        round((time.perf_counter() - pool_fault_started) * 1000, 3)
                    )
                    if "unavailable" not in str(exc):
                        raise
                else:
                    raise AssertionError("pool exhaustion did not fail within its configured bound")
            report["metrics"]["event_store_pool_samples"].append(
                {"phase": "bounded_pool_exhaustion", "stores": [limited_pool.pool_stats()]}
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
            runtime_primary_dsn,
            pool_size=1,
            pool_timeout=1,
            statement_timeout_ms=100,
            initialize_schema=False,
        )
        try:
            with psycopg.connect(ADMIN_DSN) as lock_connection:
                lock_connection.execute("LOCK TABLE events IN ACCESS EXCLUSIVE MODE")
                try:
                    lock_fault_started = time.perf_counter()
                    try:
                        locked_store.query(tenant_a, limit=1, offset=0)
                    except RuntimeError as exc:
                        report["metrics"]["fault_injection_latency_ms"].append(
                            round((time.perf_counter() - lock_fault_started) * 1000, 3)
                        )
                        if "unavailable" not in str(exc):
                            raise
                    else:
                        raise AssertionError("lock contention ignored statement timeout")
                finally:
                    lock_connection.rollback()
        finally:
            report["metrics"]["event_store_pool_samples"].append(
                {"phase": "slow_query_timeout", "stores": [locked_store.pool_stats()]}
            )
            locked_store.close()
        capture_database_snapshot(report, "after_pool_faults", ADMIN_DSN, stores)
        report["cases"].append(
            {
                "case": "slow_storage_lock_contention_statement_timeout",
                "result": "passed",
                "configured_statement_timeout_ms": 100,
            }
        )

        capture_database_snapshot(report, "before_standby_partition", ADMIN_DSN, stores)
        standby_id = compose("ps", "-q", "standby")
        inspect = json.loads(docker("inspect", standby_id))[0]
        network = next(iter(inspect["NetworkSettings"]["Networks"]))
        docker("network", "disconnect", network, standby_id)
        partition_event = "event-" + uuid4().hex[:12]
        try:
            if not timed_call(storage_latencies, first.put, tenant_a, partition_event, record):
                raise AssertionError("partition test event unexpectedly existed")
            report["cases"].append(
                {
                    "case": "standby_network_partition_while_primary_remains_writable",
                    "result": "passed",
                    "primary_acknowledged_event": partition_event,
                }
            )
            standby_recovery = docker(
                "exec",
                standby_id,
                "psql",
                "-U",
                "postgres",
                "-d",
                "prefetchguard_ha",
                "-Atc",
                "SELECT pg_is_in_recovery()",
            )
            stale_event_count = docker(
                "exec",
                standby_id,
                "psql",
                "-U",
                "postgres",
                "-d",
                "prefetchguard_ha",
                "-Atc",
                "SELECT COUNT(*) FROM events "
                f"WHERE tenant_id = '{tenant_a}' AND event_id = '{partition_event}'",
            )
            if standby_recovery != "t" or stale_event_count != "0":
                raise AssertionError(
                    "isolated standby unexpectedly left recovery mode or observed "
                    "a primary-only acknowledged write"
                )
            report["cases"].append(
                {
                    "case": "stale_standby_does_not_observe_unreplicated_write",
                    "result": "passed",
                    "standby_in_recovery": True,
                    "primary_acknowledged_event_visible_on_standby": False,
                    "consistency_boundary": "ASGI reads remain pinned to the primary",
                }
            )
        finally:
            docker("network", "connect", "--alias", "standby", network, standby_id)
        replication_started = time.monotonic()
        wait_for_replica()
        report["metrics"]["replication_catchup_seconds"].append(
            round(time.monotonic() - replication_started, 3)
        )
        if timed_call(storage_latencies, first.query, tenant_a, limit=20, offset=0)[1] != 4:
            raise AssertionError("primary did not retain all four tenant A events")
        with psycopg.connect(STANDBY_ADMIN_DSN) as standby:
            replayed = standby.execute(
                "SELECT COUNT(*) FROM events WHERE tenant_id = %s",
                (tenant_a,),
            ).fetchone()[0]
        if replayed != 4:
            raise AssertionError(
                "standby did not replay the committed tenant A event set after reconnect"
            )
        report["cases"].append(
            {
                "case": "standby_reconnect_and_wal_catchup",
                "result": "passed",
                "replayed_tenant_a_events": replayed,
            }
        )

        outage_event = "event-" + uuid4().hex[:12]
        outage_store = PostgresEventStore(
            runtime_primary_dsn, pool_size=1, pool_timeout=1, initialize_schema=False
        )
        capture_database_snapshot(
            report, "after_replica_catchup", ADMIN_DSN, [*stores, outage_store]
        )
        for store in stores:
            store.close()
        stores = []
        failover_started = time.monotonic()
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
        outage_error = None
        outage_started = time.perf_counter()
        try:
            outage_store.put(tenant_a, outage_event, record)
        except RuntimeError as exc:
            outage_error = type(exc).__name__
        else:
            raise AssertionError("write unexpectedly succeeded while the primary was stopped")
        finally:
            report["metrics"]["fault_injection_latency_ms"].append(
                round((time.perf_counter() - outage_started) * 1000, 3)
            )
            outage_store.close()
        if outage_error is None:
            raise AssertionError("primary outage did not return a bounded storage error")
        report["cases"].append(
            {
                "case": "primary_storage_outage_bounded_error",
                "result": "passed",
                "client_observed_error": outage_error,
                "retry_event_id": outage_event,
            }
        )
        report["cases"].append(
            {
                "case": "old_primary_fenced_before_standby_promotion",
                "result": "passed",
                "old_primary_running_at_promotion": False,
            }
        )
        compose("exec", "-T", "standby", "bash", "-ec", 'pg_ctl -D "$PGDATA" promote -w')

        def is_promoted() -> bool:
            with psycopg.connect(STANDBY_ADMIN_DSN) as connection:
                return connection.execute("SELECT NOT pg_is_in_recovery()").fetchone()[0]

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
        if timed_call(storage_latencies, recovered_a.query, tenant_a, limit=20, offset=0)[1] != 4:
            raise AssertionError("promoted standby lost a replay-confirmed tenant A event")
        if timed_call(storage_latencies, recovered_b.query, tenant_b, limit=20, offset=0)[1] != 1:
            raise AssertionError("promoted standby lost tenant B event")
        if timed_call(storage_latencies, recovered_a.put, tenant_a, event_a, record) is not False:
            raise AssertionError("duplicate event was not idempotent after promotion")
        conflicting = copy.deepcopy(record)
        conflicting["occurredAt"] = "2026-01-02T00:00:00Z"
        try:
            recovered_b.put(tenant_a, event_a, conflicting)
        except ValueError:
            pass
        else:
            raise AssertionError("conflicting retry under the same tenant/event ID was accepted")
        outage_retry = timed_call(
            storage_latencies, recovered_a.put, tenant_a, outage_event, record
        )
        if outage_retry is not True:
            raise AssertionError(
                "retry after primary outage did not commit on the promoted standby"
            )
        outage_rows, outage_total = timed_call(
            storage_latencies, recovered_a.query, tenant_a, limit=20, offset=0
        )
        if outage_total != 5 or sum(row["eventId"] == outage_event for row in outage_rows) != 1:
            raise AssertionError("post-promotion outage retry did not persist exactly once")
        report["metrics"]["failover_recovery_seconds"] = round(
            time.monotonic() - failover_started, 3
        )
        capture_database_snapshot(report, "after_promotion", STANDBY_ADMIN_DSN, stores)
        report["cases"].append(
            {
                "case": "post_promotion_recovery_idempotency_and_conflict_rejection",
                "result": "passed",
                "recovered_acknowledged_events": 4,
                "ambiguous_committed_events": 1,
                "post_promotion_outage_retry_events": 1,
            }
        )
        report["cases"].append(
            {
                "case": "primary_outage_retry_after_promotion",
                "result": "passed",
                "client_observed_error_before_promotion": outage_error,
                "retry_committed_after_promotion": True,
                "logical_rows_for_event_id": 1,
            }
        )

        multi_replica_event = "event-" + uuid4().hex[:12]
        replica_metrics = run_two_asgi_replicas(
            runtime_standby_dsn, multi_replica_event, record, report
        )
        report["metrics"].update(replica_metrics)
        report["cases"].append(
            {
                "case": "two_independent_asgi_replicas_share_promoted_storage",
                "result": "passed",
                "replicas": 2,
                "oidc_authentication": "passed",
                "shared_postgres_grant_registry": "passed",
                "cross_replica_write_read": "passed",
                "cross_replica_token_revocation": "passed",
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
                "The local TCP proxy drops the post-commit ReadyForQuery acknowledgement; "
                "it does not simulate a broader WAN or client-to-primary partition."
            ),
            (
                "The old primary is manually isolated and fenced; pg_rewind, old-primary "
                "rejoin, and an automated fencing controller are not qualified."
            ),
            (
                "The ASGI replicas use synthetic OIDC/JWKS credentials and the shared "
                "PostgreSQL grant/revocation registry; the local self-signed JWKS "
                "endpoint does not qualify an external identity provider or key rotation."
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
        report["metrics"]["storage_latency_summary_ms"] = latency_summary(
            report["metrics"]["storage_operation_latency_ms"]
        )
        report["metrics"]["fault_injection_latency_summary_ms"] = latency_summary(
            report["metrics"]["fault_injection_latency_ms"]
        )
        report["metrics"]["api_latency_summary_ms"] = latency_summary(
            report["metrics"]["api_request_latency_ms"]
        )
        usage = resource.getrusage(resource.RUSAGE_SELF)
        report["metrics"]["collector_process_usage"] = {
            "user_cpu_seconds": round(usage.ru_utime, 3),
            "system_cpu_seconds": round(usage.ru_stime, 3),
            "max_rss_kib": int(usage.ru_maxrss),
        }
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
