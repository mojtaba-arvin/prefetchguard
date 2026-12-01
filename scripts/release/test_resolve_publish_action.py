"""Tests for fail-closed, idempotent release publication decisions."""

from __future__ import annotations

import subprocess
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from resolve_publish_action import resolve_publish_action  # noqa: E402


class ResolvePublishActionTests(unittest.TestCase):
    def test_creates_when_tag_and_release_are_absent(self) -> None:
        self.assertEqual(
            resolve_publish_action(
                current_sha="abc123",
                tag_exists=False,
                tag_sha="",
                release_exists=False,
            ),
            "create",
        )

    def test_uploads_when_existing_tag_and_release_match_current_commit(self) -> None:
        self.assertEqual(
            resolve_publish_action(
                current_sha="abc123",
                tag_exists=True,
                tag_sha="abc123",
                release_exists=True,
            ),
            "upload",
        )

    def test_creates_release_object_when_matching_tag_exists_without_release(self) -> None:
        self.assertEqual(
            resolve_publish_action(
                current_sha="abc123",
                tag_exists=True,
                tag_sha="abc123",
                release_exists=False,
            ),
            "create",
        )

    def test_rejects_tag_that_points_to_another_commit(self) -> None:
        with self.assertRaisesRegex(ValueError, "different commit"):
            resolve_publish_action(
                current_sha="abc123",
                tag_exists=True,
                tag_sha="def456",
                release_exists=True,
            )

    def test_rejects_release_without_remote_tag(self) -> None:
        with self.assertRaisesRegex(ValueError, "release exists"):
            resolve_publish_action(
                current_sha="abc123",
                tag_exists=False,
                tag_sha="",
                release_exists=True,
            )

    def test_rejects_unresolved_existing_tag(self) -> None:
        with self.assertRaisesRegex(ValueError, "could not be resolved"):
            resolve_publish_action(
                current_sha="abc123",
                tag_exists=True,
                tag_sha="",
                release_exists=False,
            )

    def test_rejects_tag_sha_when_tag_is_absent(self) -> None:
        with self.assertRaisesRegex(ValueError, "although the remote tag does not exist"):
            resolve_publish_action(
                current_sha="abc123",
                tag_exists=False,
                tag_sha="def456",
                release_exists=False,
            )

    def test_cli_prints_action_for_matching_existing_release(self) -> None:
        script = Path(__file__).with_name("resolve_publish_action.py")
        result = subprocess.run(
            [
                sys.executable,
                str(script),
                "--current-sha",
                "abc123",
                "--tag-exists",
                "true",
                "--tag-sha",
                "abc123",
                "--release-exists",
                "true",
            ],
            text=True,
            capture_output=True,
            check=False,
        )
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(result.stdout.strip(), "upload")


if __name__ == "__main__":
    unittest.main()
