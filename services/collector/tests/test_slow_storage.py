"""Slow-storage tests proving the async API remains responsive under I/O stalls."""

import json
import threading
import time
import unittest
from pathlib import Path

from fastapi.testclient import TestClient

from prefetchguard_collector import Principal, create_app

ROOT = Path(__file__).resolve().parents[3]
VALID_RECORD = json.loads(
    (ROOT / "schemas/decision/fixtures/valid/allow.json").read_text(
        encoding="utf-8"
    )
)


class SlowStore:
    def __init__(self, *, slow_health=False):
        self.started = threading.Event()
        self.release = threading.Event()
        self.health_started = threading.Event()
        self.health_release = threading.Event()
        self.slow_health = slow_health
        self.records = {}

    def put(self, event_id, decision_record):
        self.started.set()
        self.release.wait(timeout=3)
        if event_id in self.records:
            return False
        self.records[event_id] = decision_record
        return True

    def query(self, *, limit, offset, policy_id=None, decision_result=None):
        rows = [
            {"eventId": event_id, "decisionRecord": record}
            for event_id, record in self.records.items()
        ]
        return rows[offset : offset + limit], len(rows)

    def health(self):
        if self.slow_health:
            self.health_started.set()
            self.health_release.wait(timeout=3)
        return True


def _payload():
    return {
        "schemaVersion": "1.0.0",
        "events": [{"eventId": "slow-event", "decisionRecord": VALID_RECORD}],
    }


def _principal(_request):
    return Principal(
        principal_id="slow-store-test",
        tenant_id="local",
        permissions=frozenset({"events:ingest", "events:read"}),
    )


class SlowStorageResponsivenessTests(unittest.TestCase):
    def test_slow_write_preserves_overload_and_liveness_responsiveness(self):
        store = SlowStore()
        app = create_app(
            store,
            auth_hook=_principal,
            max_concurrent_requests=1,
        )
        result = {}
        with TestClient(app) as client:
            worker = threading.Thread(
                target=lambda: result.setdefault(
                    "first", client.post("/v1/events:batch", json=_payload())
                )
            )
            worker.start()
            self.assertTrue(store.started.wait(timeout=1))
            release_timer = threading.Timer(0.5, store.release.set)
            release_timer.start()
            try:
                overloaded = client.post("/v1/events:batch", json=_payload())
                self.assertEqual(overloaded.status_code, 503)
                self.assertEqual(
                    overloaded.json()["detail"]["code"], "overloaded"
                )
                started = time.monotonic()
                health = client.get("/healthz")
                elapsed = time.monotonic() - started
                self.assertEqual(health.status_code, 200)
                self.assertLess(elapsed, 0.25)
            finally:
                store.release.set()
                release_timer.cancel()
                worker.join(timeout=3)
            self.assertFalse(worker.is_alive())
            self.assertEqual(result["first"].status_code, 200)

    def test_slow_readiness_probe_does_not_block_liveness(self):
        store = SlowStore(slow_health=True)
        app = create_app(store, auth_hook=_principal)
        result = {}
        with TestClient(app) as client:
            worker = threading.Thread(
                target=lambda: result.setdefault("ready", client.get("/readyz"))
            )
            worker.start()
            self.assertTrue(store.health_started.wait(timeout=1))
            release_timer = threading.Timer(0.5, store.health_release.set)
            release_timer.start()
            try:
                started = time.monotonic()
                health = client.get("/healthz")
                elapsed = time.monotonic() - started
                self.assertEqual(health.status_code, 200)
                self.assertLess(elapsed, 0.25)
            finally:
                store.health_release.set()
                release_timer.cancel()
                worker.join(timeout=3)
            self.assertFalse(worker.is_alive())
            self.assertEqual(result["ready"].status_code, 200)


if __name__ == "__main__":
    unittest.main()
