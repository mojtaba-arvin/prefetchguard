"""Offline tests for tenant-scoped metadata archives."""

import copy
import hashlib
import json
import sqlite3
import tempfile
import unittest
from pathlib import Path

from prefetchguard_collector import Principal, SQLiteEventStore

ROOT = Path(__file__).resolve().parents[3]
VALID_RECORD = json.loads(
    (ROOT / "schemas/decision/fixtures/valid/allow.json").read_text(encoding="utf-8")
)


def decision_record(occurred_at, policy_id):
    record = copy.deepcopy(VALID_RECORD)
    record["occurredAt"] = occurred_at
    record["policyContext"]["policyId"] = policy_id
    return record


def write_archive(path, records, tenant_id="tenant-a"):
    data_lines = [
        json.dumps(record, sort_keys=True, separators=(",", ":")) + "\n"
        for record in records
    ]
    manifest = {
        "archiveVersion": "1.0.0",
        "tenantId": tenant_id,
        "recordCount": len(records),
        "sha256": hashlib.sha256("".join(data_lines).encode("utf-8")).hexdigest(),
    }
    path.write_text(
        json.dumps(manifest, sort_keys=True, separators=(",", ":"))
        + "\n"
        + "".join(data_lines),
        encoding="utf-8",
    )


class TenantArchiveTests(unittest.TestCase):
    def setUp(self):
        self.store = SQLiteEventStore(":memory:")
        self.exporter = Principal(
            principal_id="tenant-a-exporter",
            tenant_id="tenant-a",
            permissions=frozenset({"events:export"}),
        )
        self.importer = Principal(
            principal_id="tenant-a-importer",
            tenant_id="tenant-a",
            permissions=frozenset({"events:import"}),
        )

    def tearDown(self):
        self.store.close()

    def test_export_is_tenant_scoped_deterministic_and_verifiable(self):
        self.store.put(
            "tenant-a", "event-a2", decision_record("2026-01-01T09:00:00Z", "policy-a")
        )
        self.store.put(
            "tenant-a", "event-a1", decision_record("2026-01-01T08:00:00Z", "policy-a")
        )
        self.store.put(
            "tenant-b", "event-b1", decision_record("2026-01-01T07:00:00Z", "policy-b")
        )
        with tempfile.TemporaryDirectory() as directory:
            first = Path(directory) / "first.jsonl"
            second = Path(directory) / "second.jsonl"
            manifest = self.store.export_tenant_archive(self.exporter, "tenant-a", first)
            self.store.export_tenant_archive(self.exporter, "tenant-a", second)
            self.assertEqual(first.read_bytes(), second.read_bytes())
            self.assertEqual(manifest["tenantId"], "tenant-a")
            self.assertEqual(manifest["recordCount"], 2)
            self.assertEqual(
                SQLiteEventStore.verify_tenant_archive(first),
                manifest,
            )
            contents = first.read_text(encoding="utf-8")
            self.assertNotIn("event-b1", contents)

    def test_import_is_tenant_scoped_atomic_and_idempotent(self):
        self.store.put(
            "tenant-a", "event-a1", decision_record("2026-01-01T08:00:00Z", "policy-a")
        )
        self.store.put(
            "tenant-a", "event-a2", decision_record("2026-01-01T09:00:00Z", "policy-a")
        )
        with tempfile.TemporaryDirectory() as directory:
            archive = Path(directory) / "tenant-a.jsonl"
            self.store.export_tenant_archive(self.exporter, "tenant-a", archive)
            restored = SQLiteEventStore(":memory:")
            try:
                first = restored.import_tenant_archive(self.importer, archive, "tenant-a")
                second = restored.import_tenant_archive(self.importer, archive, "tenant-a")
                self.assertEqual(first, {"tenantId": "tenant-a", "inserted": 2, "duplicates": 0, "tombstoned": 0})
                self.assertEqual(second, {"tenantId": "tenant-a", "inserted": 0, "duplicates": 2, "tombstoned": 0})
                self.assertEqual(restored.query("tenant-a", limit=10, offset=0)[1], 2)
                self.assertEqual(restored.query("tenant-b", limit=10, offset=0)[1], 0)
                with self.assertRaisesRegex(ValueError, "cross-tenant"):
                    restored.import_tenant_archive(
                        Principal(
                            principal_id="tenant-b-importer",
                            tenant_id="tenant-b",
                            permissions=frozenset({"events:import"}),
                        ),
                        archive,
                        "tenant-b",
                    )
                self.assertEqual(restored.query("tenant-b", limit=10, offset=0)[1], 0)
            finally:
                restored.close()

    def test_import_rolls_back_earlier_rows_on_conflicting_event(self):
        self.store.put(
            "tenant-a", "event-a1", decision_record("2026-01-01T08:00:00Z", "policy-a")
        )
        self.store.put(
            "tenant-a", "event-a2", decision_record("2026-01-01T09:00:00Z", "policy-a")
        )
        with tempfile.TemporaryDirectory() as directory:
            archive = Path(directory) / "tenant-a.jsonl"
            self.store.export_tenant_archive(self.exporter, "tenant-a", archive)
            target = SQLiteEventStore(":memory:")
            try:
                target.put(
                    "tenant-a",
                    "event-a2",
                    decision_record("2026-01-01T09:00:00Z", "policy-conflict"),
                )
                with self.assertRaisesRegex(ValueError, "conflicts"):
                    target.import_tenant_archive(self.importer, archive, "tenant-a")
                self.assertEqual(target.query("tenant-a", limit=10, offset=0)[1], 1)
                items, _ = target.query("tenant-a", limit=10, offset=0)
                self.assertEqual(items[0]["eventId"], "event-a2")
            finally:
                target.close()

    def test_verifier_rejects_tampered_and_truncated_archives(self):
        self.store.put(
            "tenant-a", "event-a1", decision_record("2026-01-01T08:00:00Z", "policy-a")
        )
        with tempfile.TemporaryDirectory() as directory:
            archive = Path(directory) / "tenant-a.jsonl"
            self.store.export_tenant_archive(self.exporter, "tenant-a", archive)
            original = archive.read_text(encoding="utf-8")
            archive.write_text(original.replace("event-a1", "event-x1"), encoding="utf-8")
            with self.assertRaisesRegex(ValueError, "checksum"):
                SQLiteEventStore.verify_tenant_archive(archive)
            archive.write_text(original[:-1], encoding="utf-8")
            with self.assertRaisesRegex(ValueError, "truncated"):
                SQLiteEventStore.verify_tenant_archive(archive)

    def test_verifier_rejects_reordered_duplicate_and_schema_invalid_records(self):
        earlier = {
            "eventId": "event-a1",
            "decisionRecord": decision_record("2026-01-01T08:00:00Z", "policy-a"),
        }
        later = {
            "eventId": "event-a2",
            "decisionRecord": decision_record("2026-01-01T09:00:00Z", "policy-a"),
        }
        with tempfile.TemporaryDirectory() as directory:
            archive = Path(directory) / "manual.jsonl"
            write_archive(archive, [later, earlier])
            with self.assertRaisesRegex(ValueError, "event order"):
                SQLiteEventStore.verify_tenant_archive(archive)

            write_archive(archive, [earlier, earlier])
            with self.assertRaisesRegex(ValueError, "duplicate"):
                SQLiteEventStore.verify_tenant_archive(archive)

            invalid = {"eventId": "event-invalid", "decisionRecord": {}}
            write_archive(archive, [invalid])
            with self.assertRaisesRegex(ValueError, "invalid decision record"):
                SQLiteEventStore.verify_tenant_archive(archive)

    def test_export_and_import_require_dedicated_tenant_permissions(self):
        reader = Principal(
            principal_id="reader",
            tenant_id="tenant-a",
            permissions=frozenset({"events:read"}),
        )
        wrong_tenant = Principal(
            principal_id="other-tenant-exporter",
            tenant_id="tenant-b",
            permissions=frozenset({"events:export"}),
        )
        with tempfile.TemporaryDirectory() as directory:
            archive = Path(directory) / "denied.jsonl"
            with self.assertRaises(PermissionError):
                self.store.export_tenant_archive(reader, "tenant-a", archive)
            with self.assertRaises(PermissionError):
                self.store.export_tenant_archive(wrong_tenant, "tenant-a", archive)
            with self.assertRaises(PermissionError):
                self.store.import_tenant_archive(reader, archive, "tenant-a")
            self.assertFalse(archive.exists())

    def test_export_refuses_to_overwrite_an_existing_archive(self):
        with tempfile.TemporaryDirectory() as directory:
            archive = Path(directory) / "existing.jsonl"
            archive.write_text("preserve", encoding="utf-8")
            with self.assertRaises(FileExistsError):
                self.store.export_tenant_archive(self.exporter, "tenant-a", archive)
            self.assertEqual(archive.read_text(encoding="utf-8"), "preserve")



    def test_tombstones_prevent_old_archive_reimport_after_retention(self):
        record = decision_record("2026-01-01T08:00:00Z", "policy-a")
        self.store.put("tenant-a", "event-a1", record)
        with tempfile.TemporaryDirectory() as directory:
            archive = Path(directory) / "tenant-a.jsonl"
            tombstones = Path(directory) / "tenant-a.tombstones.jsonl"
            self.store.export_tenant_archive(self.exporter, "tenant-a", archive)
            self.assertEqual(
                self.store.delete_before("tenant-a", "2026-01-02T00:00:00Z"),
                1,
            )
            manifest = self.store.export_tenant_tombstones(
                self.exporter, "tenant-a", tombstones
            )
            self.assertEqual(manifest["recordCount"], 1)
            self.assertEqual(
                SQLiteEventStore.verify_tenant_tombstones(tombstones),
                manifest,
            )
            restored = SQLiteEventStore(":memory:")
            try:
                restored.import_tenant_tombstones(
                    self.importer, tombstones, "tenant-a"
                )
                result = restored.import_tenant_archive(
                    self.importer, archive, "tenant-a"
                )
                self.assertEqual(
                    result,
                    {
                        "tenantId": "tenant-a",
                        "inserted": 0,
                        "duplicates": 0,
                        "tombstoned": 1,
                    },
                )
                self.assertEqual(restored.query("tenant-a", limit=10, offset=0)[1], 0)
                self.assertFalse(restored.put("tenant-a", "event-a1", record))
            finally:
                restored.close()

    def test_tombstone_import_deletes_only_target_tenant_and_requires_same_tenant(self):
        record = decision_record("2026-01-01T08:00:00Z", "policy-a")
        self.store.put("tenant-a", "shared-event-id", record)
        self.store.delete_before("tenant-a", "2026-01-02T00:00:00Z")
        with tempfile.TemporaryDirectory() as directory:
            tombstones = Path(directory) / "tenant-a.tombstones.jsonl"
            self.store.export_tenant_tombstones(
                self.exporter, "tenant-a", tombstones
            )
            target = SQLiteEventStore(":memory:")
            try:
                target.put("tenant-a", "shared-event-id", record)
                target.put("tenant-b", "shared-event-id", record)
                tenant_b_importer = Principal(
                    principal_id="tenant-b-importer",
                    tenant_id="tenant-b",
                    permissions=frozenset({"events:import"}),
                )
                with self.assertRaisesRegex(ValueError, "cross-tenant"):
                    target.import_tenant_tombstones(
                        tenant_b_importer, tombstones, "tenant-b"
                    )
                target.import_tenant_tombstones(
                    self.importer, tombstones, "tenant-a"
                )
                self.assertEqual(target.query("tenant-a", limit=10, offset=0)[1], 0)
                self.assertEqual(target.query("tenant-b", limit=10, offset=0)[1], 1)
            finally:
                target.close()

    def test_tombstone_archive_rejects_tampering_and_missing_permission(self):
        record = decision_record("2026-01-01T08:00:00Z", "policy-a")
        self.store.put("tenant-a", "event-a1", record)
        self.store.delete_before("tenant-a", "2026-01-02T00:00:00Z")
        reader = Principal(
            principal_id="reader",
            tenant_id="tenant-a",
            permissions=frozenset({"events:read"}),
        )
        with tempfile.TemporaryDirectory() as directory:
            tombstones = Path(directory) / "tenant-a.tombstones.jsonl"
            with self.assertRaises(PermissionError):
                self.store.export_tenant_tombstones(reader, "tenant-a", tombstones)
            self.store.export_tenant_tombstones(
                self.exporter, "tenant-a", tombstones
            )
            original = tombstones.read_text(encoding="utf-8")
            tombstones.write_text(original.replace("event-a1", "event-x1"), encoding="utf-8")
            with self.assertRaisesRegex(ValueError, "checksum"):
                SQLiteEventStore.verify_tenant_tombstones(tombstones)
            tombstones.write_text(original[:-1], encoding="utf-8")
            with self.assertRaisesRegex(ValueError, "truncated"):
                SQLiteEventStore.verify_tenant_tombstones(tombstones)

    def test_backup_restore_preserves_tombstones(self):
        record = decision_record("2026-01-01T08:00:00Z", "policy-a")
        with tempfile.TemporaryDirectory() as directory:
            backup = Path(directory) / "events.backup.sqlite3"
            restored_path = Path(directory) / "events-restored.sqlite3"
            self.store.put("tenant-a", "event-a1", record)
            self.store.delete_before("tenant-a", "2026-01-02T00:00:00Z")
            self.store.backup_to(backup)
            restored = SQLiteEventStore.restore_from(backup, restored_path)
            try:
                self.assertFalse(restored.put("tenant-a", "event-a1", record))
                self.assertEqual(restored.query("tenant-a", limit=10, offset=0)[1], 0)
            finally:
                restored.close()


    def test_restore_missing_backup_fails_without_creating_destination(self):
        with tempfile.TemporaryDirectory() as directory:
            backup = Path(directory) / "missing.sqlite3"
            destination = Path(directory) / "restored.sqlite3"
            with self.assertRaises(FileNotFoundError):
                SQLiteEventStore.restore_from(backup, destination)
            self.assertFalse(destination.exists())

    def test_restore_rejects_corrupt_backup_without_publishing_destination(self):
        with tempfile.TemporaryDirectory() as directory:
            backup = Path(directory) / "corrupt.sqlite3"
            destination = Path(directory) / "restored.sqlite3"
            backup.write_bytes(b"not a SQLite database")
            with self.assertRaises(sqlite3.DatabaseError):
                SQLiteEventStore.restore_from(backup, destination)
            self.assertFalse(destination.exists())
            self.assertEqual(
                sorted(path.name for path in Path(directory).iterdir()),
                ["corrupt.sqlite3"],
            )

    def test_restore_refuses_existing_destination_without_overwriting(self):
        with tempfile.TemporaryDirectory() as directory:
            backup = Path(directory) / "backup.sqlite3"
            destination = Path(directory) / "restored.sqlite3"
            self.store.backup_to(backup)
            destination.write_text("preserve existing file", encoding="utf-8")
            with self.assertRaises(FileExistsError):
                SQLiteEventStore.restore_from(backup, destination)
            self.assertEqual(
                destination.read_text(encoding="utf-8"), "preserve existing file"
            )

    def test_restore_refuses_backup_as_its_own_destination(self):
        with tempfile.TemporaryDirectory() as directory:
            backup = Path(directory) / "backup.sqlite3"
            self.store.backup_to(backup)
            with self.assertRaisesRegex(ValueError, "must differ"):
                SQLiteEventStore.restore_from(backup, backup)

    def test_backup_refuses_existing_destination_without_overwriting(self):
        with tempfile.TemporaryDirectory() as directory:
            destination = Path(directory) / "backup.sqlite3"
            destination.write_text("preserve existing file", encoding="utf-8")
            with self.assertRaises(FileExistsError):
                self.store.backup_to(destination)
            self.assertEqual(
                destination.read_text(encoding="utf-8"), "preserve existing file"
            )

if __name__ == "__main__":
    unittest.main()
