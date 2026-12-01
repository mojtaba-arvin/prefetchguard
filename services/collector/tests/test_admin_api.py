"""Security tests for the opt-in collector administration API."""

import hashlib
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

        first_page = self.client.get("/v1/admin/audit", params={"limit": 1})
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

    def test_invalid_audit_cursor_is_rejected(self):
        response = self.client.get(
            "/v1/admin/audit", params={"cursor": "not-a-valid-cursor"}
        )
        self.assertEqual(response.status_code, 422)
        self.assertEqual(response.json()["detail"]["code"], "invalid_audit_cursor")


if __name__ == "__main__":
    unittest.main()
