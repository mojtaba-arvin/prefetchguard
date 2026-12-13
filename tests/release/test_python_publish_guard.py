import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "scripts" / "release"))

from python_publish_guard import (
    expected_artifact_hashes,
    should_publish,
    validate_exact_sha,
    validate_project_manifests,
    validate_release_ref,
    verify_environment,
    verify_published_hashes,
)


class ExactShaTests(unittest.TestCase):
    def test_accepts_exact_workflow_sha(self):
        validate_exact_sha("abc123", "abc123")

    def test_rejects_moved_branch_or_tag_checkout(self):
        with self.assertRaises(ValueError):
            validate_exact_sha("abc123", "def456")


class ReleaseReferenceTests(unittest.TestCase):
    def test_valid_initial_packaging_republish(self):
        validate_release_ref(
            release_tag="v1.1.1",
            package_version="1.1.1",
            event_name="workflow_dispatch",
            ref_name="main",
            ref_protected=True,
        )

    def test_valid_published_release_tag(self):
        validate_release_ref(
            release_tag="v1.1.1",
            package_version="1.1.1",
            event_name="release",
            ref_name="v1.1.1",
            ref_protected=True,
        )

    def test_rejects_tag_version_mismatch(self):
        with self.assertRaises(ValueError):
            validate_release_ref(
                release_tag="v1.1.0",
                package_version="1.1.1",
                event_name="release",
                ref_name="v1.1.0",
                ref_protected=True,
            )

    def test_rejects_unprotected_ref(self):
        with self.assertRaises(ValueError):
            validate_release_ref(
                release_tag="v1.1.1",
                package_version="1.1.1",
                event_name="workflow_dispatch",
                ref_name="main",
                ref_protected=False,
            )

    def test_rejects_manual_dispatch_from_non_main(self):
        with self.assertRaises(ValueError):
            validate_release_ref(
                release_tag="v1.1.1",
                package_version="1.1.1",
                event_name="workflow_dispatch",
                ref_name="feature/work",
                ref_protected=True,
            )

    def test_rejects_initial_repack_when_package_source_changed(self):
        with self.assertRaises(ValueError):
            validate_release_ref(
                release_tag="v1.1.1",
                package_version="1.1.1",
                event_name="workflow_dispatch",
                ref_name="main",
                ref_protected=True,
                changed_paths=["packages/python/prefetchguard_core/src/prefetchguard_core/api.py"],
            )

    def test_rejects_prerelease_release_event(self):
        with self.assertRaises(ValueError):
            validate_release_ref(
                release_tag="v1.1.1",
                package_version="1.1.1",
                event_name="release",
                ref_name="v1.1.1",
                ref_protected=True,
                release_is_prerelease=True,
            )

    def test_rejects_draft_release_event(self):
        with self.assertRaises(ValueError):
            validate_release_ref(
                release_tag="v1.1.1",
                package_version="1.1.1",
                event_name="release",
                ref_name="v1.1.1",
                ref_protected=True,
                release_is_draft=True,
            )

    def test_rejects_mismatched_release_event_ref(self):
        with self.assertRaises(ValueError):
            validate_release_ref(
                release_tag="v1.1.1",
                package_version="1.1.1",
                event_name="release",
                ref_name="main",
                ref_protected=True,
            )

    def test_rejects_unknown_event(self):
        with self.assertRaises(ValueError):
            validate_release_ref(
                release_tag="v1.1.1",
                package_version="1.1.1",
                event_name="push",
                ref_name="main",
                ref_protected=True,
            )


class ManifestTests(unittest.TestCase):
    def test_accepts_exact_project_names_and_versions(self):
        with tempfile.TemporaryDirectory() as temp:
            path = Path(temp) / "pyproject.toml"
            path.write_text('[project]\nname = "prefetchguard-core"\nversion = "1.1.1"\n')
            validate_project_manifests({"prefetchguard-core": path}, "1.1.1")

    def test_rejects_wrong_project_name_or_version(self):
        with tempfile.TemporaryDirectory() as temp:
            path = Path(temp) / "pyproject.toml"
            path.write_text('[project]\nname = "prefetchguard-policy"\nversion = "1.1.0"\n')
            with self.assertRaises(ValueError):
                validate_project_manifests({"prefetchguard-core": path}, "1.1.1")

    def test_rejects_malformed_toml_manifest(self):
        with tempfile.TemporaryDirectory() as temp:
            path = Path(temp) / "pyproject.toml"
            path.write_text('[project\nname = "prefetchguard-core"\n')
            with self.assertRaises(ValueError):
                validate_project_manifests({"prefetchguard-core": path}, "1.1.1")

    def test_rejects_manifest_without_project_table(self):
        with tempfile.TemporaryDirectory() as temp:
            path = Path(temp) / "pyproject.toml"
            path.write_text('[build-system]\nrequires = ["setuptools"]\n')
            with self.assertRaises(ValueError):
                validate_project_manifests({"prefetchguard-core": path}, "1.1.1")

    def test_rejects_non_string_project_metadata(self):
        with tempfile.TemporaryDirectory() as temp:
            path = Path(temp) / "pyproject.toml"
            path.write_text("[project]\nname = 42\nversion = true\n")
            with self.assertRaises(ValueError):
                validate_project_manifests({"prefetchguard-core": path}, "1.1.1")


class ArtifactTests(unittest.TestCase):
    def _artifacts(self, directory):
        (directory / "prefetchguard_core-1.1.1-py3-none-any.whl").write_bytes(b"wheel bytes")
        (directory / "prefetchguard_core-1.1.1.tar.gz").write_bytes(b"sdist bytes")

    def test_requires_exactly_one_wheel_and_sdist(self):
        with tempfile.TemporaryDirectory() as temp:
            directory = Path(temp)
            self._artifacts(directory)
            hashes = expected_artifact_hashes(directory)
            self.assertEqual(len(hashes), 2)
            self.assertTrue(any(name.endswith(".whl") for name in hashes))
            self.assertTrue(any(name.endswith(".tar.gz") for name in hashes))

    def test_ignores_pypi_publish_attestation_sidecars(self):
        with tempfile.TemporaryDirectory() as temp:
            directory = Path(temp)
            self._artifacts(directory)
            wheel_attestation = (
                directory / "prefetchguard_core-1.1.1-py3-none-any.whl.publish.attestation"
            )
            sdist_attestation = directory / "prefetchguard_core-1.1.1.tar.gz.publish.attestation"
            wheel_attestation.write_text("signed wheel provenance")
            sdist_attestation.write_text("signed sdist provenance")
            hashes = expected_artifact_hashes(directory)
            self.assertEqual(
                set(hashes),
                {
                    "prefetchguard_core-1.1.1-py3-none-any.whl",
                    "prefetchguard_core-1.1.1.tar.gz",
                },
            )

    def test_rejects_missing_wheel(self):
        with tempfile.TemporaryDirectory() as temp:
            directory = Path(temp)
            (directory / "prefetchguard_core-1.1.1.tar.gz").write_bytes(b"sdist")
            with self.assertRaises(ValueError):
                expected_artifact_hashes(directory)

    def test_rejects_missing_sdist(self):
        with tempfile.TemporaryDirectory() as temp:
            directory = Path(temp)
            (directory / "prefetchguard_core-1.1.1.whl").write_bytes(b"wheel")
            with self.assertRaises(ValueError):
                expected_artifact_hashes(directory)

    def test_rejects_extra_artifact(self):
        with tempfile.TemporaryDirectory() as temp:
            directory = Path(temp)
            self._artifacts(directory)
            (directory / "unexpected.txt").write_text("extra")
            with self.assertRaises(ValueError):
                expected_artifact_hashes(directory)

    def test_missing_pypi_version_requires_publish(self):
        self.assertTrue(should_publish({"wheel": "abc", "sdist": "def"}, None))

    def test_exact_pypi_artifacts_are_idempotent_noop(self):
        expected = {"wheel": "abc", "sdist": "def"}
        self.assertFalse(should_publish(expected, expected))

    def test_mismatched_pypi_hashes_fail_closed(self):
        with self.assertRaises(ValueError):
            should_publish({"wheel": "abc", "sdist": "def"}, {"wheel": "bad", "sdist": "def"})

    def test_readback_requires_exact_hashes(self):
        expected = {"wheel": "abc", "sdist": "def"}
        verify_published_hashes(expected, expected)
        with self.assertRaises(ValueError):
            verify_published_hashes(expected, {"wheel": "bad", "sdist": "def"})


class EnvironmentTests(unittest.TestCase):
    def _environment(self):
        return {
            "deployment_branch_policy": {"custom_branch_policies": True},
            "protection_rules": [
                {"type": "required_reviewers", "reviewers": [{"type": "User", "id": 1}]}
            ],
        }

    def _policies(self):
        return [{"name": "main"}, {"name": "v*"}]

    def test_environment_requires_protected_refs(self):
        verify_environment(self._environment(), self._policies())

    def test_pypi_environment_does_not_need_second_reviewer(self):
        environment = self._environment()
        environment["protection_rules"] = []
        verify_environment(environment, self._policies())

    def test_rejects_missing_main_policy(self):
        with self.assertRaises(ValueError):
            verify_environment(
                self._environment(),
                [{"name": "v*"}],
            )

    def test_rejects_missing_version_tag_policy(self):
        with self.assertRaises(ValueError):
            verify_environment(
                self._environment(),
                [{"name": "main"}],
            )

    def test_rejects_explicitly_wrong_policy_types_when_provider_returns_them(self):
        with self.assertRaises(ValueError):
            verify_environment(
                self._environment(),
                [{"name": "main", "type": "tag"}, {"name": "v*", "type": "tag"}],
            )
        with self.assertRaises(ValueError):
            verify_environment(
                self._environment(),
                [{"name": "main", "type": "branch"}, {"name": "v*", "type": "branch"}],
            )

    def test_rejects_non_custom_branch_policy(self):
        environment = self._environment()
        environment["deployment_branch_policy"] = {"custom_branch_policies": False}
        with self.assertRaises(ValueError):
            verify_environment(environment, self._policies())


if __name__ == "__main__":
    unittest.main()
