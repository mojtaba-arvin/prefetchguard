"""Contract tests for path-selective P0 Python distribution qualification."""

from __future__ import annotations

import unittest
from pathlib import Path

REPOSITORY_ROOT = Path(__file__).resolve().parents[2]
WORKFLOW = REPOSITORY_ROOT / ".github" / "workflows" / "python-distributions.yml"


class PythonDistributionsWorkflowContractTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.workflow = WORKFLOW.read_text(encoding="utf-8")

    def test_pull_request_and_push_paths_cover_the_same_release_inputs(self) -> None:
        self.assertEqual(self.workflow.count('      - "packages/python/prefetchguard_core/**"'), 2)
        self.assertEqual(
            self.workflow.count('      - "packages/python/prefetchguard_policy/**"'), 2
        )
        for path in (
            "scripts/release/python_publish_guard.py",
            "tests/release/test_python_publish_guard.py",
            "scripts/release/verify_existing_pypi_publication.py",
            "tests/release/test_verify_existing_pypi_publication.py",
            "tests/release/test_publish_workflow_contract.py",
            "tests/release/test_python_distributions_workflow_contract.py",
        ):
            self.assertEqual(self.workflow.count(f'      - "{path}"'), 2, path)
        self.assertEqual(self.workflow.count('      - "scripts/classify_ci_changes.py"'), 2)
        self.assertEqual(self.workflow.count('      - "tests/test_ci_change_classifier.py"'), 2)

    def test_generic_docs_do_not_trigger_distribution_workflow(self) -> None:
        self.assertNotIn("docs/architecture/architecture-decisions.md", self.workflow)
        self.assertNotIn("docs/release/readiness.md", self.workflow)
        self.assertIn(
            "docs/architecture/adr/adr-012-pypi-python-distribution.md",
            self.workflow,
        )
        self.assertIn(
            "docs/architecture/adr/adr-013-pypi-release-authorization.md",
            self.workflow,
        )

    def test_outdated_pull_request_runs_are_cancelled(self) -> None:
        self.assertIn("cancel-in-progress: true", self.workflow)
        self.assertIn(
            "group: python-distribution-${{ github.event.pull_request.number || github.ref }}",
            self.workflow,
        )

    def test_classifier_uses_exact_event_shas_and_full_history(self) -> None:
        self.assertIn("fetch-depth: 0", self.workflow)
        self.assertIn(
            "github.event.pull_request.base.sha || github.event.before",
            self.workflow,
        )
        self.assertIn(
            "github.event.pull_request.head.sha || github.sha",
            self.workflow,
        )
        self.assertIn("python scripts/classify_ci_changes.py", self.workflow)

    def test_adversarial_guard_always_checks_classifier_output(self) -> None:
        self.assertIn("adversarial-release-guard:", self.workflow)
        self.assertIn("needs: [classify-changes]", self.workflow)
        self.assertIn("PYTHON_DISTRIBUTION_SELECTED", self.workflow)
        self.assertIn('!= "true"', self.workflow)
        self.assertIn('!= "false"', self.workflow)

    def test_python_matrix_runs_only_for_selected_distribution_changes(self) -> None:
        self.assertIn("qualify:", self.workflow)
        self.assertIn("needs: [classify-changes]", self.workflow)
        self.assertIn(
            "if: needs.classify-changes.outputs.python_distribution == 'true'",
            self.workflow,
        )
        self.assertIn('python-version: ["3.10", "3.11", "3.12", "3.13"]', self.workflow)


if __name__ == "__main__":
    unittest.main()
