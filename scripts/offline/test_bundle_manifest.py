"""Offline bundle manifest metadata and tamper-detection tests."""

import json
import tarfile
import tempfile
import unittest
from io import BytesIO
from pathlib import Path
from zipfile import ZipFile

from bundle_manifest import create_manifest, verify_manifest


class OfflineManifestTests(unittest.TestCase):
    def make_wheel(self, path: Path):
        metadata = (
            "Metadata-Version: 2.3\n"
            "Name: sample-package\n"
            "Version: 1.2.3\n"
            "License-Expression: MIT\n\n"
        )
        with ZipFile(path, "w") as archive:
            archive.writestr("sample_package-1.2.3.dist-info/METADATA", metadata)

    def make_npm_tarball(self, path: Path):
        package = json.dumps(
            {
                "name": "@sample/package",
                "version": "2.0.0",
                "license": "Apache-2.0",
            }
        ).encode()
        with tarfile.open(path, "w:gz") as archive:
            info = tarfile.TarInfo("package/package.json")
            info.size = len(package)
            archive.addfile(info, BytesIO(package))

    def test_create_and_verify_wheel_and_npm_tarball_manifest(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            (root / "python").mkdir()
            (root / "npm").mkdir()
            self.make_wheel(root / "python" / "sample_package-1.2.3-py3-none-any.whl")
            self.make_npm_tarball(root / "npm" / "sample-package-2.0.0.tgz")

            manifest = create_manifest(
                root,
                source_commit="test-commit",
                runtimes={"python": "3.12", "node": "22"},
            )
            self.assertEqual(manifest["artifactCount"], 2)
            self.assertEqual(
                {item["license"] for item in manifest["artifacts"]},
                {"MIT", "Apache-2.0"},
            )
            self.assertEqual(verify_manifest(root, manifest), [])

    def test_tampering_is_detected(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            (root / "python").mkdir()
            wheel = root / "python" / "sample_package-1.2.3-py3-none-any.whl"
            self.make_wheel(wheel)
            manifest = create_manifest(
                root,
                source_commit="test-commit",
                runtimes={"python": "3.12", "node": "22"},
            )
            wheel.write_bytes(wheel.read_bytes() + b"tampered")
            self.assertIn(
                "size_mismatch:python/sample_package-1.2.3-py3-none-any.whl",
                verify_manifest(root, manifest),
            )

    def test_unsafe_manifest_paths_are_rejected(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            manifest = {
                "manifestVersion": "1.0.0",
                "artifactCount": 1,
                "artifacts": [
                    {
                        "path": "../outside.whl",
                        "sizeBytes": 0,
                        "sha256": "0" * 64,
                        "license": "MIT",
                    }
                ],
            }
            self.assertEqual(
                verify_manifest(root, manifest),
                ["unsafe_or_duplicate_path:../outside.whl"],
            )

    def test_symlink_parent_is_rejected(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory) / "bundle"
            outside = Path(directory) / "outside"
            root.mkdir()
            outside.mkdir()
            self.make_wheel(outside / "sample_package-1.2.3-py3-none-any.whl")
            try:
                (root / "linked").symlink_to(outside, target_is_directory=True)
            except OSError:
                self.skipTest("symlink creation is not supported on this runner")
            manifest = {
                "manifestVersion": "1.0.0",
                "artifactCount": 1,
                "artifacts": [
                    {
                        "path": "linked/sample_package-1.2.3-py3-none-any.whl",
                        "sizeBytes": (outside / "sample_package-1.2.3-py3-none-any.whl")
                        .stat()
                        .st_size,
                        "sha256": "0" * 64,
                        "license": "MIT",
                    }
                ],
            }
            self.assertEqual(
                verify_manifest(root, manifest),
                ["artifact_missing_or_symlink:linked/sample_package-1.2.3-py3-none-any.whl"],
            )

    def test_empty_bundle_and_unknown_license_fail_creation(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            with self.assertRaises(ValueError):
                create_manifest(root, source_commit="sha", runtimes={})
            (root / "opaque.bin").write_bytes(b"not an install artifact")
            with self.assertRaises(ValueError):
                create_manifest(root, source_commit="sha", runtimes={})


if __name__ == "__main__":
    unittest.main()
