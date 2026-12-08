from __future__ import annotations

import json
import sqlite3
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import Mock, patch

from scripts.compose.restore import REMOTE_RESTORE, compose_command, restore_backup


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
    def test_success_stops_restores_and_restarts_collector(self, run: Mock) -> None:
        with tempfile.TemporaryDirectory() as directory:
            backup, compose_file, env_file = self.make_inputs(directory)
            run.side_effect = [
                subprocess.CompletedProcess([], 0, stdout="collector\n", stderr=""),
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
            self.assertEqual(run.call_count, 4)
            self.assertEqual(
                run.call_args_list[0].args[0][-5:],
                ["ps", "--status", "running", "--services", "collector"],
            )
            self.assertEqual(run.call_args_list[1].args[0][-2:], ["stop", "collector"])
            restore_command = run.call_args_list[2].args[0]
            self.assertIn("--no-deps", restore_command)
            expected_mount = f"{backup.resolve()}:/tmp/prefetchguard-restore.sqlite3:ro"
            self.assertIn(expected_mount, restore_command)
            self.assertEqual(run.call_args_list[3].args[0][-2:], ["start", "collector"])

    @patch("scripts.compose.restore.subprocess.run")
    def test_failed_restore_still_attempts_to_restart_collector(
        self, run: unittest.mock.Mock
    ) -> None:
        with tempfile.TemporaryDirectory() as directory:
            backup, compose_file, env_file = self.make_inputs(directory)
            run.side_effect = [
                subprocess.CompletedProcess([], 0, stdout="collector\n", stderr=""),
                subprocess.CompletedProcess([], 0),
                subprocess.CalledProcessError(1, ["docker", "compose", "run"]),
                subprocess.CompletedProcess([], 0),
            ]

            with self.assertRaises(subprocess.CalledProcessError):
                restore_backup(backup, compose_file, env_file)

            self.assertEqual(run.call_count, 4)
            self.assertEqual(run.call_args_list[-1].args[0][-2:], ["start", "collector"])

    @patch("scripts.compose.restore.subprocess.run")
    def test_restore_keeps_previously_stopped_collector_stopped(self, run: Mock) -> None:
        with tempfile.TemporaryDirectory() as directory:
            backup, compose_file, env_file = self.make_inputs(directory)
            run.side_effect = [
                subprocess.CompletedProcess([], 0, stdout="", stderr=""),
                subprocess.CompletedProcess([], 0),
                subprocess.CompletedProcess(
                    [],
                    0,
                    stdout=json.dumps({"status": "restored", "integrity": "ok"}),
                    stderr="",
                ),
            ]

            report = restore_backup(backup, compose_file, env_file)

            self.assertEqual(report["status"], "restored")
            self.assertEqual(run.call_count, 3)
            self.assertEqual(
                run.call_args_list[0].args[0][-5:],
                ["ps", "--status", "running", "--services", "collector"],
            )
            self.assertEqual(run.call_args_list[1].args[0][-2:], ["stop", "collector"])
            self.assertNotIn("start", run.call_args_list[-1].args[0])

    @patch("scripts.compose.restore.subprocess.run")
    def test_restore_fails_before_stopping_when_collector_state_is_unknown(
        self, run: Mock
    ) -> None:
        with tempfile.TemporaryDirectory() as directory:
            backup, compose_file, env_file = self.make_inputs(directory)
            run.side_effect = subprocess.CalledProcessError(
                1, ["docker", "compose", "ps"]
            )

            with self.assertRaises(subprocess.CalledProcessError):
                restore_backup(backup, compose_file, env_file)

            run.assert_called_once()
            self.assertEqual(
                run.call_args.args[0][-5:],
                ["ps", "--status", "running", "--services", "collector"],
            )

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

    def test_restore_container_script_preserves_previous_database_snapshot(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            backup = root / "backup.sqlite3"
            connection = sqlite3.connect(backup)
            connection.execute("CREATE TABLE sample (value TEXT NOT NULL)")
            connection.execute("INSERT INTO sample VALUES ('new data')")
            connection.commit()
            connection.close()

            database = root / "events.sqlite3"
            connection = sqlite3.connect(database)
            connection.execute("CREATE TABLE sample (value TEXT NOT NULL)")
            connection.execute("INSERT INTO sample VALUES ('old data')")
            connection.commit()
            connection.close()

            result = subprocess.run(
                [sys.executable, "-c", REMOTE_RESTORE, str(backup), "test-token", str(database)],
                check=True,
                capture_output=True,
                text=True,
            )
            report = json.loads(result.stdout)
            self.assertEqual(report["status"], "restored")
            self.assertEqual(report["integrity"], "ok")
            rollback = Path(report["rollback_snapshot"])
            self.assertTrue(rollback.is_file())
            self.assertEqual(report["rollback_snapshot_integrity"], "ok")

            restored = sqlite3.connect(database)
            self.assertEqual(restored.execute("SELECT value FROM sample").fetchone()[0], "new data")
            restored.close()
            previous = sqlite3.connect(rollback)
            self.assertEqual(previous.execute("SELECT value FROM sample").fetchone()[0], "old data")
            previous.close()

    def test_restore_container_script_rejects_corrupt_input_without_replacing_database(
        self,
    ) -> None:
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            backup = root / "corrupt.sqlite3"
            backup.write_bytes(b"not sqlite")
            database = root / "events.sqlite3"
            connection = sqlite3.connect(database)
            connection.execute("CREATE TABLE sample (value TEXT NOT NULL)")
            connection.execute("INSERT INTO sample VALUES ('keep me')")
            connection.commit()
            connection.close()

            result = subprocess.run(
                [sys.executable, "-c", REMOTE_RESTORE, str(backup), "test-token", str(database)],
                capture_output=True,
                text=True,
            )
            self.assertNotEqual(result.returncode, 0)
            restored = sqlite3.connect(database)
            self.assertEqual(restored.execute("SELECT value FROM sample").fetchone()[0], "keep me")
            restored.close()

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
