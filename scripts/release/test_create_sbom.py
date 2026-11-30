"""Tests for the distribution artifact CycloneDX SBOM."""

from __future__ import annotations

import hashlib
import tempfile
import unittest
from pathlib import Path

from create_sbom import generate_sbom


class DistributionSbomTests(unittest.TestCase):
    def test_generates_cyclonedx_components_with_exact_artifact_hashes(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            artifact = root / "prefetchguard_core-0.1.0-py3-none-any.whl"
            artifact.write_bytes(b"synthetic wheel bytes")
            digest = hashlib.sha256(artifact.read_bytes()).hexdigest()
            manifest = {
                "manifestVersion": "1.0.0",
                "sourceCommit": "a" * 40,
                "runtimes": {"python": "3.12", "node": "22"},
                "artifactCount": 1,
                "artifacts": [
                    {
                        "path": artifact.name,
                        "sizeBytes": artifact.stat().st_size,
                        "sha256": digest,
                        "name": "prefetchguard-core",
                        "version": "0.1.0",
                        "license": "MIT",
                        "kind": "python-wheel",
                    }
                ],
            }
            sbom = generate_sbom(
                root,
                manifest,
                package_version="0.1.0",
                contract_version="1.0.0",
            )
        self.assertEqual(sbom["bomFormat"], "CycloneDX")
        self.assertEqual(sbom["specVersion"], "1.5")
        self.assertEqual(sbom["components"][0]["purl"], "pkg:pypi/prefetchguard-core@0.1.0")
        self.assertEqual(sbom["components"][0]["hashes"][0]["content"], digest)
        self.assertEqual(sbom["components"][0]["licenses"][0]["license"]["id"], "MIT")
        self.assertEqual(sbom["metadata"]["properties"][0]["value"], "a" * 40)

    def test_rejects_artifact_hash_drift(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            artifact = root / "core.whl"
            artifact.write_bytes(b"tampered")
            manifest = {
                "manifestVersion": "1.0.0",
                "sourceCommit": "b" * 40,
                "artifactCount": 1,
                "artifacts": [
                    {
                        "path": artifact.name,
                        "sizeBytes": artifact.stat().st_size,
                        "sha256": "0" * 64,
                        "name": "prefetchguard-core",
                        "version": "0.1.0",
                        "license": "MIT",
                        "kind": "python-wheel",
                    }
                ],
            }
            with self.assertRaisesRegex(ValueError, "sha256_mismatch"):
                generate_sbom(
                    root,
                    manifest,
                    package_version="0.1.0",
                    contract_version="1.0.0",
                )

    def test_rejects_unknown_artifact_kinds(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            artifact = root / "artifact.bin"
            artifact.write_bytes(b"data")
            digest = hashlib.sha256(artifact.read_bytes()).hexdigest()
            manifest = {
                "manifestVersion": "1.0.0",
                "sourceCommit": "c" * 40,
                "artifactCount": 1,
                "artifacts": [
                    {
                        "path": artifact.name,
                        "sizeBytes": artifact.stat().st_size,
                        "sha256": digest,
                        "name": "artifact",
                        "version": "1",
                        "license": "MIT",
                        "kind": "unknown",
                    }
                ],
            }
            with self.assertRaisesRegex(ValueError, "unsupported release artifact kind"):
                generate_sbom(
                    root,
                    manifest,
                    package_version="0.1.0",
                    contract_version="1.0.0",
                )


if __name__ == "__main__":
    unittest.main()
