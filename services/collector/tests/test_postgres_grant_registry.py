"""PostgreSQL grant-registry conformance tests; skipped without an admin DSN."""

import hashlib
import multiprocessing
import os
import secrets
import unittest
from concurrent.futures import ThreadPoolExecutor
from uuid import uuid4

from prefetchguard_collector import PostgresGrantRegistry, Principal, TenantGrant

ISSUER = "https://issuer.example.test"
SUBJECT = "private-operator-subject"
TOKEN_ID = "private-token-id"



def _resolve_grants_in_child_process(conninfo, issuer, subject, token_id, output):
    registry = PostgresGrantRegistry(
        conninfo, pool_size=1, initialize_schema=False
    )
    try:
        grants = registry.resolve_grants(issuer, subject, token_id)
        output.put(
            [(grant.tenant_id, sorted(grant.roles)) for grant in grants]
        )
    finally:
        registry.close()


class PostgresGrantRegistryTests(unittest.TestCase):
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
        cls.migrator_role = "prefetchguard_grant_migrator_" + uuid4().hex[:12]
        cls.app_role = "prefetchguard_grant_app_" + uuid4().hex[:12]
        cls.migrator_password = secrets.token_urlsafe(24)
        cls.app_password = secrets.token_urlsafe(24)
        cls.admin_connection = connect(admin_dsn, autocommit=True)
        database_name = cls.admin_connection.execute(
            "SELECT current_database()"
        ).fetchone()[0]
        try:
            for role, password in (
                (cls.migrator_role, cls.migrator_password),
                (cls.app_role, cls.app_password),
            ):
                cls.admin_connection.execute(
                    cls._sql.SQL("CREATE ROLE {} LOGIN PASSWORD {}").format(
                        cls._sql.Identifier(role), cls._sql.Literal(password)
                    )
                )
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
            cls.admin_connection.execute(
                cls._sql.SQL(
                    "ALTER DEFAULT PRIVILEGES FOR ROLE {} IN SCHEMA public "
                    "GRANT USAGE, SELECT ON SEQUENCES TO {}"
                ).format(
                    cls._sql.Identifier(cls.migrator_role),
                    cls._sql.Identifier(cls.app_role),
                )
            )
            cls.migrator_dsn = make_conninfo(
                admin_dsn, user=cls.migrator_role, password=cls.migrator_password
            )
            cls.app_dsn = make_conninfo(
                admin_dsn, user=cls.app_role, password=cls.app_password
            )
            migrator = PostgresGrantRegistry(
                cls.migrator_dsn, pool_size=1, initialize_schema=True
            )
            migrator.close()
            cls.registry = PostgresGrantRegistry(
                cls.app_dsn,
                pool_size=4,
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
        if hasattr(cls, "registry"):
            cls.registry.close()
        if hasattr(cls, "admin_connection"):
            cls._cleanup_roles()
            cls.admin_connection.close()

    def setUp(self):
        self.admin = Principal(
            principal_id="control-plane-admin",
            tenant_id="control-plane",
            permissions=frozenset({"identity:admin"}),
        )
        self.subject = "operator-" + uuid4().hex
        self.token_id = "token-" + uuid4().hex

    def test_grants_revocation_and_principal_status_are_shared(self):
        self.assertTrue(
            self.registry.grant_role(
                self.admin, ISSUER, self.subject, "tenant-a", "collector-reader"
            )
        )
        self.assertTrue(
            self.registry.grant_role(
                self.admin, ISSUER, self.subject, "tenant-b", "collector-writer"
            )
        )
        self.assertEqual(
            self.registry.resolve_grants(ISSUER, self.subject, self.token_id),
            [
                TenantGrant("tenant-a", frozenset({"collector-reader"})),
                TenantGrant("tenant-b", frozenset({"collector-writer"})),
            ],
        )
        self.assertTrue(
            self.registry.revoke_role(
                self.admin, ISSUER, self.subject, "tenant-b", "collector-writer"
            )
        )
        self.assertTrue(self.registry.disable_principal(self.admin, ISSUER, self.subject))
        self.assertEqual(self.registry.resolve_grants(ISSUER, self.subject, self.token_id), [])
        self.assertTrue(self.registry.enable_principal(self.admin, ISSUER, self.subject))
        self.assertEqual(
            self.registry.resolve_grants(ISSUER, self.subject, self.token_id),
            [TenantGrant("tenant-a", frozenset({"collector-reader"}))],
        )

    def test_token_revocation_takes_effect_on_next_resolution(self):
        self.registry.grant_role(
            self.admin, ISSUER, self.subject, "tenant-a", "collector-reader"
        )
        self.assertEqual(
            len(self.registry.resolve_grants(ISSUER, self.subject, self.token_id)), 1
        )
        self.assertTrue(self.registry.revoke_token(self.admin, ISSUER, self.token_id))
        self.assertEqual(self.registry.resolve_grants(ISSUER, self.subject, self.token_id), [])
        self.assertFalse(self.registry.revoke_token(self.admin, ISSUER, self.token_id))

    def test_concurrent_duplicate_grants_are_idempotent_and_audited_once(self):
        def grant():
            return self.registry.grant_role(
                self.admin, ISSUER, self.subject, "tenant-race", "collector-reader"
            )

        with ThreadPoolExecutor(max_workers=4) as executor:
            outcomes = list(executor.map(lambda _item: grant(), range(8)))
        self.assertEqual(outcomes.count(True), 1)
        self.assertEqual(outcomes.count(False), 7)
        entries = self.registry.audit_entries(limit=1001)
        matching = [
            entry for entry in entries
            if entry["action"] == "grant_role"
            and entry["tenant_id"] == "tenant-race"
        ]
        self.assertEqual(len(matching), 1)

    def test_rls_context_does_not_leak_between_pooled_transactions(self):
        self.registry.grant_role(
            self.admin, ISSUER, self.subject, "tenant-a", "collector-reader"
        )
        single_connection = PostgresGrantRegistry(
            self.app_dsn, pool_size=1, initialize_schema=False
        )
        try:
            self.assertEqual(
                len(single_connection.resolve_grants(ISSUER, self.subject, self.token_id)), 1
            )
            with single_connection._pool.connection(timeout=1) as connection:
                with connection.transaction():
                    visible_without_context = connection.execute(
                        "SELECT COUNT(*) FROM grant_tenant_role_grants"
                    ).fetchone()[0]
            self.assertEqual(visible_without_context, 0)
        finally:
            single_connection.close()

    def test_bootstrap_is_one_time_and_audit_redacts_subject_and_token(self):
        token = self.registry.issue_bootstrap_token()
        self.assertTrue(
            self.registry.bootstrap_admin(
                token, ISSUER, "bootstrap-admin", "control-plane", "collector-admin"
            )
        )
        with self.assertRaises(PermissionError):
            self.registry.bootstrap_admin(
                token, ISSUER, "second-admin", "control-plane", "collector-admin"
            )
        self.registry.grant_role(
            self.admin, ISSUER, self.subject, "tenant-a", "collector-reader"
        )
        self.registry.revoke_token(self.admin, ISSUER, self.token_id)
        serialized = repr(self.registry.audit_entries(limit=1001))
        self.assertNotIn(self.subject, serialized)
        self.assertNotIn(self.token_id, serialized)

    def test_self_grant_and_non_admin_mutation_are_rejected(self):
        subject = "self-admin"
        principal_id = "oidc-" + hashlib.sha256(
            f"{ISSUER}\0{subject}".encode("utf-8")
        ).hexdigest()
        self_admin = Principal(
            principal_id=principal_id,
            tenant_id="tenant-a",
            permissions=frozenset({"identity:admin"}),
        )
        with self.assertRaisesRegex(PermissionError, "self-grant"):
            self.registry.grant_role(
                self_admin, ISSUER, subject, "tenant-a", "collector-admin"
            )
        reader = Principal(
            principal_id="event-reader",
            tenant_id="tenant-a",
            permissions=frozenset({"events:read"}),
        )
        with self.assertRaises(PermissionError):
            self.registry.revoke_token(reader, ISSUER, self.token_id)

    def test_runtime_role_cannot_initialize_or_own_schema(self):
        with self.assertRaises(RuntimeError):
            PostgresGrantRegistry(
                self.app_dsn, pool_size=1, initialize_schema=True
            )

    def test_pool_configuration_is_bounded(self):
        stats = self.registry.pool_stats()
        self.assertLessEqual(stats["pool_size"], 4)
        self.assertLessEqual(stats["requests_waiting"], 4)
        self.assertTrue(self.registry.health())


    def test_independent_process_observes_grants_and_revocation(self):
        self.registry.grant_role(
            self.admin, ISSUER, self.subject, "tenant-process", "collector-reader"
        )
        context = multiprocessing.get_context("spawn")

        def read_in_child():
            output = context.Queue()
            process = context.Process(
                target=_resolve_grants_in_child_process,
                args=(self.app_dsn, ISSUER, self.subject, self.token_id, output),
            )
            process.start()
            process.join(timeout=10)
            if process.is_alive():
                process.terminate()
                process.join(timeout=5)
                self.fail("grant-registry child process did not finish")
            self.assertEqual(process.exitcode, 0)
            return output.get(timeout=2)

        self.assertEqual(
            read_in_child(), [("tenant-process", ["collector-reader"])]
        )
        self.assertTrue(
            self.registry.revoke_token(self.admin, ISSUER, self.token_id)
        )
        self.assertEqual(read_in_child(), [])

    def test_registry_privilege_outage_fails_closed(self):
        self.admin_connection.execute(
            self._sql.SQL(
                "REVOKE SELECT ON TABLE grant_principal_status, "
                "grant_tenant_role_grants, grant_revoked_tokens FROM {}"
            ).format(self._sql.Identifier(self.app_role))
        )
        try:
            with self.assertRaisesRegex(
                RuntimeError, "PostgreSQL grant registry unavailable"
            ):
                self.registry.resolve_grants(ISSUER, self.subject, self.token_id)
            self.assertFalse(self.registry.health())
        finally:
            self.admin_connection.execute(
                self._sql.SQL(
                    "GRANT SELECT ON TABLE grant_principal_status, "
                    "grant_tenant_role_grants, grant_revoked_tokens TO {}"
                ).format(self._sql.Identifier(self.app_role))
            )

    def test_schema_migration_is_idempotent_and_rejects_unknown_version(self):
        migrator = PostgresGrantRegistry(
            self.migrator_dsn, pool_size=1, initialize_schema=True
        )
        migrator.close()
        self.admin_connection.execute(
            "UPDATE grant_registry_schema_version SET version = 99 "
            "WHERE component = 'grants'"
        )
        try:
            with self.assertRaisesRegex(
                RuntimeError, "unsupported PostgreSQL grant schema version: 99"
            ):
                PostgresGrantRegistry(
                    self.migrator_dsn, pool_size=1, initialize_schema=True
                )
        finally:
            self.admin_connection.execute(
                "UPDATE grant_registry_schema_version SET version = 1 "
                "WHERE component = 'grants'"
            )
        self.assertTrue(self.registry.health())



if __name__ == "__main__":
    unittest.main()
