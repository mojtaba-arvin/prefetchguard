"""Tests for protected, one-time grant-registry bootstrap tooling."""

import os
import stat
import tempfile
import unittest
from pathlib import Path

from prefetchguard_collector import SQLiteGrantRegistry
from prefetchguard_collector.admin import (
    bootstrap_admin_from_file,
    issue_bootstrap_token,
)

ISSUER = "https://identity.example.test"
SUBJECT = "first-admin"
TENANT = "control-plane"
ROLE = "collector-admin"


class AdminBootstrapCliTests(unittest.TestCase):
    def test_bootstrap_token_is_written_owner_only_and_consumed_once(self):
        with tempfile.TemporaryDirectory() as directory:
            database = str(Path(directory) / "grants.sqlite3")
            token_file = Path(directory) / "bootstrap.token"
            issue_bootstrap_token(database, token_file)

            self.assertTrue(token_file.is_file())
            if os.name == "posix":
                self.assertEqual(stat.S_IMODE(token_file.stat().st_mode), 0o600)

            self.assertTrue(
                bootstrap_admin_from_file(
                    database,
                    token_file,
                    issuer=ISSUER,
                    subject=SUBJECT,
                    tenant_id=TENANT,
                    role=ROLE,
                )
            )
            self.assertFalse(token_file.exists())

            registry = SQLiteGrantRegistry(database)
            try:
                grants = registry.resolve_grants(ISSUER, SUBJECT, "unused-token")
                self.assertEqual(len(grants), 1)
                self.assertEqual(grants[0].tenant_id, TENANT)
                self.assertEqual(grants[0].roles, frozenset({ROLE}))
                with self.assertRaises(RuntimeError):
                    registry.issue_bootstrap_token()
            finally:
                registry.close()

    def test_existing_token_file_is_never_overwritten(self):
        with tempfile.TemporaryDirectory() as directory:
            database = str(Path(directory) / "grants.sqlite3")
            token_file = Path(directory) / "bootstrap.token"
            token_file.write_text("preserve", encoding="utf-8")
            with self.assertRaises(FileExistsError):
                issue_bootstrap_token(database, token_file)
            self.assertEqual(token_file.read_text(encoding="utf-8"), "preserve")

    def test_insecure_token_file_permissions_are_rejected(self):
        if os.name != "posix":
            self.skipTest("POSIX permission bits are not portable")
        with tempfile.TemporaryDirectory() as directory:
            database = str(Path(directory) / "grants.sqlite3")
            token_file = Path(directory) / "bootstrap.token"
            issue_bootstrap_token(database, token_file)
            token_file.chmod(0o644)
            with self.assertRaises(PermissionError):
                bootstrap_admin_from_file(
                    database,
                    token_file,
                    issuer=ISSUER,
                    subject=SUBJECT,
                    tenant_id=TENANT,
                    role=ROLE,
                )
            self.assertTrue(token_file.exists())
            token_file.chmod(0o600)
            self.assertTrue(
                bootstrap_admin_from_file(
                    database,
                    token_file,
                    issuer=ISSUER,
                    subject=SUBJECT,
                    tenant_id=TENANT,
                    role=ROLE,
                )
            )

    def test_wrong_token_is_not_consumed_or_deleted(self):
        with tempfile.TemporaryDirectory() as directory:
            database = str(Path(directory) / "grants.sqlite3")
            token_file = Path(directory) / "bootstrap.token"
            issue_bootstrap_token(database, token_file)
            token_file.write_text("wrong-token\n", encoding="utf-8")
            if os.name == "posix":
                token_file.chmod(0o600)
            with self.assertRaises(PermissionError):
                bootstrap_admin_from_file(
                    database,
                    token_file,
                    issuer=ISSUER,
                    subject=SUBJECT,
                    tenant_id=TENANT,
                    role=ROLE,
                )
            self.assertTrue(token_file.exists())


if __name__ == "__main__":
    unittest.main()
