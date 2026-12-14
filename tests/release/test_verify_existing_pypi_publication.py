import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "scripts" / "release"))

from verify_existing_pypi_publication import validate_source_run


class SourceRunValidationTests(unittest.TestCase):
    def setUp(self):
        source_request_id = "prefetchguard-pypi-dispatch-v111-retry-20261213-01"
        self.source_request_id = source_request_id
        self.release_tag = "v1.1.1"
        source_run_name = f"Publish Python distributions ({source_request_id})"
        self.run = {
            "id": 49135355618,
            "status": "completed",
            "conclusion": "failure",
            "head_branch": "main",
            "head_sha": "2a81abdada7e29802f8ef516087604c6b81630e5",
            "event": "workflow_dispatch",
            "workflow_id": 452324642,
            "name": source_run_name,
        }
        self.jobs = [
            {
                "name": "Build and verify P0 distributions",
                "conclusion": "success",
                "steps": [],
            },
            {
                "name": "Publish P0 packages to PyPI",
                "conclusion": "failure",
                "steps": [
                    {"name": "Publish prefetchguard-core", "conclusion": "success"},
                    {"name": "Verify prefetchguard-core on PyPI", "conclusion": "failure"},
                ],
            },
            {
                "name": "Publish prefetchguard-policy to PyPI",
                "conclusion": "failure",
                "steps": [
                    {"name": "Publish prefetchguard-policy", "conclusion": "success"},
                    {"name": "Verify prefetchguard-policy on PyPI", "conclusion": "failure"},
                ],
            },
        ]
        self.artifacts = [
            {
                "name": "python-distributions",
                "expired": False,
                "size_in_bytes": 27490,
                "workflow_run": {
                    "id": 49135355618,
                    "head_sha": "2a81abdada7e29802f8ef516087604c6b81630e5",
                },
            }
        ]

    def validate(self, *, expected_request_id=None, expected_release_tag=None):
        validate_source_run(
            self.run,
            self.jobs,
            self.artifacts,
            expected_workflow_id=452324642,
            expected_head_sha="2a81abdada7e29802f8ef516087604c6b81630e5",
            expected_request_id=expected_request_id or self.source_request_id,
            expected_release_tag=expected_release_tag or self.release_tag,
        )

    def test_accepts_completed_run_when_both_upload_steps_succeeded(self):
        self.validate()

    def test_rejects_wrong_workflow_sha(self):
        with self.assertRaisesRegex(ValueError, "exact SHA"):
            self.run["head_sha"] = "0" * 40
            self.validate()

    def test_rejects_source_run_without_both_successful_uploads(self):
        with self.assertRaisesRegex(ValueError, "did not successfully upload"):
            self.jobs[2]["steps"][0]["conclusion"] = "failure"
            self.validate()

    def test_rejects_expired_distribution_artifact(self):
        with self.assertRaisesRegex(ValueError, "available python-distributions"):
            self.artifacts[0]["expired"] = True
            self.validate()

    def test_accepts_exact_release_tag_run(self):
        self.run["event"] = "release"
        self.run["head_branch"] = "v1.1.1"
        self.run["name"] = "Publish Python distributions v1.1.1"
        self.validate(expected_request_id="v1.1.1")

    def test_rejects_release_tag_request_id_mismatch(self):
        self.run["event"] = "release"
        self.run["head_branch"] = "v1.1.1"
        self.run["name"] = "Publish Python distributions v1.1.1"
        with self.assertRaisesRegex(ValueError, "correlation must equal its exact release tag"):
            self.validate(expected_request_id="v1.1.2")

    def test_rejects_unrelated_gateway_request(self):
        with self.assertRaisesRegex(ValueError, "expected request ID"):
            self.run["name"] = "Publish Python distributions (unrelated)"
            self.validate()


if __name__ == "__main__":
    unittest.main()
