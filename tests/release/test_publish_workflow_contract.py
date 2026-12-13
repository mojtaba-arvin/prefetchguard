from pathlib import Path
import unittest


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
        self.assertIn('validate_exact_sha(tag_sha, source_sha)', self.workflow)
        self.assertIn('Path(".release-source/release/versions.json")', self.workflow)
        self.assertIn('.release-source/packages/python/prefetchguard_core', self.workflow)
        self.assertIn('.release-source/packages/python/prefetchguard_policy', self.workflow)
        self.assertIn('output.write(f"source_sha={source_sha}\\n")', self.workflow)
        self.assertIn('output.write(f"workflow_sha={workflow_sha}\\n")', self.workflow)

    def test_approval_and_publish_verify_both_workflow_and_source_checkouts(self):
        source_check = (
            'test "$(git -C .release-source rev-parse HEAD)" = '
            '"$SOURCE_SHA"'
        )
        self.assertEqual(self.workflow.count(source_check), 2)
        self.assertIn('WORKFLOW_SHA: ${{ needs.build.outputs.workflow_sha }}', self.workflow)

    def test_release_source_is_not_replaced_by_main_or_unpinned_tooling(self):
        self.assertNotIn("git diff --name-only", self.workflow)
        self.assertNotIn(".release-guard", self.workflow)


if __name__ == "__main__":
    unittest.main()
