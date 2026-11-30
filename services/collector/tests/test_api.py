"""Offline API contract tests for the optional collector service."""

import json
import unittest
from pathlib import Path

from fastapi.testclient import TestClient

from prefetchguard_collector import SQLiteEventStore, create_app

ROOT = Path(__file__).resolve().parents[3]
VALID_RECORD = json.loads(
    (ROOT / "schemas/decision/fixtures/valid/allow.json").read_text(encoding="utf-8")
)


def event(event_id="event-1", record=None):
    return {
        "eventId": event_id,
        "decisionRecord": VALID_RECORD if record is None else record,
    }


def envelope(*events):
    return {"schemaVersion": "1.0.0", "events": list(events)}


class CollectorApiTests(unittest.TestCase):
    def setUp(self):
        self.store = SQLiteEventStore(":memory:")
        self.app = create_app(
            self.store,
            auth_hook=lambda _request: True,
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
        app = create_app(SQLiteEventStore(":memory:"), auth_hook=lambda _request: False)
        client = TestClient(app)
        response = client.post("/v1/events:batch", json=envelope(event()))
        self.assertEqual(response.status_code, 401)
        self.assertEqual(response.json()["detail"]["code"], "unauthorized")
        app.state.storage.close()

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


if __name__ == "__main__":
    unittest.main()
