"""Audit export, tamper detection and export-before-delete tests."""

import copy
import json
import sqlite3
import tempfile
import unittest
from datetime import datetime, timezone
from pathlib import Path

from prefetchguard_audit import (
    AuditError,
    AuditRecord,
    AuditVerificationError,
    SQLiteEventRetentionStore,
    export_before_delete,
    export_jsonl,
    import_jsonl,
    verify_jsonl,
)
from prefetchguard_audit.schemas import (
    DECISION_RECORD_SCHEMA,
    PROVENANCE_BUNDLE_SCHEMA,
)

ROOT = Path(__file__).resolve().parents[4]
DECISION = json.loads(
    (ROOT / "schemas/decision/fixtures/valid/allow.json").read_text(encoding="utf-8")
)
PROVENANCE = json.loads(
    (ROOT / "schemas/provenance/fixtures/success.json").read_text(encoding="utf-8")
)
def fixed_clock():
    return datetime(2026, 11, 30, 10, 0, tzinfo=timezone.utc)


FIXED_CLOCK = fixed_clock


def records():
    return [
        AuditRecord("decision", "event-decision-1", copy.deepcopy(DECISION)),
        AuditRecord("provenance", "bundle-provenance-1", copy.deepcopy(PROVENANCE)),
    ]


class AuditExportTests(unittest.TestCase):
    def test_embedded_schemas_match_canonical_repository_contracts(self):
        decision = json.loads(
            (ROOT / "schemas/decision/decision-record.schema.json").read_text(
                encoding="utf-8"
            )
        )
        provenance = json.loads(
            (ROOT / "schemas/provenance/provenance-bundle.schema.json").read_text(
                encoding="utf-8"
            )
        )
        self.assertEqual(DECISION_RECORD_SCHEMA, decision)
        self.assertEqual(PROVENANCE_BUNDLE_SCHEMA, provenance)

    def test_decision_and_provenance_jsonl_round_trip(self):
        jsonl, manifest = export_jsonl(records(), clock=FIXED_CLOCK)
        result = verify_jsonl(jsonl, manifest)
        self.assertTrue(result["valid"], result["errors"])
        self.assertEqual(result["entryCount"], 2)
        imported = import_jsonl(jsonl, manifest)
        self.assertEqual([item.record_type for item in imported], ["decision", "provenance"])
        self.assertEqual(imported[0].record, DECISION)
        self.assertEqual(imported[1].record, PROVENANCE)

    def test_tampered_record_is_detected(self):
        jsonl, manifest = export_jsonl(records(), clock=FIXED_CLOCK)
        entries = [json.loads(line) for line in jsonl.splitlines()]
        entries[0]["record"]["decision"]["reasonCode"] = "tampered_reason"
        tampered = "\n".join(json.dumps(item) for item in entries) + "\n"
        result = verify_jsonl(tampered, manifest)
        self.assertFalse(result["valid"])
        self.assertIn("entry_hash_mismatch:1", result["errors"])

    def test_reordered_records_are_detected(self):
        jsonl, manifest = export_jsonl(records(), clock=FIXED_CLOCK)
        lines = jsonl.splitlines()
        reordered = "\n".join(reversed(lines)) + "\n"
        result = verify_jsonl(reordered, manifest)
        self.assertFalse(result["valid"])
        self.assertTrue(any(error.startswith("sequence_mismatch") for error in result["errors"]))

    def test_truncation_and_duplicate_records_are_detected(self):
        jsonl, manifest = export_jsonl(records(), clock=FIXED_CLOCK)
        truncated = jsonl.splitlines()[0] + "\n"
        result = verify_jsonl(truncated, manifest)
        self.assertFalse(result["valid"])
        self.assertIn("manifest_entry_count_mismatch", result["errors"])

        duplicate_line = jsonl.splitlines()[0]
        duplicated = duplicate_line + "\n" + duplicate_line + "\n"
        duplicate_manifest = {
            **manifest,
            "entryCount": 2,
        }
        result = verify_jsonl(duplicated, duplicate_manifest)
        self.assertFalse(result["valid"])
        self.assertIn("duplicate_record_id:2", result["errors"])

    def test_duplicate_record_ids_are_rejected_during_export(self):
        with self.assertRaises(AuditError):
            export_jsonl(
                [
                    AuditRecord("decision", "same-id", DECISION),
                    AuditRecord("decision", "same-id", DECISION),
                ]
            )

    def test_manifest_tampering_is_detected(self):
        jsonl, manifest = export_jsonl(records(), clock=FIXED_CLOCK)
        changed = {**manifest, "finalHash": "f" * 64}
        result = verify_jsonl(jsonl, changed)
        self.assertFalse(result["valid"])
        self.assertIn("manifest_final_hash_mismatch", result["errors"])

    def test_optional_signature_is_verified_and_key_identity_is_covered(self):
        def signer(digest):
            return b"test-signature:" + digest

        def verifier(digest, signature, key_id):
            return key_id == "audit-key-1" and signature == b"test-signature:" + digest

        jsonl, manifest = export_jsonl(
            records(), clock=FIXED_CLOCK, signer=signer, key_id="audit-key-1"
        )
        result = verify_jsonl(jsonl, manifest, verifier=verifier, require_signature=True)
        self.assertTrue(result["valid"], result["errors"])
        self.assertTrue(result["signatureVerified"])

        changed_key = {**manifest, "keyId": "other-key"}
        result = verify_jsonl(jsonl, changed_key, verifier=verifier, require_signature=True)
        self.assertFalse(result["valid"])
        self.assertIn("manifest_hash_mismatch", result["errors"])

    def test_signed_export_requires_verifier_when_deleting(self):
        class Store:
            def list_before(self, cutoff, limit):
                return records()

            def delete_ids(self, record_ids):
                self.deleted = list(record_ids)
                return len(record_ids)

        with tempfile.TemporaryDirectory() as directory:
            with self.assertRaises(AuditError):
                export_before_delete(
                    Store(),
                    cutoff="2026-12-01T00:00:00Z",
                    jsonl_path=Path(directory) / "records.jsonl",
                    manifest_path=Path(directory) / "manifest.json",
                    signer=lambda digest: b"signature",
                    key_id="audit-key-1",
                )

    def test_sensitive_or_unknown_record_fields_are_rejected(self):
        sensitive = copy.deepcopy(DECISION)
        sensitive["prompt"] = "do not export this"
        with self.assertRaises(AuditError):
            AuditRecord("decision", "event-sensitive", sensitive)

    def test_export_before_delete_verifies_disk_artifacts_before_deletion(self):
        with tempfile.TemporaryDirectory() as directory:
            database = Path(directory) / "collector.sqlite3"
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
            old_one = copy.deepcopy(DECISION)
            old_one["occurredAt"] = "2026-01-01T00:00:00Z"
            old_two = copy.deepcopy(DECISION)
            old_two["occurredAt"] = "2026-01-02T00:00:00Z"
            recent = copy.deepcopy(DECISION)
            recent["occurredAt"] = "2026-02-01T00:00:00Z"
            for event_id, record in [
                ("event-old-1", old_one),
                ("event-old-2", old_two),
                ("event-recent", recent),
            ]:
                connection.execute(
                    "INSERT INTO events VALUES (?, ?, ?, ?, ?)",
                    (
                        event_id,
                        record["policyContext"]["policyId"],
                        record["decision"]["result"],
                        record["occurredAt"],
                        json.dumps(record),
                    ),
                )
            connection.commit()
            connection.close()

            store = SQLiteEventRetentionStore(str(database))
            jsonl_path = Path(directory) / "audit.jsonl"
            manifest_path = Path(directory) / "audit.manifest.json"
            result = export_before_delete(
                store,
                cutoff="2026-01-15T00:00:00Z",
                jsonl_path=jsonl_path,
                manifest_path=manifest_path,
                clock=FIXED_CLOCK,
            )
            self.assertEqual(result["exported"], 2)
            self.assertEqual(result["deleted"], 2)
            self.assertTrue(result["verification"]["valid"])
            self.assertTrue(jsonl_path.exists())
            self.assertTrue(manifest_path.exists())
            self.assertEqual(
                verify_jsonl(
                    jsonl_path.read_text(encoding="utf-8"),
                    json.loads(manifest_path.read_text(encoding="utf-8")),
                )["valid"],
                True,
            )
            remaining = store.connection.execute("SELECT COUNT(*) FROM events").fetchone()[0]
            self.assertEqual(remaining, 1)
            store.close()

    def test_existing_export_path_prevents_deletion(self):
        class Store:
            def __init__(self):
                self.deleted = False

            def list_before(self, cutoff, limit):
                return records()

            def delete_ids(self, record_ids):
                self.deleted = True
                return len(record_ids)

        with tempfile.TemporaryDirectory() as directory:
            jsonl_path = Path(directory) / "existing.jsonl"
            manifest_path = Path(directory) / "manifest.json"
            jsonl_path.write_text("existing", encoding="utf-8")
            store = Store()
            with self.assertRaises(AuditError):
                export_before_delete(
                    store,
                    cutoff="2026-12-01T00:00:00Z",
                    jsonl_path=jsonl_path,
                    manifest_path=manifest_path,
                )
            self.assertFalse(store.deleted)

    def test_retention_store_requires_collector_events_table(self):
        with tempfile.TemporaryDirectory() as directory:
            database = Path(directory) / "empty.sqlite3"
            sqlite3.connect(database).close()
            with self.assertRaises(AuditError):
                SQLiteEventRetentionStore(str(database))


if __name__ == "__main__":
    unittest.main()
