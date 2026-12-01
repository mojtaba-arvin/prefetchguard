"""PostgreSQL tenant-store conformance tests; skipped without an admin DSN."""

import copy
import json
import os
import secrets
import unittest
from pathlib import Path
from uuid import uuid4

from fastapi.testclient import TestClient
from prefetchguard_collector import PostgresEventStore, Principal, create_app

ROOT = Path(__file__).resolve().parents[3]
VALID_RECORD = json.loads(
    (ROOT / "schemas/decision/fixtures/valid/allow.json").read_text(encoding="utf-8")
)


class PostgresEventStoreTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        admin_dsn = os.environ.get("PREFETCHGUARD_TEST_POSTGRES_ADMIN_DSN")
        if not admin_dsn:
            raise unittest.SkipTest("PostgreSQL conformance DSN is not configured")
        try:
            from psycopg import connect, sql
            from psycopg.conninfo import make_conninfo
        except ImportError:
            raise unittest.SkipTest("PostgreSQL test extra is not installed")

        cls._sql = sql
        cls.admin_dsn = admin_dsn
        cls.migrator_role = "prefetchguard_migrator_" + uuid4().hex[:12]
        cls.app_role = "prefetchguard_app_" + uuid4().hex[:12]
        cls.migrator_password = secrets.token_urlsafe(24)
        cls.app_password = secrets.token_urlsafe(24)
        cls.admin_connection = connect(admin_dsn, autocommit=True)
        database_name = cls.admin_connection.execute(
            "SELECT current_database()"
        ).fetchone()[0]
        try:
            cls.admin_connection.execute(
                cls._sql.SQL("CREATE ROLE {} LOGIN PASSWORD {}").format(
                    cls._sql.Identifier(cls.migrator_role),
                    cls._sql.Literal(cls.migrator_password),
                )
            )
            cls.admin_connection.execute(
                cls._sql.SQL("CREATE ROLE {} LOGIN PASSWORD {}").format(
                    cls._sql.Identifier(cls.app_role),
                    cls._sql.Literal(cls.app_password),
                )
            )
            for role in (cls.migrator_role, cls.app_role):
                cls.admin_connection.execute(
                    cls._sql.SQL("GRANT CONNECT ON DATABASE {} TO {}").format(
                        cls._sql.Identifier(database_name), cls._sql.Identifier(role)
                    )
                )
            cls.admin_connection.execute(
                cls._sql.SQL("GRANT USAGE, CREATE ON SCHEMA public TO {}").format(
                    cls._sql.Identifier(cls.migrator_role)
                )
            )
            cls.admin_connection.execute(
                cls._sql.SQL("GRANT USAGE ON SCHEMA public TO {}").format(
                    cls._sql.Identifier(cls.app_role)
                )
            )
            cls.admin_connection.execute(
                cls._sql.SQL(
                    "ALTER DEFAULT PRIVILEGES FOR ROLE {} IN SCHEMA public "
                    "GRANT SELECT, INSERT, UPDATE, DELETE ON TABLES TO {}"
                ).format(
                    cls._sql.Identifier(cls.migrator_role),
                    cls._sql.Identifier(cls.app_role),
                )
            )
            migrator_dsn = make_conninfo(
                admin_dsn,
                user=cls.migrator_role,
                password=cls.migrator_password,
            )
            app_dsn = make_conninfo(
                admin_dsn,
                user=cls.app_role,
                password=cls.app_password,
            )
            cls.migrator = PostgresEventStore(
                migrator_dsn, pool_size=1, initialize_schema=True
            )
            cls.migrator.close()
            cls.store = PostgresEventStore(
                app_dsn,
                pool_size=1,
                pool_timeout=0.5,
                statement_timeout_ms=3000,
                initialize_schema=False,
            )
        except Exception:
            cls._cleanup_roles()
            cls.admin_connection.close()
            raise

    @classmethod
    def _cleanup_roles(cls):
        if not hasattr(cls, "admin_connection"):
            return
        for role in (
            getattr(cls, "app_role", None),
            getattr(cls, "migrator_role", None),
        ):
            if role and cls.admin_connection.execute(
                "SELECT 1 FROM pg_roles WHERE rolname = %s", (role,)
            ).fetchone():
                cls.admin_connection.execute(
                    cls._sql.SQL("DROP OWNED BY {}").format(cls._sql.Identifier(role))
                )
                cls.admin_connection.execute(
                    cls._sql.SQL("DROP ROLE IF EXISTS {}").format(
                        cls._sql.Identifier(role)
                    )
                )

    @classmethod
    def tearDownClass(cls):
        if hasattr(cls, "store"):
            cls.store.close()
        if hasattr(cls, "admin_connection"):
            cls._cleanup_roles()
            cls.admin_connection.close()

    def setUp(self):
        self.tenant_a = "tenant-" + uuid4().hex[:12]
        self.tenant_b = "tenant-" + uuid4().hex[:12]
        self.event_id = "event-" + uuid4().hex[:12]
        self.record = copy.deepcopy(VALID_RECORD)

    def test_rls_isolation_survives_single_connection_pool_reuse(self):
        self.assertTrue(self.store.put(self.tenant_a, self.event_id, self.record))
        self.assertEqual(
            self.store.query(self.tenant_b, limit=10, offset=0)[1], 0
        )
        self.assertTrue(self.store.put(self.tenant_b, self.event_id, self.record))
        self.assertEqual(
            self.store.query(self.tenant_a, limit=10, offset=0)[1], 1
        )
        with self.store._pool.connection(timeout=1) as connection:
            with connection.transaction():
                visible_without_tenant = connection.execute(
                    "SELECT COUNT(*) FROM events"
                ).fetchone()[0]
        self.assertEqual(visible_without_tenant, 0)

    def test_idempotency_and_conflicting_event_reuse(self):
        self.assertTrue(self.store.put(self.tenant_a, self.event_id, self.record))
        self.assertFalse(self.store.put(self.tenant_a, self.event_id, self.record))
        conflicting = {
            **self.record,
            "policyContext": {"policyId": "different-policy"},
        }
        with self.assertRaisesRegex(ValueError, "different decision content"):
            self.store.put(self.tenant_a, self.event_id, conflicting)

    def test_pool_is_explicitly_bounded(self):
        stats = self.store.pool_stats()
        self.assertLessEqual(stats["pool_size"], 1)
        self.assertLessEqual(stats["requests_waiting"], 1)

    def test_collector_api_uses_tenant_scoped_postgres_store(self):
        principal_a = Principal(
            principal_id="test-principal-a",
            tenant_id=self.tenant_a,
            permissions=frozenset({"events:ingest", "events:read"}),
        )
        principal_b = Principal(
            principal_id="test-principal-b",
            tenant_id=self.tenant_b,
            permissions=frozenset({"events:ingest", "events:read"}),
        )
        app_a = create_app(self.store, auth_hook=lambda _request: principal_a)
        app_b = create_app(self.store, auth_hook=lambda _request: principal_b)
        envelope = {
            "schemaVersion": "1.0.0",
            "events": [
                {"eventId": self.event_id, "decisionRecord": self.record}
            ],
        }
        with TestClient(app_a) as client_a, TestClient(app_b) as client_b:
            written = client_a.post("/v1/events:batch", json=envelope)
            self.assertEqual(written.status_code, 200)
            self.assertEqual(written.json()["accepted"], [self.event_id])
            visible_to_a = client_a.get("/v1/events")
            hidden_from_b = client_b.get("/v1/events")
        self.assertEqual(visible_to_a.status_code, 200)
        self.assertEqual(visible_to_a.json()["total"], 1)
        self.assertEqual(hidden_from_b.status_code, 200)
        self.assertEqual(hidden_from_b.json()["total"], 0)

    def test_runtime_role_cannot_run_schema_migrations(self):
        with self.assertRaises(RuntimeError):
            PostgresEventStore(
                make_conninfo(
                    self.admin_dsn,
                    user=self.app_role,
                    password=self.app_password,
                ),
                pool_size=1,
                initialize_schema=True,
            )


if __name__ == "__main__":
    unittest.main()
