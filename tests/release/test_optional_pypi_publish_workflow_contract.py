"""Contract tests for the protected optional PyPI publication workflow."""

import os

import unittest


REPOSITORY_ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
WORKFLOW = os.path.join(REPOSITORY_ROOT, ".github", "workflows", "publish-optional-python.yml")
PUBLISH_HELPER = os.path.join(REPOSITORY_ROOT, "scripts", "release", "optional_pypi_publish.py")


class OptionalPyPIPublishWorkflowContractTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        with open(WORKFLOW, encoding="utf-8") as workflow:
            cls.workflow = workflow.read()
        with open(PUBLISH_HELPER, encoding="utf-8") as helper:
            cls.helper = helper.read()

    def test_publication_is_manual_and_requires_an_existing_release_tag(self):
        self.assertIn("workflow_dispatch:", self.workflow)
        self.assertIn("release_tag:", self.workflow)
        self.assertIn("required: true", self.workflow)
        self.assertNotIn("\n  push:", self.workflow)
        self.assertNotIn("\n  release:", self.workflow)
        self.assertIn("ref: ${{ inputs.release_tag }}", self.workflow)
        self.assertIn("ref_protected", self.workflow)
        self.assertIn("releaseStatus", self.workflow)
        self.assertIn("releases/tags/", self.workflow)

    def test_build_qualifies_from_the_immutable_tag_source(self):
        self.assertIn("path: .release-source", self.workflow)
        self.assertIn(
            "qualify_optional_python_distributions.py --root .release-source",
            self.workflow,
        )
        self.assertIn("PREFETCHGUARD_SOURCE_SHA:", self.workflow)
        self.assertIn("validate_project_manifests", self.workflow)
        self.assertIn("optional-python-distributions", self.workflow)

    def test_all_eight_packages_have_a_protected_pypi_publication_path(self):
        packages = (
            "prefetchguard-provenance",
            "prefetchguard-privacy",
            "prefetchguard-langchain",
            "prefetchguard-otel",
            "prefetchguard-metrics",
            "prefetchguard-audit",
            "prefetchguard-alerts",
            "prefetchguard-langflow",
        )
        for package in packages:
            with self.subTest(package=package):
                self.assertIn(package, self.workflow)
        self.assertIn("publish-optional:", self.workflow)
        self.assertIn("publish-langflow:", self.workflow)
        self.assertIn("needs:\n      - build\n      - publish-optional", self.workflow)

    def test_every_publisher_uses_oidc_and_the_existing_pypi_environment(self):
        self.assertEqual(self.workflow.count("id-token: write"), 2)
        self.assertEqual(self.workflow.count("name: pypi"), 2)
        self.assertEqual(self.workflow.count("pypa/gh-action-pypi-publish@release/v1"), 2)
        self.assertNotIn("PYPI_API_TOKEN", self.workflow)
        self.assertNotIn("password:", self.workflow)
        self.assertIn("python_publish_guard.verify_environment", self.helper)

    def test_publication_is_idempotent_and_requires_exact_hash_readback(self):
        self.assertIn("should_publish", self.helper)
        self.assertIn("verify_published_hashes", self.helper)
        self.assertIn("expected_artifact_hashes", self.helper)
        self.assertIn("publish=", self.helper)
        self.assertIn("PyPI did not expose", self.helper)
        self.assertIn("def run_with_retries", self.helper)
        self.assertIn("time.sleep(5)", self.helper)

    def test_public_index_installation_checks_extras_imports_cli_and_dependencies(self):
        self.assertIn("pip", self.helper)
        self.assertIn("arguments.extra", self.helper)
        self.assertIn("import {arguments.module}", self.helper)
        self.assertIn("prefetchguard-audit", self.helper)
        self.assertIn('"check"', self.helper)


if __name__ == "__main__":
    unittest.main()
