"""Offline API contract tests for the optional tenant-scoped collector service."""

import asyncio
import json
import unittest
from pathlib import Path

import httpx
from fastapi.testclient import TestClient

from prefetchguard_collector import Principal, SQLiteEventStore, create_app

ROOT = Path(__file__).resolve().parents[3]
VALID_RECORD = json.loads(
    (ROOT / "schemas/decision/fixtures/valid/allow.json").read_text(encoding="utf-8")
)


def event(event_id="event-1", record=None, **extra):
    return {
        "eventId": event_id,
        "decisionRecord": VALID_RECORD if record is None else record,
        **extra,
    }


def envelope(*events):
    return {"schemaVersion": "1.0.0", "events": list(events)}


def principal(tenant_id="tenant-a", permissions=None):
    return Principal(
        principal_id=f"operator-{tenant_id}",
        tenant_id=tenant_id,
        permissions=frozenset(
            {"events:ingest", "events:read"} if permissions is None else permissions
        ),
    )


class LegacyMemoryStore:
    """Minimal 1.x backend retained for local-only compatibility tests."""

    def __init__(self):
        self.records = {}

    def __bool__(self):
        # A valid injected backend must not be discarded because it is falsey.
        return False

    def put(self, event_id, decision_record):
        if event_id in self.records:
            return False
        self.records[event_id] = decision_record
        return True

    def query(self, *, limit, offset, policy_id=None, decision_result=None):
        rows = [
            {"eventId": event_id, "decisionRecord": record}
            for event_id, record in self.records.items()
            if (policy_id is None or record["policyContext"]["policyId"] == policy_id)
            and (decision_result is None or record["decision"]["result"] == decision_result)
        ]
        return rows[offset : offset + limit], len(rows)

    def health(self):
        return True


class CollectorApiTests(unittest.TestCase):
    def setUp(self):
        self.store = SQLiteEventStore(":memory:")
        self.app = create_app(
            self.store,
            auth_hook=lambda _request: principal(),
            max_body_bytes=8192,
            max_batch_events=3,
            max_query_limit=10,
        )
        self.client = TestClient(self.app)

    def tearDown(self):
        self.store.close()

    def test_health_and_readiness_do_not_require_authentication(self):
        self.assertEqual(self.client.get("/healthz").json(), {"status": "ok"})
        self.assertEqual(self.client.get("/readyz").json(), {"status": "ready"})

    def test_missing_auth_configuration_fails_closed(self):
        app = create_app(SQLiteEventStore(":memory:"))
        client = TestClient(app)
        response = client.post(
            "/v1/events:batch",
            json=envelope(event()),
        )
        self.assertEqual(response.status_code, 503)
        self.assertEqual(response.json()["detail"]["code"], "auth_not_configured")
        app.state.storage.close()

    def test_rejected_authentication_does_not_ingest(self):
        app = create_app(SQLiteEventStore(":memory:"), auth_hook=lambda _request: None)
        client = TestClient(app)
        response = client.post("/v1/events:batch", json=envelope(event()))
        self.assertEqual(response.status_code, 401)
        self.assertEqual(response.json()["detail"]["code"], "unauthorized")
        app.state.storage.close()

    def test_non_boolean_authentication_result_fails_closed(self):
        app = create_app(SQLiteEventStore(":memory:"), auth_hook=lambda _request: "true")
        client = TestClient(app)
        response = client.post("/v1/events:batch", json=envelope(event()))
        self.assertEqual(response.status_code, 503)
        self.assertEqual(response.json()["detail"]["code"], "auth_invalid_result")
        app.state.storage.close()

    def test_legacy_boolean_auth_hook_maps_only_to_local_tenant(self):
        app = create_app(SQLiteEventStore(":memory:"), auth_hook=lambda _request: True)
        client = TestClient(app)
        ingested = client.post("/v1/events:batch", json=envelope(event("legacy-local")))
        self.assertEqual(ingested.status_code, 200)
        queried = client.get("/v1/events", params={"limit": 10})
        self.assertEqual(queried.status_code, 200)
        self.assertEqual(queried.json()["total"], 1)
        app.state.storage.close()

    def test_missing_operation_permission_is_denied(self):
        app = create_app(
            self.store,
            auth_hook=lambda _request: principal(permissions={"events:ingest"}),
        )
        response = TestClient(app).get("/v1/events")
        self.assertEqual(response.status_code, 403)
        self.assertEqual(response.json()["detail"]["code"], "forbidden")

    def test_legacy_storage_backend_is_local_only(self):
        legacy_store = LegacyMemoryStore()
        local_app = create_app(
            legacy_store,
            auth_hook=lambda _request: principal("local"),
        )
        local_client = TestClient(local_app)
        ingested = local_client.post(
            "/v1/events:batch", json=envelope(event("legacy-store-event"))
        )
        self.assertEqual(ingested.status_code, 200)
        self.assertEqual(
            local_client.get("/v1/events", params={"limit": 10}).json()["total"], 1
        )

        tenant_app = create_app(
            legacy_store,
            auth_hook=lambda _request: principal("tenant-b"),
        )
        tenant_response = TestClient(tenant_app).get(
            "/v1/events", params={"limit": 10}
        )
        self.assertEqual(tenant_response.status_code, 403)
        self.assertEqual(
            tenant_response.json()["detail"]["code"], "tenant_scope_unavailable"
        )

    def test_ingestion_is_idempotent_and_reports_partial_batches(self):
        response = self.client.post(
            "/v1/events:batch",
            json=envelope(event("event-1"), event("event-invalid", {})),
        )
        self.assertEqual(response.status_code, 207)
        self.assertEqual(response.json()["accepted"], ["event-1"])
        self.assertEqual(response.json()["rejected"][0]["code"], "invalid_decision_record")
        self.assertTrue(response.json()["partial"])

        duplicate = self.client.post(
            "/v1/events:batch",
            json=envelope(event("event-1")),
        )
        self.assertEqual(duplicate.status_code, 200)
        self.assertEqual(duplicate.json()["duplicates"], ["event-1"])
        self.assertEqual(duplicate.json()["accepted"], [])

    def test_tenant_scope_is_server_derived_and_same_event_id_isolated(self):
        tenant_a = TestClient(
            create_app(
                self.store,
                auth_hook=lambda _request: principal("tenant-a"),
            )
        )
        tenant_b = TestClient(
            create_app(
                self.store,
                auth_hook=lambda _request: principal("tenant-b"),
            )
        )
        for client in (tenant_a, tenant_b):
            response = client.post("/v1/events:batch", json=envelope(event("shared-id")))
            self.assertEqual(response.status_code, 200)

        a_items = tenant_a.get("/v1/events", params={"limit": 10}).json()
        b_items = tenant_b.get("/v1/events", params={"limit": 10}).json()
        self.assertEqual(a_items["total"], 1)
        self.assertEqual(b_items["total"], 1)
        self.assertEqual(a_items["items"][0]["eventId"], "shared-id")
        self.assertEqual(b_items["items"][0]["eventId"], "shared-id")

        tenant_c = TestClient(
            create_app(
                self.store,
                auth_hook=lambda _request: principal("tenant-c"),
            )
        )
        self.assertEqual(tenant_c.get("/v1/events", params={"limit": 10}).json()["total"], 0)

    def test_client_cannot_choose_tenant_in_event_envelope(self):
        response = self.client.post(
            "/v1/events:batch",
            json=envelope(event("forged", tenantId="tenant-b")),
        )
        self.assertEqual(response.status_code, 207)
        self.assertEqual(response.json()["rejected"][0]["code"], "invalid_event")
        self.assertEqual(self.client.get("/v1/events", params={"limit": 10}).json()["total"], 0)

    def test_query_is_bounded_and_supports_policy_and_result_filters(self):
        self.client.post(
            "/v1/events:batch",
            json=envelope(
                event("event-allow"),
                event(
                    "event-deny",
                    {
                        **VALID_RECORD,
                        "decision": {
                            **VALID_RECORD["decision"],
                            "result": "deny",
                            "reasonCode": "resource_category_denied",
                        },
                    },
                ),
            ),
        )
        response = self.client.get(
            "/v1/events",
            params={"decision_result": "allow", "limit": 1, "offset": 0},
        )
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()["total"], 1)
        self.assertEqual(response.json()["items"][0]["eventId"], "event-allow")

    def test_invalid_query_values_are_rejected(self):
        response = self.client.get("/v1/events", params={"decision_result": "execute"})
        self.assertEqual(response.status_code, 422)
        response = self.client.get("/v1/events", params={"limit": 11})
        self.assertEqual(response.status_code, 422)

    def test_oversized_and_malformed_requests_have_stable_errors(self):
        oversized = self.client.post(
            "/v1/events:batch",
            content=b"x" * 9000,
            headers={"content-type": "application/json"},
        )
        self.assertEqual(oversized.status_code, 413)
        self.assertEqual(oversized.json()["detail"]["code"], "body_too_large")

        malformed = self.client.post(
            "/v1/events:batch",
            content="{",
            headers={"content-type": "application/json"},
        )
        self.assertEqual(malformed.status_code, 400)
        self.assertEqual(malformed.json()["detail"]["code"], "invalid_json")

    def test_unsupported_content_type_and_invalid_envelope_are_rejected(self):
        media = self.client.post("/v1/events:batch", content="{}", headers={"content-type": "text/plain"})
        self.assertEqual(media.status_code, 415)
        invalid = self.client.post(
            "/v1/events:batch",
            json={"schemaVersion": "2.0.0", "events": [event()]},
        )
        self.assertEqual(invalid.status_code, 422)
        self.assertEqual(invalid.json()["detail"]["code"], "invalid_batch_envelope")

    def test_batch_limit_is_enforced(self):
        response = self.client.post(
            "/v1/events:batch",
            json=envelope(event("1"), event("2"), event("3"), event("4")),
        )
        self.assertEqual(response.status_code, 422)



class CollectorAdmissionTests(unittest.IsolatedAsyncioTestCase):
    async def test_excess_requests_are_rejected_before_body_auth_or_storage(self):
        store = SQLiteEventStore(":memory:")
        auth_entered = asyncio.Event()
        release_auth = asyncio.Event()
        auth_calls = 0

        async def slow_auth(_request):
            nonlocal auth_calls
            auth_calls += 1
            if auth_calls == 1:
                auth_entered.set()
                await release_auth.wait()
            return principal()

        app = create_app(
            store,
            auth_hook=slow_auth,
            max_concurrent_requests=1,
        )
        transport = httpx.ASGITransport(app=app)
        try:
            async with httpx.AsyncClient(
                transport=transport, base_url="http://collector.test"
            ) as client:
                first_request = asyncio.create_task(
                    client.post(
                        "/v1/events:batch",
                        json=envelope(event("first")),
                    )
                )
                await asyncio.wait_for(auth_entered.wait(), timeout=2)

                overloaded = await client.post(
                    "/v1/events:batch",
                    json=envelope(event("rejected-before-body")),
                )
                self.assertEqual(overloaded.status_code, 503)
                self.assertEqual(overloaded.json()["detail"]["code"], "overloaded")
                self.assertEqual(overloaded.headers["retry-after"], "1")
                self.assertEqual(auth_calls, 1)

                # Health probes bypass admission and remain useful under overload.
                self.assertEqual((await client.get("/healthz")).status_code, 200)
                self.assertEqual((await client.get("/readyz")).status_code, 200)

                release_auth.set()
                first = await first_request
                self.assertEqual(first.status_code, 200)

                after_release = await client.post(
                    "/v1/events:batch",
                    json=envelope(event("after-release")),
                )
                self.assertEqual(after_release.status_code, 200)
                queried = await client.get("/v1/events", params={"limit": 10})
                self.assertEqual(queried.status_code, 200)
                self.assertEqual(queried.json()["total"], 2)
        finally:
            release_auth.set()
            store.close()

    def test_request_admission_limit_must_be_positive(self):
        with self.assertRaises(ValueError):
            create_app(auth_hook=lambda _request: principal(), max_concurrent_requests=0)


if __name__ == "__main__":
    unittest.main()
