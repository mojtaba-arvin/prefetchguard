import unittest
from pathlib import Path


REPOSITORY_ROOT = Path(__file__).resolve().parents[2]
WORKFLOW = REPOSITORY_ROOT / ".github" / "workflows" / "publish-python.yml"
RELEASE_GUARD_SHA = "fce42e192fb0460b1bf24dc9bc43c813ad39ee25"


class PublishWorkflowContractTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.workflow = WORKFLOW.read_text(encoding="utf-8")

    def test_release_guard_tooling_is_pinned_independently_of_the_release_tag(self):
        self.assertEqual(
            self.workflow.count("name: Check out pinned release guard tooling"),
            3,
        )
        self.assertIn(f"ref: {RELEASE_GUARD_SHA}", self.workflow)
        self.assertIn(
            "release_guard_sha: ${{ steps.release.outputs.release_guard_sha }}",
            self.workflow,
        )
        self.assertIn(
            "run: python -m unittest discover -s .release-guard/tests/release",
            self.workflow,
        )

    def test_every_job_imports_only_the_pinned_release_guard(self):
        self.assertEqual(
            self.workflow.count('sys.path.insert(0, ".release-guard/scripts/release")'),
            7,
        )
        self.assertNotIn('sys.path.insert(0, "scripts/release")', self.workflow)
        guard_check = (
            'test "$(git -C .release-guard rev-parse HEAD)" = '
            '"$RELEASE_GUARD_SHA"'
        )
        self.assertEqual(self.workflow.count(guard_check), 2)


if __name__ == "__main__":
    unittest.main()
