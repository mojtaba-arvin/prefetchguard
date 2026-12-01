"""Security tests for the opt-in collector administration API."""

import hashlib
import threading
import time
import unittest

from fastapi.testclient import TestClient

from prefetchguard_collector import (
    Principal,
    SQLiteEventStore,
    SQLiteGrantRegistry,
    create_app,
)

ISSUER = "https://identity.example.test"
SUBJECT = "user-123"
TOKEN_ID = "token-456"


class SlowAdminRegistry:
    def __init__(self):
        self.started = threading.Event()
        self.release = threading.Event()

    def grant_role(self, *_args):
        self.started.set()
        self.release.wait(timeout=3)
        return True

    def audit_entries(self, **_kwargs):
        return []


class AdminApiTests(unittest.TestCase):
    def setUp(self):
        self.registry = SQLiteGrantRegistry(":memory:")
        self.storage = SQLiteEventStore(":memory:")
        self.admin = Principal(
            principal_id="control-plane-admin",
            tenant_id="control-plane",
            permissions=frozenset({"identity:admin"}),
        )
        self.app = create_app(
            self.storage,
            auth_hook=lambda _request: self.admin,
            grant_registry=self.registry,
            admin_enabled=True,
        )
        self.client = TestClient(self.app)

    def tearDown(self):
        self.storage.close()
        self.registry.close()

    def test_grant_revoke_are_idempotent_and_audit_cursor_is_bounded(self):
        payload = {
            "issuer": ISSUER,
            "subject": SUBJECT,
            "tenantId": "tenant-a",
            "role": "collector-reader",
        }
        created = self.client.post("/v1/admin/grants", json=payload)
        self.assertEqual(created.status_code, 200)
        self.assertEqual(created.json(), {"changed": True})
        duplicate = self.client.post("/v1/admin/grants", json=payload)
        self.assertEqual(duplicate.status_code, 200)
        self.assertEqual(duplicate.json(), {"changed": False})

        revoked = self.client.request("DELETE", "/v1/admin/grants", json=payload)
        self.assertEqual(revoked.status_code, 200)
        self.assertEqual(revoked.json(), {"changed": True})

        with self.assertLogs(
            "prefetchguard_collector.app", level="INFO"
        ) as audit_logs:
            first_page = self.client.get("/v1/admin/audit", params={"limit": 1})
        self.assertTrue(
            any("collector_admin_audit_read" in entry for entry in audit_logs.output)
        )
        self.assertNotIn(SUBJECT, repr(audit_logs.output))
        self.assertNotIn(TOKEN_ID, repr(audit_logs.output))
        self.assertEqual(first_page.status_code, 200)
        self.assertEqual(len(first_page.json()["items"]), 1)
        self.assertIsNotNone(first_page.json()["nextCursor"])
        self.assertNotIn(SUBJECT, repr(first_page.json()))
        self.assertNotIn(TOKEN_ID, repr(first_page.json()))

        second_page = self.client.get(
            "/v1/admin/audit",
            params={"limit": 1, "cursor": first_page.json()["nextCursor"]},
        )
        self.assertEqual(second_page.status_code, 200)
        self.assertEqual(len(second_page.json()["items"]), 1)
        self.assertIsNone(second_page.json()["nextCursor"])
        self.assertEqual(
            [entry["action"] for entry in self.registry.audit_entries()],
            ["grant_role", "revoke_role"],
        )

    def test_self_grant_is_denied_without_mutation(self):
        subject = "admin-subject"
        principal_id = "oidc-" + hashlib.sha256(
            f"{ISSUER}\0{subject}".encode("utf-8")
        ).hexdigest()
        self.admin = Principal(
            principal_id=principal_id,
            tenant_id="control-plane",
            permissions=frozenset({"identity:admin"}),
        )
        response = self.client.post(
            "/v1/admin/grants",
            json={
                "issuer": ISSUER,
                "subject": subject,
                "tenantId": "tenant-a",
                "role": "collector-admin",
            },
        )
        self.assertEqual(response.status_code, 403)
        self.assertEqual(response.json()["detail"]["code"], "self_grant_prohibited")
        self.assertEqual(self.registry.audit_entries(), [])

    def test_non_admin_is_rejected_before_registry_mutation(self):
        self.admin = Principal(
            principal_id="tenant-reader",
            tenant_id="tenant-a",
            permissions=frozenset({"events:read", "events:ingest"}),
        )
        response = self.client.post(
            "/v1/admin/grants",
            json={
                "issuer": ISSUER,
                "subject": SUBJECT,
                "tenantId": "tenant-a",
                "role": "collector-reader",
            },
        )
        self.assertEqual(response.status_code, 403)
        self.assertEqual(response.json()["detail"]["code"], "forbidden")
        self.assertEqual(self.registry.audit_entries(), [])

    def test_admin_routes_are_disabled_by_default(self):
        app = create_app(
            self.storage,
            auth_hook=lambda _request: self.admin,
            grant_registry=self.registry,
        )
        response = TestClient(app).post(
            "/v1/admin/grants",
            json={
                "issuer": ISSUER,
                "subject": SUBJECT,
                "tenantId": "tenant-a",
                "role": "collector-reader",
            },
        )
        self.assertEqual(response.status_code, 404)
        self.assertEqual(response.json()["detail"]["code"], "admin_not_enabled")
        self.assertEqual(self.registry.audit_entries(), [])

    def test_enabled_admin_without_registry_fails_closed(self):
        app = create_app(
            self.storage,
            auth_hook=lambda _request: self.admin,
            admin_enabled=True,
        )
        response = TestClient(app).post(
            "/v1/admin/grants",
            json={
                "issuer": ISSUER,
                "subject": SUBJECT,
                "tenantId": "tenant-a",
                "role": "collector-reader",
            },
        )
        self.assertEqual(response.status_code, 503)
        self.assertEqual(
            response.json()["detail"]["code"], "admin_registry_not_configured"
        )

    def test_principal_and_token_lifecycle_routes(self):
        disabled = self.client.post(
            "/v1/admin/principals:disable",
            json={"issuer": ISSUER, "subject": SUBJECT},
        )
        self.assertEqual(disabled.status_code, 200)
        self.assertTrue(disabled.json()["changed"])
        enabled = self.client.post(
            "/v1/admin/principals:enable",
            json={"issuer": ISSUER, "subject": SUBJECT},
        )
        self.assertEqual(enabled.status_code, 200)
        self.assertTrue(enabled.json()["changed"])
        revoked = self.client.post(
            "/v1/admin/tokens:revoke",
            json={"issuer": ISSUER, "tokenId": TOKEN_ID},
        )
        self.assertEqual(revoked.status_code, 200)
        self.assertTrue(revoked.json()["changed"])
        audit = self.registry.audit_entries()
        self.assertEqual(
            [entry["action"] for entry in audit],
            ["disable_principal", "enable_principal", "revoke_token"],
        )
        self.assertNotIn(TOKEN_ID, repr(audit))

    def test_slow_admin_registry_does_not_block_liveness_or_admission(self):
        registry = SlowAdminRegistry()
        storage = SQLiteEventStore(":memory:")
        app = create_app(
            storage,
            auth_hook=lambda _request: self.admin,
            grant_registry=registry,
            admin_enabled=True,
            max_concurrent_requests=1,
        )
        payload = {
            "issuer": ISSUER,
            "subject": SUBJECT,
            "tenantId": "tenant-a",
            "role": "collector-reader",
        }
        result = {}
        with TestClient(app) as client:
            worker = threading.Thread(
                target=lambda: result.setdefault(
                    "first", client.post("/v1/admin/grants", json=payload)
                )
            )
            worker.start()
            self.assertTrue(registry.started.wait(timeout=1))
            release_timer = threading.Timer(0.8, registry.release.set)
            release_timer.start()
            try:
                overloaded = client.post("/v1/admin/grants", json=payload)
                self.assertEqual(overloaded.status_code, 503)
                self.assertEqual(
                    overloaded.json()["detail"]["code"], "overloaded"
                )
                started = time.monotonic()
                health = client.get("/healthz")
                elapsed = time.monotonic() - started
                self.assertEqual(health.status_code, 200)
                self.assertLess(elapsed, 0.4)
            finally:
                registry.release.set()
                release_timer.cancel()
                worker.join(timeout=3)
                storage.close()
            self.assertFalse(worker.is_alive())
            self.assertEqual(result["first"].status_code, 200)

    def test_invalid_audit_cursor_is_rejected(self):
        response = self.client.get(
            "/v1/admin/audit", params={"cursor": "not-a-valid-cursor"}
        )
        self.assertEqual(response.status_code, 422)
        self.assertEqual(response.json()["detail"]["code"], "invalid_audit_cursor")


if __name__ == "__main__":
    unittest.main()
