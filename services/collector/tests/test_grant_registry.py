"""Offline tests for the SQLite tenant grant and revocation registry."""

import hashlib
import sqlite3
import tempfile
import unittest
from pathlib import Path

from prefetchguard_collector import Principal, SQLiteGrantRegistry, TenantGrant

ISSUER = "https://issuer.example"
SUBJECT = "operator-private-subject"
TOKEN_ID = "private-token-id"


class SQLiteGrantRegistryTests(unittest.TestCase):
    def setUp(self):
        self.registry = SQLiteGrantRegistry(":memory:")
        self.admin = Principal(
            principal_id="control-plane-admin",
            tenant_id="control-plane",
            permissions=frozenset({"identity:admin"}),
        )

    def tearDown(self):
        self.registry.close()

    def test_role_grants_resolve_only_the_authorized_tenants(self):
        self.assertTrue(
            self.registry.grant_role(
                self.admin, ISSUER, SUBJECT, "tenant-a", "collector-reader"
            )
        )
        self.assertTrue(
            self.registry.grant_role(
                self.admin, ISSUER, SUBJECT, "tenant-b", "collector-writer"
            )
        )
        self.assertFalse(
            self.registry.grant_role(
                self.admin, ISSUER, SUBJECT, "tenant-a", "collector-reader"
            )
        )
        grants = self.registry.resolve_grants(ISSUER, SUBJECT, TOKEN_ID)
        self.assertEqual(
            grants,
            [
                TenantGrant("tenant-a", frozenset({"collector-reader"})),
                TenantGrant("tenant-b", frozenset({"collector-writer"})),
            ],
        )

    def test_token_revocation_takes_effect_on_the_next_resolution(self):
        self.registry.grant_role(
            self.admin, ISSUER, SUBJECT, "tenant-a", "collector-reader"
        )
        self.assertEqual(len(self.registry.resolve_grants(ISSUER, SUBJECT, TOKEN_ID)), 1)
        self.assertTrue(self.registry.revoke_token(self.admin, ISSUER, TOKEN_ID))
        self.assertEqual(self.registry.resolve_grants(ISSUER, SUBJECT, TOKEN_ID), [])
        self.assertFalse(self.registry.revoke_token(self.admin, ISSUER, TOKEN_ID))

    def test_disable_and_enable_principal_preserves_only_remaining_grants(self):
        self.registry.grant_role(
            self.admin, ISSUER, SUBJECT, "tenant-a", "collector-reader"
        )
        self.registry.grant_role(
            self.admin, ISSUER, SUBJECT, "tenant-b", "collector-writer"
        )
        self.assertTrue(self.registry.revoke_role(
            self.admin, ISSUER, SUBJECT, "tenant-b", "collector-writer"
        ))
        self.assertTrue(self.registry.disable_principal(self.admin, ISSUER, SUBJECT))
        self.assertEqual(self.registry.resolve_grants(ISSUER, SUBJECT, TOKEN_ID), [])
        self.assertTrue(self.registry.enable_principal(self.admin, ISSUER, SUBJECT))
        self.assertEqual(
            self.registry.resolve_grants(ISSUER, SUBJECT, TOKEN_ID),
            [TenantGrant("tenant-a", frozenset({"collector-reader"}))],
        )

    def test_non_admin_cannot_change_grants_or_revoke_tokens(self):
        reader = Principal(
            principal_id="ordinary-reader",
            tenant_id="tenant-a",
            permissions=frozenset({"events:read"}),
        )
        with self.assertRaises(PermissionError):
            self.registry.grant_role(reader, ISSUER, SUBJECT, "tenant-a", "admin")
        with self.assertRaises(PermissionError):
            self.registry.revoke_token(reader, ISSUER, TOKEN_ID)

    def test_admin_cannot_grant_a_role_to_itself(self):
        subject = "admin-subject"
        principal_id = "oidc-" + hashlib.sha256(
            f"{ISSUER}\0{subject}".encode("utf-8")
        ).hexdigest()
        self_admin = Principal(
            principal_id=principal_id,
            tenant_id="tenant-a",
            permissions=frozenset({"identity:admin"}),
        )
        with self.assertRaisesRegex(PermissionError, "self-grant"):
            self.registry.grant_role(
                self_admin, ISSUER, subject, "tenant-a", "identity-admin"
            )

    def test_audit_never_persists_raw_subject_or_token_id(self):
        self.registry.grant_role(
            self.admin, ISSUER, SUBJECT, "tenant-a", "collector-reader"
        )
        self.registry.revoke_token(self.admin, ISSUER, TOKEN_ID)
        audit = self.registry.audit_entries()
        self.assertEqual([entry["action"] for entry in audit], ["grant_role", "revoke_token"])
        serialized = repr(audit)
        self.assertNotIn(SUBJECT, serialized)
        self.assertNotIn(TOKEN_ID, serialized)
        self.assertTrue(
            all(entry["actor_principal_id"] == self.admin.principal_id for entry in audit)
        )
        self.assertIsNotNone(audit[0]["target_principal_key"])
        self.assertIsNotNone(audit[1]["token_key"])

    def test_one_time_bootstrap_seeds_first_admin_and_cannot_be_replayed(self):
        token = self.registry.issue_bootstrap_token()
        with self.assertRaises(PermissionError):
            self.registry.bootstrap_admin(
                "wrong-token", ISSUER, SUBJECT, "tenant-a", "collector-admin"
            )
        self.assertTrue(
            self.registry.bootstrap_admin(
                token, ISSUER, SUBJECT, "tenant-a", "collector-admin"
            )
        )
        self.assertEqual(
            self.registry.resolve_grants(ISSUER, SUBJECT, TOKEN_ID),
            [TenantGrant("tenant-a", frozenset({"collector-admin"}))],
        )
        with self.assertRaises(PermissionError):
            self.registry.bootstrap_admin(
                token, ISSUER, "another-subject", "tenant-a", "collector-admin"
            )
        with self.assertRaises(RuntimeError):
            self.registry.issue_bootstrap_token()

    def test_registry_schema_v0_is_upgraded_to_v1(self):
        with tempfile.TemporaryDirectory() as directory:
            database = Path(directory) / "grants.sqlite3"
            first = SQLiteGrantRegistry(str(database))
            first.close()
            connection = sqlite3.connect(database)
            connection.execute("PRAGMA user_version = 0")
            connection.commit()
            connection.close()

            upgraded = SQLiteGrantRegistry(str(database))
            try:
                version = upgraded._connection.execute("PRAGMA user_version").fetchone()[0]
                self.assertEqual(version, 1)
                tables = {
                    row[0]
                    for row in upgraded._connection.execute(
                        "SELECT name FROM sqlite_master WHERE type = 'table'"
                    )
                }
                self.assertIn("bootstrap_state", tables)
            finally:
                upgraded.close()

    def test_backup_restore_preserves_grants_revocation_and_audit(self):
        with tempfile.TemporaryDirectory() as directory:
            database = Path(directory) / "grants.sqlite3"
            backup = Path(directory) / "grants.backup.sqlite3"
            restored_path = Path(directory) / "grants-restored.sqlite3"
            registry = SQLiteGrantRegistry(str(database))
            bootstrap = registry.issue_bootstrap_token()
            registry.bootstrap_admin(
                bootstrap, ISSUER, "admin-subject", "control-plane", "collector-admin"
            )
            admin_id = "oidc-" + hashlib.sha256(
                f"{ISSUER}\\0admin-subject".encode("utf-8")
            ).hexdigest()
            admin = Principal(
                principal_id=admin_id,
                tenant_id="control-plane",
                permissions=frozenset({"identity:admin"}),
            )
            registry.grant_role(
                admin, ISSUER, SUBJECT, "tenant-a", "collector-reader"
            )
            registry.revoke_token(admin, ISSUER, TOKEN_ID)
            registry.backup_to(backup)
            restored = SQLiteGrantRegistry.restore_from(backup, restored_path)
            try:
                self.assertEqual(
                    restored.resolve_grants(ISSUER, SUBJECT, TOKEN_ID), []
                )
                self.assertEqual(
                    restored.resolve_grants(ISSUER, SUBJECT, "another-token"),
                    [TenantGrant("tenant-a", frozenset({"collector-reader"}))],
                )
                self.assertEqual(
                    [item["action"] for item in restored.audit_entries()],
                    ["bootstrap_token_issued", "bootstrap_admin", "grant_role", "revoke_token"],
                )
                integrity = sqlite3.connect(backup).execute(
                    "PRAGMA integrity_check"
                ).fetchone()[0]
                self.assertEqual(integrity, "ok")
            finally:
                restored.close()
                registry.close()

    def test_grant_registry_backup_and_restore_refuse_overwrite(self):
        with tempfile.TemporaryDirectory() as directory:
            backup = Path(directory) / "grants.backup.sqlite3"
            existing = Path(directory) / "existing.sqlite3"
            existing.write_text("preserve", encoding="utf-8")
            with self.assertRaises(FileExistsError):
                self.registry.backup_to(existing)
            self.assertEqual(existing.read_text(encoding="utf-8"), "preserve")

            self.registry.backup_to(backup)
            with self.assertRaises(FileExistsError):
                SQLiteGrantRegistry.restore_from(backup, existing)
            self.assertEqual(existing.read_text(encoding="utf-8"), "preserve")

    def test_identity_admin_is_distinct_from_event_permissions(self):
        event_reader = Principal(
            principal_id="event-reader",
            tenant_id="tenant-a",
            permissions=frozenset({"events:read", "events:ingest"}),
        )
        with self.assertRaises(PermissionError):
            self.registry.disable_principal(event_reader, ISSUER, SUBJECT)


if __name__ == "__main__":
    unittest.main()
