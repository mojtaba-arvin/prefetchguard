"""Storage contract tests for idempotency and bounded indexed queries."""

import unittest

from prefetchguard_collector.storage import SQLiteEventStore


class SQLiteEventStoreTests(unittest.TestCase):
    def setUp(self):
        self.store = SQLiteEventStore(":memory:")

    def tearDown(self):
        self.store.close()

    def test_idempotent_insert_and_filtered_query(self):
        allow = {
            "occurredAt": "2026-01-01T00:00:00Z",
            "policyContext": {"policyId": "policy-a"},
            "decision": {"result": "allow"},
        }
        deny = {
            "occurredAt": "2026-01-02T00:00:00Z",
            "policyContext": {"policyId": "policy-b"},
            "decision": {"result": "deny"},
        }
        self.assertTrue(self.store.put("event-a", allow))
        self.assertFalse(self.store.put("event-a", allow))
        self.assertTrue(self.store.put("event-b", deny))
        items, total = self.store.query(
            limit=1, offset=0, policy_id="policy-b", decision_result="deny"
        )
        self.assertEqual(total, 1)
        self.assertEqual(items[0]["eventId"], "event-b")

    def test_health_probe_reports_storage_state(self):
        self.assertTrue(self.store.health())


if __name__ == "__main__":
    unittest.main()
