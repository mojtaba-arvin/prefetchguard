from __future__ import annotations

import sqlite3
import tempfile
import unittest
from pathlib import Path

from scripts.compose.backup import compose_command, publish_without_overwrite, verify_backup


class BackupCommandTests(unittest.TestCase):
    def test_compose_command_keeps_explicit_env_and_compose_paths(self) -> None:
        command = compose_command(Path("compose.yaml"), Path(".env"), "ps")
        self.assertEqual(
            command,
            ["docker", "compose", "--env-file", ".env", "-f", "compose.yaml", "ps"],
        )

    def test_verify_backup_returns_integrity_and_digest(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            backup = Path(directory) / "backup.sqlite3"
            connection = sqlite3.connect(backup)
            connection.execute("CREATE TABLE sample (value TEXT NOT NULL)")
            connection.execute("INSERT INTO sample VALUES ('verified')")
            connection.commit()
            connection.close()

            report = verify_backup(backup)

            self.assertEqual(report["integrity"], "ok")
            self.assertEqual(len(report["sha256"]), 64)
            self.assertGreater(report["size_bytes"], 0)
            self.assertGreater(report["page_count"], 0)

    def test_corrupt_file_is_not_accepted(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            backup = Path(directory) / "corrupt.sqlite3"
            backup.write_bytes(b"not a sqlite database")
            with self.assertRaises(sqlite3.DatabaseError):
                verify_backup(backup)

    def test_publish_is_atomic_and_never_overwrites(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            temporary = Path(directory) / "backup.tmp"
            destination = Path(directory) / "backup.sqlite3"
            temporary.write_bytes(b"verified")
            publish_without_overwrite(temporary, destination)
            self.assertEqual(destination.read_bytes(), b"verified")
            self.assertFalse(temporary.exists())

            replacement = Path(directory) / "replacement.tmp"
            replacement.write_bytes(b"unverified")
            with self.assertRaises(FileExistsError):
                publish_without_overwrite(replacement, destination)
            self.assertEqual(destination.read_bytes(), b"verified")
            self.assertTrue(replacement.exists())


if __name__ == "__main__":
    unittest.main()
