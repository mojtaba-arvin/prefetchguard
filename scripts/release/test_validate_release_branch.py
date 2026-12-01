"""Tests for canonical release branch/version alignment."""

from __future__ import annotations

import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from validate_release_branch import (  # noqa: E402
    release_version_slug,
    validate_release_branch,
)


class ReleaseBranchTests(unittest.TestCase):
    def test_normalizes_stable_and_prerelease_versions(self) -> None:
        self.assertEqual(release_version_slug("1.2.3"), "1-2-3")
        self.assertEqual(release_version_slug("1.0.0-rc.1"), "1-0-0-rc-1")

    def test_accepts_canonical_stable_release_branch(self) -> None:
        self.assertTrue(validate_release_branch("build/issue-149-release-v1-0-0", "1.0.0"))

    def test_accepts_canonical_prerelease_branch(self) -> None:
        self.assertTrue(
            validate_release_branch("build/issue-150-release-v1-0-0-rc-1", "1.0.0-rc.1")
        )

    def test_rejects_mismatched_version_slug(self) -> None:
        self.assertFalse(validate_release_branch("build/issue-149-release-v1-0-1", "1.0.0"))

    def test_rejects_branch_names_that_violate_canonical_contract(self) -> None:
        for branch in (
            "release/issue-149-release-v1-0-0",
            "build/issue-149-release-v1.0.0",
            "build/issue-149-release-v1-0",
            "build/issue-149-Release-v1-0-0",
            "build/issue-release-v1-0-0",
        ):
            with self.subTest(branch=branch):
                self.assertFalse(validate_release_branch(branch, "1.0.0"))

    def test_cli_reads_package_version_from_release_metadata(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            release = root / "release"
            release.mkdir()
            (release / "versions.json").write_text(
                json.dumps({"packageVersion": "1.0.0"}),
                encoding="utf-8",
            )
            script = Path(__file__).with_name("validate_release_branch.py")
            valid = subprocess.run(
                [
                    sys.executable,
                    str(script),
                    "--branch",
                    "build/issue-149-release-v1-0-0",
                    "--root",
                    str(root),
                ],
                text=True,
                capture_output=True,
                check=False,
            )
            self.assertEqual(valid.returncode, 0, valid.stderr)
            invalid = subprocess.run(
                [
                    sys.executable,
                    str(script),
                    "--branch",
                    "build/issue-149-release-v1.0.0",
                    "--root",
                    str(root),
                ],
                text=True,
                capture_output=True,
                check=False,
            )
            self.assertEqual(invalid.returncode, 1)
            self.assertIn("invalid release branch", invalid.stderr)


if __name__ == "__main__":
    unittest.main()
