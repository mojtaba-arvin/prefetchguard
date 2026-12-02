"""Deployment configuration tests for the ASGI collector entrypoint."""

import json
import os
import tempfile
import unittest
from unittest.mock import patch
from pathlib import Path

from fastapi.testclient import TestClient

from prefetchguard_collector import SQLiteGrantRegistry
from prefetchguard_collector.storage import SQLiteEventStore
from prefetchguard_collector.asgi import build_app


class AsgiDeploymentTests(unittest.TestCase):
    def _admission_limit(self, app) -> int:
        middleware = next(
            item
            for item in app.user_middleware
            if item.cls.__name__ == "_RequestAdmissionMiddleware"
        )
        return middleware.kwargs["max_concurrent_requests"]

    def _settings(self, directory: str) -> dict[str, str]:
        root = Path(directory)
        return {
            "PREFETCHGUARD_DB": str(root / "events.sqlite3"),
            "PREFETCHGUARD_GRANTS_DB": str(root / "grants.sqlite3"),
            "PREFETCHGUARD_OIDC_ISSUER": "https://identity.example.test/",
            "PREFETCHGUARD_OIDC_AUDIENCE": "prefetchguard-collector",
            "PREFETCHGUARD_OIDC_JWKS_URL": "https://identity.example.test/.well-known/jwks.json",
            "PREFETCHGUARD_OIDC_ROLE_PERMISSIONS": (
                '{"collector-reader":["events:read"],'
                '"collector-writer":["events:read","events:ingest"],'
                '"collector-admin":["identity:admin"]}'
            ),
        }

    def test_default_profile_keeps_admin_routes_disabled(self):
        with tempfile.TemporaryDirectory() as directory:
            settings = {"PREFETCHGUARD_DB": str(Path(directory) / "events.sqlite3")}
            app = build_app(settings)
            client = TestClient(app)
            try:
                response = client.get("/v1/admin/audit")
                self.assertEqual(response.status_code, 404)
                self.assertEqual(response.json()["detail"]["code"], "admin_not_enabled")
                self.assertFalse(app.state.admin_enabled)
                self.assertIsInstance(app.state.storage, SQLiteEventStore)
                self.assertEqual(self._admission_limit(app), 16)
            finally:
                client.close()
                for handler in app.router.on_shutdown:
                    handler()

    def test_configured_admission_limit_is_applied_to_local_profile(self):
        with tempfile.TemporaryDirectory() as directory:
            settings = {
                "PREFETCHGUARD_DB": str(Path(directory) / "events.sqlite3"),
                "PREFETCHGUARD_MAX_CONCURRENT_REQUESTS": "32",
            }
            app = build_app(settings)
            try:
                self.assertEqual(self._admission_limit(app), 32)
            finally:
                for handler in app.router.on_shutdown:
                    handler()

    def test_configured_admission_limit_is_applied_to_oidc_profile(self):
        with tempfile.TemporaryDirectory() as directory:
            settings = self._settings(directory)
            settings["PREFETCHGUARD_MAX_CONCURRENT_REQUESTS"] = "64"
            app = build_app(settings)
            try:
                self.assertEqual(self._admission_limit(app), 64)
            finally:
                for handler in app.router.on_shutdown:
                    handler()

    def test_admission_limit_rejects_invalid_values_before_opening_storage(self):
        for value in ("invalid", "1.5", "0", "-1", "257"):
            with self.subTest(value=value):
                with self.assertRaisesRegex(
                    RuntimeError, "PREFETCHGUARD_MAX_CONCURRENT_REQUESTS"
                ):
                    build_app({"PREFETCHGUARD_MAX_CONCURRENT_REQUESTS": value})

    def test_admin_requires_complete_oidc_configuration(self):
        with self.assertRaisesRegex(RuntimeError, "complete OIDC"):
            build_app({"PREFETCHGUARD_ADMIN_ENABLED": "true"})

    def test_partial_oidc_configuration_fails_closed(self):
        with self.assertRaisesRegex(RuntimeError, "incomplete OIDC"):
            build_app({
                "PREFETCHGUARD_OIDC_ISSUER": "https://identity.example.test/"
            })

    def test_admin_requires_explicit_admin_role_mapping(self):
        with tempfile.TemporaryDirectory() as directory:
            settings = self._settings(directory)
            settings["PREFETCHGUARD_ADMIN_ENABLED"] = "true"
            settings["PREFETCHGUARD_OIDC_ROLE_PERMISSIONS"] = (
                '{"collector-reader":["events:read"]}'
            )
            with self.assertRaisesRegex(RuntimeError, "identity:admin"):
                build_app(settings)

    def test_admin_flag_rejects_ambiguous_values(self):
        with self.assertRaisesRegex(RuntimeError, "true or false"):
            build_app({"PREFETCHGUARD_ADMIN_ENABLED": "yes"})

    def test_explicit_oidc_admin_profile_registers_routes_and_registry(self):
        with tempfile.TemporaryDirectory() as directory:
            settings = self._settings(directory)
            settings["PREFETCHGUARD_ADMIN_ENABLED"] = "true"
            app = build_app(settings)
            client = TestClient(app)
            try:
                self.assertTrue(app.state.admin_enabled)
                self.assertIsInstance(app.state.grant_registry, SQLiteGrantRegistry)
                response = client.get("/v1/admin/audit")
                self.assertEqual(response.status_code, 401)
                self.assertEqual(response.json()["detail"]["code"], "unauthorized")
            finally:
                client.close()
                for handler in app.router.on_shutdown:
                    handler()

    def test_asgi_shutdown_and_restart_preserve_acknowledged_events(self):
        with tempfile.TemporaryDirectory() as directory:
            settings = {
                "PREFETCHGUARD_DB": str(Path(directory) / "events.sqlite3")
            }
            fixture_path = (
                Path(__file__).resolve().parents[3]
                / "schemas/decision/fixtures/valid/allow.json"
            )
            record = json.loads(fixture_path.read_text(encoding="utf-8"))
            payload = {
                "schemaVersion": "1.0.0",
                "events": [
                    {
                        "eventId": "shutdown-durability-event",
                        "decisionRecord": record,
                    }
                ],
            }
            token = "shutdown-durability-test-token"
            headers = {"Authorization": f"Bearer {token}"}
            with patch.dict(os.environ, {"PREFETCHGUARD_API_TOKEN": token}):
                first_app = build_app(settings)
                with TestClient(first_app) as client:
                    ingested = client.post(
                        "/v1/events:batch", headers=headers, json=payload
                    )
                    self.assertIn(ingested.status_code, (200, 207))
                    self.assertEqual(
                        ingested.json()["accepted"],
                        ["shutdown-durability-event"],
                    )

                # Exiting TestClient runs the ASGI shutdown handlers and closes
                # the store. A fresh app instance models a clean restart.
                restarted_app = build_app(settings)
                with TestClient(restarted_app) as restarted_client:
                    queried = restarted_client.get(
                        "/v1/events?limit=10&offset=0", headers=headers
                    )
                    self.assertEqual(queried.status_code, 200)
                    self.assertEqual(queried.json()["total"], 1)
                    self.assertEqual(
                        queried.json()["items"][0]["eventId"],
                        "shutdown-durability-event",
                    )

    def test_postgres_backend_is_explicit_and_uses_runtime_role(self):
        class FakePostgresRegistry:
            def __init__(self, conninfo, **kwargs):
                self.conninfo = conninfo
                self.kwargs = kwargs
                self.closed = False

            def resolve_grants(self, issuer, subject, token_id):
                return []

            def close(self):
                self.closed = True

        with tempfile.TemporaryDirectory() as directory:
            settings = self._settings(directory)
            settings["PREFETCHGUARD_GRANTS_BACKEND"] = "postgres"
            settings["PREFETCHGUARD_GRANTS_POSTGRES_DSN"] = (
                "postgresql://runtime-role@db.example.test/prefetchguard"
            )
            settings["PREFETCHGUARD_GRANTS_POSTGRES_POOL_SIZE"] = "3"
            with patch(
                "prefetchguard_collector.asgi.PostgresGrantRegistry",
                FakePostgresRegistry,
            ):
                app = build_app(settings)
            registry = app.state.grant_registry
            self.assertIsInstance(registry, FakePostgresRegistry)
            self.assertEqual(registry.kwargs["pool_size"], 3)
            self.assertFalse(registry.kwargs["initialize_schema"])
            self.assertEqual(
                registry.conninfo, settings["PREFETCHGUARD_GRANTS_POSTGRES_DSN"]
            )
            for handler in app.router.on_shutdown:
                handler()
            self.assertTrue(registry.closed)

    def test_postgres_grant_backend_requires_a_runtime_dsn(self):
        with tempfile.TemporaryDirectory() as directory:
            settings = self._settings(directory)
            settings["PREFETCHGUARD_GRANTS_BACKEND"] = "postgres"
            with self.assertRaisesRegex(
                RuntimeError, "requires PREFETCHGUARD_GRANTS_POSTGRES_DSN"
            ):
                build_app(settings)

    def test_unknown_grant_backend_fails_closed(self):
        with tempfile.TemporaryDirectory() as directory:
            settings = self._settings(directory)
            settings["PREFETCHGUARD_GRANTS_BACKEND"] = "remote"
            with self.assertRaisesRegex(RuntimeError, "must be sqlite or postgres"):
                build_app(settings)


    def test_postgres_event_storage_is_explicit_and_uses_runtime_role(self):
        class FakePostgresStore:
            tenant_scoped = True

            def __init__(self, conninfo, **kwargs):
                self.conninfo = conninfo
                self.kwargs = kwargs
                self.closed = False

            def health(self):
                return True

            def close(self):
                self.closed = True

            def put(self, tenant_id, event_id, record):
                return True

            def query(self, tenant_id, *, limit, offset, policy_id=None, decision_result=None):
                return [], 0

        with tempfile.TemporaryDirectory() as directory:
            settings = {
                "PREFETCHGUARD_STORAGE_BACKEND": "postgres",
                "PREFETCHGUARD_POSTGRES_DSN": (
                    "postgresql://runtime-role@db.example.test/prefetchguard"
                ),
                "PREFETCHGUARD_POSTGRES_POOL_SIZE": "2",
            }
            with patch(
                "prefetchguard_collector.asgi.PostgresEventStore",
                FakePostgresStore,
            ):
                app = build_app(settings)
            storage = app.state.storage
            self.assertIsInstance(storage, FakePostgresStore)
            self.assertEqual(storage.kwargs["pool_size"], 2)
            self.assertFalse(storage.kwargs["initialize_schema"])
            self.assertEqual(storage.conninfo, settings["PREFETCHGUARD_POSTGRES_DSN"])
            for handler in app.router.on_shutdown:
                handler()
            self.assertTrue(storage.closed)

    def test_postgres_event_storage_requires_a_runtime_dsn(self):
        with self.assertRaisesRegex(
            RuntimeError, "requires PREFETCHGUARD_POSTGRES_DSN"
        ):
            build_app({"PREFETCHGUARD_STORAGE_BACKEND": "postgres"})

    def test_sqlite_event_storage_rejects_an_unused_postgres_dsn(self):
        with self.assertRaisesRegex(
            RuntimeError, "requires PREFETCHGUARD_STORAGE_BACKEND=postgres"
        ):
            build_app(
                {
                    "PREFETCHGUARD_STORAGE_BACKEND": "sqlite",
                    "PREFETCHGUARD_POSTGRES_DSN": (
                        "postgresql://runtime-role@db.example.test/prefetchguard"
                    ),
                }
            )

    def test_unknown_event_storage_backend_fails_closed(self):
        with self.assertRaisesRegex(
            RuntimeError, "must be sqlite or postgres"
        ):
            build_app({"PREFETCHGUARD_STORAGE_BACKEND": "remote"})



if __name__ == "__main__":
    unittest.main()
