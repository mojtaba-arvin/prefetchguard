from __future__ import annotations

import json
import sqlite3
import subprocess
import tempfile
import unittest
from pathlib import Path
from unittest.mock import call, patch

from scripts.compose.restore import compose_command, restore_backup


class ComposeRestoreTests(unittest.TestCase):
    def make_inputs(self, directory: str) -> tuple[Path, Path, Path]:
        root = Path(directory)
        backup = root / "backup.sqlite3"
        connection = sqlite3.connect(backup)
        connection.execute("CREATE TABLE sample (value TEXT NOT NULL)")
        connection.execute("INSERT INTO sample VALUES ('restore fixture')")
        connection.commit()
        connection.close()
        compose_file = root / "compose.yaml"
        compose_file.write_text("services: {}\n", encoding="utf-8")
        env_file = root / ".env"
        env_file.write_text("PREFETCHGUARD_API_TOKEN=test-only\n", encoding="utf-8")
        return backup, compose_file, env_file

    def test_compose_command_preserves_explicit_paths(self) -> None:
        command = compose_command(Path("compose.yaml"), Path(".env"), "stop", "collector")
        self.assertEqual(
            command,
            ["docker", "compose", "--env-file", ".env", "-f", "compose.yaml", "stop", "collector"],
        )

    @patch("scripts.compose.restore.subprocess.run")
    def test_success_stops_restores_and_restarts_collector(self, run: unittest.mock.Mock) -> None:
        with tempfile.TemporaryDirectory() as directory:
            backup, compose_file, env_file = self.make_inputs(directory)
            run.side_effect = [
                subprocess.CompletedProcess([], 0),
                subprocess.CompletedProcess(
                    [],
                    0,
                    stdout=json.dumps(
                        {
                            "status": "restored",
                            "integrity": "ok",
                            "rollback_snapshot": "/data/events.sqlite3.pre-restore-token.sqlite3",
                            "rollback_snapshot_integrity": "ok",
                        }
                    ),
                    stderr="",
                ),
                subprocess.CompletedProcess([], 0),
            ]

            report = restore_backup(backup, compose_file, env_file)

            self.assertEqual(report["status"], "restored")
            self.assertEqual(report["integrity"], "ok")
            self.assertEqual(len(report["input_sha256"]), 64)
            self.assertIn("pre-restore-token", report["rollback_snapshot"])
            self.assertEqual(run.call_count, 3)
            self.assertEqual(run.call_args_list[0].args[0][-2:], ["stop", "collector"])
            restore_command = run.call_args_list[1].args[0]
            self.assertIn("--no-deps", restore_command)
            self.assertIn(f"{backup.resolve()}:/tmp/prefetchguard-restore.sqlite3:ro", restore_command)
            self.assertEqual(run.call_args_list[2].args[0][-2:], ["start", "collector"])

    @patch("scripts.compose.restore.subprocess.run")
    def test_failed_restore_still_attempts_to_restart_collector(
        self, run: unittest.mock.Mock
    ) -> None:
        with tempfile.TemporaryDirectory() as directory:
            backup, compose_file, env_file = self.make_inputs(directory)
            run.side_effect = [
                subprocess.CompletedProcess([], 0),
                subprocess.CalledProcessError(1, ["docker", "compose", "run"]),
                subprocess.CompletedProcess([], 0),
            ]

            with self.assertRaises(subprocess.CalledProcessError):
                restore_backup(backup, compose_file, env_file)

            self.assertEqual(run.call_count, 3)
            self.assertEqual(run.call_args_list[-1].args[0][-2:], ["start", "collector"])

    @patch("scripts.compose.restore.subprocess.run")
    def test_corrupt_backup_is_rejected_before_collector_stops(
        self, run: unittest.mock.Mock
    ) -> None:
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            backup = root / "corrupt.sqlite3"
            backup.write_bytes(b"not sqlite")
            compose_file = root / "compose.yaml"
            compose_file.write_text("services: {}\n", encoding="utf-8")
            env_file = root / ".env"
            env_file.write_text("PREFETCHGUARD_API_TOKEN=test-only\n", encoding="utf-8")

            with self.assertRaises(sqlite3.DatabaseError):
                restore_backup(backup, compose_file, env_file)

            run.assert_not_called()

    @patch("scripts.compose.restore.subprocess.run")
    def test_missing_compose_configuration_fails_before_collector_stops(
        self, run: unittest.mock.Mock
    ) -> None:
        with tempfile.TemporaryDirectory() as directory:
            backup, _, env_file = self.make_inputs(directory)
            with self.assertRaises(FileNotFoundError):
                restore_backup(backup, Path(directory) / "missing.yaml", env_file)
            run.assert_not_called()


if __name__ == "__main__":
    unittest.main()
