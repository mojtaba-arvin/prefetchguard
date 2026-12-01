"""Storage contract tests for tenant isolation, migration, and indexed queries."""

import json
import sqlite3
import tempfile
import unittest
from pathlib import Path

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
        self.assertTrue(self.store.put("tenant-a", "event-a", allow))
        self.assertFalse(self.store.put("tenant-a", "event-a", allow))
        self.assertTrue(self.store.put("tenant-a", "event-b", deny))
        items, total = self.store.query(
            "tenant-a", limit=1, offset=0, policy_id="policy-b", decision_result="deny"
        )
        self.assertEqual(total, 1)
        self.assertEqual(items[0]["eventId"], "event-b")

    def test_legacy_call_shapes_remain_bound_to_local_tenant(self):
        record = {
            "occurredAt": "2026-01-01T00:00:00Z",
            "policyContext": {"policyId": "legacy-policy"},
            "decision": {"result": "allow"},
        }
        self.assertTrue(self.store.put("legacy-event", record))
        items, total = self.store.query(limit=10, offset=0)
        self.assertEqual(total, 1)
        self.assertEqual(items[0]["eventId"], "legacy-event")
        self.assertEqual(
            self.store.query("tenant-b", limit=10, offset=0)[1],
            0,
        )

    def test_event_ids_are_unique_within_tenant_not_across_tenants(self):
        record = {
            "occurredAt": "2026-01-01T00:00:00Z",
            "policyContext": {"policyId": "policy-a"},
            "decision": {"result": "allow"},
        }
        self.assertTrue(self.store.put("tenant-a", "same-id", record))
        self.assertTrue(self.store.put("tenant-b", "same-id", record))
        self.assertFalse(self.store.put("tenant-a", "same-id", record))
        self.assertEqual(self.store.query("tenant-a", limit=10, offset=0)[1], 1)
        self.assertEqual(self.store.query("tenant-b", limit=10, offset=0)[1], 1)

    def test_legacy_database_migrates_existing_rows_into_local_tenant(self):
        record = {
            "occurredAt": "2026-01-01T00:00:00Z",
            "policyContext": {"policyId": "legacy-policy"},
            "decision": {"result": "allow"},
        }
        with tempfile.TemporaryDirectory() as directory:
            database = Path(directory) / "legacy.sqlite3"
            connection = sqlite3.connect(database)
            connection.execute(
                """
                CREATE TABLE events (
                    event_id TEXT PRIMARY KEY,
                    policy_id TEXT NOT NULL,
                    decision_result TEXT NOT NULL,
                    occurred_at TEXT NOT NULL,
                    payload TEXT NOT NULL
                )
                """
            )
            connection.execute(
                "INSERT INTO events VALUES (?, ?, ?, ?, ?)",
                (
                    "legacy-event",
                    "legacy-policy",
                    "allow",
                    record["occurredAt"],
                    json.dumps(record),
                ),
            )
            connection.commit()
            connection.close()

            migrated = SQLiteEventStore(str(database))
            try:
                local_items, local_total = migrated.query("local", limit=10, offset=0)
                other_items, other_total = migrated.query("tenant-b", limit=10, offset=0)
                self.assertEqual(local_total, 1)
                self.assertEqual(local_items[0]["eventId"], "legacy-event")
                self.assertEqual(other_total, 0)
                self.assertEqual(other_items, [])
            finally:
                migrated.close()

    def test_health_probe_reports_storage_state(self):
        self.assertTrue(self.store.health())


if __name__ == "__main__":
    unittest.main()
