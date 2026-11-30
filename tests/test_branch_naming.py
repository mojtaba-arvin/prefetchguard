"""Tests for the canonical branch naming contract."""
from __future__ import annotations

import subprocess
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))

from validate_branch_name import validate_branch_name  # noqa: E402


class BranchNamingTests(unittest.TestCase):
    def test_main_is_the_only_non_task_branch(self) -> None:
        self.assertTrue(validate_branch_name("main"))

    def test_every_allowed_type_is_accepted(self) -> None:
        prefixes = (
            "feat",
            "fix",
            "test",
            "docs",
            "refactor",
            "perf",
            "ci",
            "build",
            "chore",
            "audit",
            "quality",
        )
        for prefix in prefixes:
            with self.subTest(prefix=prefix):
                self.assertTrue(
                    validate_branch_name(f"{prefix}/issue-123-add-request-prefetch")
                )

    def test_missing_issue_or_slug_is_rejected(self) -> None:
        for name in (
            "feat/add-request-prefetch",
            "feat/issue-add-request-prefetch",
            "feat/issue-123",
            "feat/issue-123-",
        ):
            with self.subTest(name=name):
                self.assertFalse(validate_branch_name(name))

    def test_unsupported_and_legacy_prefixes_are_rejected(self) -> None:
        for prefix in (
            "feature",
            "agent",
            "release",
            "hotfix",
            "work",
            "dependabot",
        ):
            with self.subTest(prefix=prefix):
                self.assertFalse(
                    validate_branch_name(f"{prefix}/issue-123-add-request-prefetch")
                )

    def test_uppercase_underscores_spaces_and_bad_separators_are_rejected(self) -> None:
        for name in (
            "Feat/issue-123-add-request",
            "feat/issue-123-Add-request",
            "feat/issue-123-add_request",
            "feat/issue-123-add request",
            "feat/issue-123--add-request",
            "feat/issue-123-add-request-",
            "feat/issue-123--",
        ):
            with self.subTest(name=name):
                self.assertFalse(validate_branch_name(name))

    def test_extra_segments_and_newlines_are_rejected(self) -> None:
        for name in (
            "feat/issue-123-add-request/extra",
            "feat/issue-123-add-request\n",
            "main\n",
            "feat/issue-123-add-request\nfix/issue-124-other",
        ):
            with self.subTest(name=repr(name)):
                self.assertFalse(validate_branch_name(name))

    def test_empty_and_non_string_values_are_rejected(self) -> None:
        self.assertFalse(validate_branch_name(""))
        self.assertFalse(validate_branch_name(None))  # type: ignore[arg-type]

    def test_cli_exit_codes_and_diagnostics(self) -> None:
        script = ROOT / "scripts" / "validate_branch_name.py"
        valid = subprocess.run(
            [
                sys.executable,
                str(script),
                "--branch",
                "fix/issue-124-handle-empty-cache",
            ],
            text=True,
            capture_output=True,
            check=False,
        )
        self.assertEqual(valid.returncode, 0)
        self.assertIn("valid branch name", valid.stdout)

        invalid = subprocess.run(
            [
                sys.executable,
                str(script),
                "--branch",
                "agent/issue-124-do-work",
            ],
            text=True,
            capture_output=True,
            check=False,
        )
        self.assertEqual(invalid.returncode, 1)
        self.assertIn("invalid branch name", invalid.stderr)


if __name__ == "__main__":
    unittest.main()
