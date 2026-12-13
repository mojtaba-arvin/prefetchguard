"""Contract tests for the standalone published-PyPI installation workflow."""

import unittest
from pathlib import Path

REPOSITORY_ROOT = Path(__file__).resolve().parents[2]
WORKFLOW = REPOSITORY_ROOT / ".github" / "workflows" / "verify-pypi-install.yml"


class PublishedPyPIInstallWorkflowTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.workflow = WORKFLOW.read_text(encoding="utf-8")

    def test_verification_uses_protected_main_and_exact_release_tag_source(self):
        self.assertIn("workflow_dispatch:", self.workflow)
        self.assertIn("GITHUB_REF_PROTECTED", self.workflow)
        self.assertIn('"git", "-C", ".release-source", "rev-parse", "HEAD"', self.workflow)
        self.assertIn("Release tag and source checkout do not match.", self.workflow)
        self.assertIn("release/versions.json", self.workflow)

    def test_verification_installs_all_three_public_pypi_requirements(self):
        self.assertIn('prefetchguard-core==$PACKAGE_VERSION', self.workflow)
        self.assertIn('prefetchguard-policy==$PACKAGE_VERSION', self.workflow)
        self.assertIn('prefetchguard-policy[core]==$PACKAGE_VERSION', self.workflow)
        self.assertIn("prefetchguard_core.__version__", self.workflow)
        self.assertIn("prefetchguard_policy.__version__", self.workflow)

    def test_simple_index_propagation_is_retried_without_republishing(self):
        self.assertIn("for attempt in $(seq 1 36)", self.workflow)
        self.assertIn("sleep 5", self.workflow)
        self.assertNotIn("pypa/gh-action-pypi-publish", self.workflow)


if __name__ == "__main__":
    unittest.main()
