"""Storage contract tests for tenant isolation, migration, and indexed queries."""

import json
import os
import signal
import subprocess
import sys
import sqlite3
import tempfile
import unittest
from datetime import datetime, timedelta, timezone
from pathlib import Path

from prefetchguard_collector.storage import SQLiteEventStore, TenantRetentionPolicy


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

    def test_query_orders_by_absolute_instant_across_offsets(self):
        earlier = {
            "occurredAt": "2026-01-01T10:00:00+02:00",
            "policyContext": {"policyId": "policy-a"},
            "decision": {"result": "allow"},
        }
        later = {
            "occurredAt": "2026-01-01T08:30:00Z",
            "policyContext": {"policyId": "policy-a"},
            "decision": {"result": "allow"},
        }
        self.store.put("tenant-a", "earlier", earlier)
        self.store.put("tenant-a", "later", later)
        items, total = self.store.query("tenant-a", limit=10, offset=0)
        self.assertEqual(total, 2)
        self.assertEqual([item["eventId"] for item in items], ["later", "earlier"])

    def test_delete_before_is_tenant_scoped_and_uses_absolute_time(self):
        def record(occurred_at):
            return {
                "occurredAt": occurred_at,
                "policyContext": {"policyId": "policy-a"},
                "decision": {"result": "allow"},
            }

        self.store.put("tenant-a", "old-a", record("2026-01-01T10:00:00+02:00"))
        self.store.put("tenant-a", "new-a", record("2026-01-01T08:30:00Z"))
        self.store.put("tenant-b", "old-b", record("2026-01-01T07:00:00Z"))
        deleted = self.store.delete_before("tenant-a", "2026-01-01T08:15:00Z")
        self.assertEqual(deleted, 1)
        self.assertEqual(self.store.query("tenant-a", limit=10, offset=0)[1], 1)
        self.assertEqual(self.store.query("tenant-b", limit=10, offset=0)[1], 1)

    def test_delete_before_requires_timezone_offset(self):
        with self.assertRaises(ValueError):
            self.store.delete_before("tenant-a", "2026-01-01T08:15:00")

    def test_tenant_database_migrates_exact_timestamp_sort_key(self):
        with tempfile.TemporaryDirectory() as directory:
            database = Path(directory) / "tenant-legacy.sqlite3"
            connection = sqlite3.connect(database)
            connection.execute(
                """
                CREATE TABLE events (
                    tenant_id TEXT NOT NULL,
                    event_id TEXT NOT NULL,
                    policy_id TEXT NOT NULL,
                    decision_result TEXT NOT NULL,
                    occurred_at TEXT NOT NULL,
                    payload TEXT NOT NULL,
                    PRIMARY KEY (tenant_id, event_id)
                )
                """
            )
            for event_id, occurred_at in (
                ("earlier", "2026-01-01T10:00:00+02:00"),
                ("later", "2026-01-01T08:30:00Z"),
            ):
                record = {
                    "occurredAt": occurred_at,
                    "policyContext": {"policyId": "policy-a"},
                    "decision": {"result": "allow"},
                }
                connection.execute(
                    "INSERT INTO events VALUES (?, ?, ?, ?, ?, ?)",
                    ("tenant-a", event_id, "policy-a", "allow", occurred_at, json.dumps(record)),
                )
            connection.commit()
            connection.close()

            migrated = SQLiteEventStore(str(database))
            try:
                items, total = migrated.query("tenant-a", limit=10, offset=0)
                self.assertEqual(total, 2)
                self.assertEqual([item["eventId"] for item in items], ["later", "earlier"])
                columns = {
                    row[1]
                    for row in migrated._connection.execute("PRAGMA table_info(events)")
                }
                self.assertIn("occurred_at_epoch_us", columns)
            finally:
                migrated.close()


    def test_retention_policy_uses_utc_cutoff_and_strict_tenant_scope(self):
        def record(occurred_at):
            return {
                "occurredAt": occurred_at,
                "policyContext": {"policyId": "policy-a"},
                "decision": {"result": "allow"},
            }

        self.store.put("tenant-a", "expired", record("2026-01-01T08:59:59Z"))
        self.store.put("tenant-a", "boundary", record("2026-01-01T09:00:00Z"))
        self.store.put("tenant-a", "new", record("2026-01-01T09:00:01Z"))
        self.store.put("tenant-b", "other-expired", record("2026-01-01T08:00:00Z"))
        policy = TenantRetentionPolicy(retention_seconds=3600)
        now = datetime(2026, 1, 1, 10, 0, tzinfo=timezone.utc)

        self.assertEqual(self.store.apply_retention_policy("tenant-a", policy, now=now), 1)
        self.assertEqual(self.store.query("tenant-a", limit=10, offset=0)[1], 2)
        self.assertEqual(self.store.query("tenant-b", limit=10, offset=0)[1], 1)

    def test_retention_policy_normalizes_offset_aware_clock_to_utc(self):
        policy = TenantRetentionPolicy(retention_seconds=3600)
        now = datetime(2026, 1, 1, 10, 0, tzinfo=timezone(timedelta(hours=2)))
        self.assertEqual(policy.cutoff(now), "2026-01-01T07:00:00.000000Z")

    def test_disabled_retention_policy_is_a_noop(self):
        record = {
            "occurredAt": "2020-01-01T00:00:00Z",
            "policyContext": {"policyId": "policy-a"},
            "decision": {"result": "allow"},
        }
        self.store.put("tenant-a", "old-event", record)
        policy = TenantRetentionPolicy(retention_seconds=1, enabled=False)
        self.assertEqual(
            self.store.apply_retention_policy(
                "tenant-a", policy, now=datetime(2026, 1, 1, tzinfo=timezone.utc)
            ),
            0,
        )
        self.assertEqual(self.store.query("tenant-a", limit=10, offset=0)[1], 1)

    def test_retention_policy_rejects_invalid_duration_and_naive_clock(self):
        with self.assertRaises(ValueError):
            TenantRetentionPolicy(retention_seconds=0)
        with self.assertRaises(ValueError):
            TenantRetentionPolicy(retention_seconds=True)
        with self.assertRaises(ValueError):
            TenantRetentionPolicy(retention_seconds=60).cutoff(datetime(2026, 1, 1))

    def test_backup_and_restore_preserve_tenant_isolation(self):
        with tempfile.TemporaryDirectory() as directory:
            database = Path(directory) / "events.sqlite3"
            backup = Path(directory) / "events.backup.sqlite3"
            restored_path = Path(directory) / "events-restored.sqlite3"
            store = SQLiteEventStore(str(database))
            record = {
                "occurredAt": "2026-01-01T00:00:00Z",
                "policyContext": {"policyId": "policy-a"},
                "decision": {"result": "allow"},
            }
            store.put("tenant-a", "event-a", record)
            store.put("tenant-b", "event-b", record)
            store.backup_to(backup)
            restored = SQLiteEventStore.restore_from(backup, restored_path)
            try:
                self.assertEqual(restored.query("tenant-a", limit=10, offset=0)[1], 1)
                self.assertEqual(restored.query("tenant-b", limit=10, offset=0)[1], 1)
                self.assertEqual(restored.query("tenant-c", limit=10, offset=0)[1], 0)
                integrity = sqlite3.connect(backup).execute("PRAGMA integrity_check").fetchone()[0]
                self.assertEqual(integrity, "ok")
            finally:
                restored.close()
                store.close()

    def test_backup_and_restore_refuse_to_overwrite_existing_files(self):
        with tempfile.TemporaryDirectory() as directory:
            backup = Path(directory) / "events.backup.sqlite3"
            existing = Path(directory) / "existing.sqlite3"
            existing.write_text("preserve", encoding="utf-8")
            with self.assertRaises(FileExistsError):
                self.store.backup_to(existing)
            self.assertEqual(existing.read_text(encoding="utf-8"), "preserve")

            self.store.backup_to(backup)
            with self.assertRaises(FileExistsError):
                SQLiteEventStore.restore_from(backup, existing)
            self.assertEqual(existing.read_text(encoding="utf-8"), "preserve")

    def test_health_probe_reports_storage_state(self):
        self.assertTrue(self.store.health())



    @unittest.skipUnless(os.name == "posix", "RLIMIT_FSIZE is POSIX-specific")
    def test_backup_size_limit_failure_never_publishes_partial_snapshot(self):
        with tempfile.TemporaryDirectory() as directory:
            database = Path(directory) / "events.sqlite3"
            backup = Path(directory) / "events.backup.sqlite3"
            fixture_path = (
                Path(__file__).resolve().parents[3]
                / "schemas/decision/fixtures/valid/allow.json"
            )
            record = json.loads(fixture_path.read_text(encoding="utf-8"))
            store = SQLiteEventStore(str(database))
            try:
                for index in range(2500):
                    self.assertTrue(
                        store.put("tenant-a", f"size-limit-{index:05d}", record)
                    )
            finally:
                store.close()

            child = """
import resource
import signal
import sqlite3
import sys

from prefetchguard_collector import SQLiteEventStore

signal.signal(signal.SIGXFSZ, signal.SIG_IGN)
resource.setrlimit(resource.RLIMIT_FSIZE, (1_048_576, 1_048_576))
store = SQLiteEventStore(sys.argv[1])
try:
    try:
        store.backup_to(sys.argv[2])
    except sqlite3.Error:
        print("backup-failed-as-expected")
    else:
        raise SystemExit("backup unexpectedly fit within the file-size limit")
finally:
    store.close()
"""
            result = subprocess.run(
                [sys.executable, "-c", child, str(database), str(backup)],
                check=False,
                capture_output=True,
                text=True,
                timeout=20,
            )
            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertIn("backup-failed-as-expected", result.stdout)
            self.assertFalse(backup.exists())
            self.assertEqual(
                list(Path(directory).glob(".events.backup.sqlite3.*.tmp")), []
            )

            reopened = SQLiteEventStore(str(database))
            try:
                self.assertEqual(
                    reopened.query("tenant-a", limit=1, offset=0)[1], 2500
                )
            finally:
                reopened.close()
            connection = sqlite3.connect(database)
            try:
                self.assertEqual(
                    connection.execute("PRAGMA integrity_check").fetchone()[0],
                    "ok",
                )
            finally:
                connection.close()

if __name__ == "__main__":
    unittest.main()
