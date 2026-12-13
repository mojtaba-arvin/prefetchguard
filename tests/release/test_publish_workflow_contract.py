import unittest
from pathlib import Path

REPOSITORY_ROOT = Path(__file__).resolve().parents[2]
WORKFLOW = REPOSITORY_ROOT / ".github" / "workflows" / "publish-python.yml"


class PublishWorkflowContractTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.workflow = WORKFLOW.read_text(encoding="utf-8")

    def test_build_uses_exact_release_tag_source_and_main_workflow_sha(self):
        self.assertEqual(
            self.workflow.count("name: Check out exact release source"),
            3,
        )
        self.assertIn(
            "ref: ${{ github.event.release.tag_name || inputs.release_tag }}",
            self.workflow,
        )
        self.assertEqual(
            self.workflow.count("ref: ${{ needs.build.outputs.source_sha }}"),
            2,
        )
        self.assertIn("validate_exact_sha(tag_sha, source_sha)", self.workflow)
        self.assertIn('Path(".release-source/release/versions.json")', self.workflow)
        self.assertIn(".release-source/packages/python/prefetchguard_core", self.workflow)
        self.assertIn(".release-source/packages/python/prefetchguard_policy", self.workflow)
        self.assertIn('output.write(f"source_sha={source_sha}\\n")', self.workflow)
        self.assertIn('output.write(f"workflow_sha={workflow_sha}\\n")', self.workflow)

    def test_publish_jobs_verify_both_workflow_and_source_checkouts(self):
        source_check = 'test "$(git -C .release-source rev-parse HEAD)" = "$SOURCE_SHA"'
        self.assertEqual(self.workflow.count(source_check), 2)
        self.assertIn("WORKFLOW_SHA: ${{ needs.build.outputs.workflow_sha }}", self.workflow)

    def test_each_pypi_project_uses_its_matching_trusted_publisher_environment(self):
        self.assertIn("  publish:\n", self.workflow)
        self.assertIn("      name: pypi\n", self.workflow)
        self.assertIn("  publish-policy:\n", self.workflow)
        self.assertIn("      name: pypi-policy\n", self.workflow)
        self.assertIn('get_json(f"{base}/pypi-policy")', self.workflow)
        self.assertIn('get_json(f"{base}/pypi-policy/deployment-branch-policies")', self.workflow)
        self.assertIn("Publish prefetchguard-core", self.workflow)
        self.assertIn("Publish prefetchguard-policy", self.workflow)

    def test_publication_has_no_independent_human_approval_gate(self):
        self.assertNotIn("  approve:\n", self.workflow)
        self.assertNotIn("release-approval", self.workflow)
        self.assertIn("needs: build", self.workflow)
        self.assertNotIn("needs: [build, approve]", self.workflow)

    def test_clean_install_retries_pypi_simple_index_propagation(self):
        self.assertEqual(self.workflow.count("for attempt in $(seq 1 24)"), 3)
        self.assertEqual(self.workflow.count("sleep 5"), 3)
        self.assertEqual(
            self.workflow.count("PyPI Simple index did not expose"),
            2,
        )

    def test_release_source_is_not_replaced_by_main_or_unpinned_tooling(self):
        self.assertNotIn("git diff --name-only", self.workflow)
        self.assertNotIn(".release-guard", self.workflow)


if __name__ == "__main__":
    unittest.main()
