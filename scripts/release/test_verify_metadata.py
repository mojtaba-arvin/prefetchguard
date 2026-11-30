"""Tests for release package metadata consistency checks."""

from __future__ import annotations

import json
import tempfile
import unittest
from pathlib import Path

from verify_metadata import CONTRACT_VERSION_SOURCES, verify


class ReleaseMetadataTests(unittest.TestCase):
    def _root(self, temporary: str, package_version: str = "0.1.0") -> Path:
        root = Path(temporary)
        (root / "release").mkdir()
        (root / "release" / "versions.json").write_text(
            json.dumps(
                {
                    "releaseStatus": "pre-1.0",
                    "packageVersion": "0.1.0",
                    "contractVersion": "1.0.0",
                    "license": "MIT",
                }
            ),
            encoding="utf-8",
        )
        python = root / "packages" / "python" / "core"
        python.mkdir(parents=True)
        (python / "pyproject.toml").write_text(
            f"[project]\nname='prefetchguard-core'\nversion='{package_version}'\nlicense='MIT'\n",
            encoding="utf-8",
        )
        npm = root / "packages" / "typescript" / "core"
        npm.mkdir(parents=True)
        package = {"name": "@prefetchguard/core", "version": "0.1.0", "license": "MIT"}
        (npm / "package.json").write_text(json.dumps(package), encoding="utf-8")
        (npm / "package-lock.json").write_text(
            json.dumps({"packages": {"": package}}), encoding="utf-8"
        )
        for relative in CONTRACT_VERSION_SOURCES:
            path = root / relative
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text('SCHEMA_VERSION = "1.0.0"\n', encoding="utf-8")
        offline_installer = root / "scripts" / "offline" / "install_and_test.sh"
        offline_installer.parent.mkdir(parents=True, exist_ok=True)
        offline_installer.write_text(
            'CORE_TARBALL="$(find "$BUNDLE/npm" -name \'prefetchguard-core-*.tgz\')"\\n',
            encoding="utf-8",
        )
        (root / "LICENSE").write_text("MIT License\\n", encoding="utf-8")
        return root

    def test_accepts_consistent_python_npm_and_lock_metadata(self):
        with tempfile.TemporaryDirectory() as temporary:
            result = verify(self._root(temporary))
        self.assertTrue(result["valid"])
        self.assertEqual(result["packageManifestCount"], 2)
        self.assertEqual(result["contractVersionSourceCount"], len(CONTRACT_VERSION_SOURCES))
        self.assertEqual(result["contractVersion"], "1.0.0")

    def test_rejects_python_version_drift(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = self._root(temporary, package_version="0.2.0")
            with self.assertRaisesRegex(ValueError, "Python package version mismatch"):
                verify(root)

    def test_rejects_contract_version_drift(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = self._root(temporary)
            contract = root / CONTRACT_VERSION_SOURCES[0]
            contract.write_text('SCHEMA_VERSION = "0.9.0"\\n', encoding="utf-8")
            with self.assertRaisesRegex(ValueError, "contract version mismatch"):
                verify(root)

    def test_rejects_hardcoded_offline_package_version(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = self._root(temporary)
            installer = root / "scripts" / "offline" / "install_and_test.sh"
            installer.write_text(
                'CORE_TARBALL="$BUNDLE/npm/prefetchguard-core-0.1.0.tgz"\\n',
                encoding="utf-8",
            )
            with self.assertRaisesRegex(ValueError, "offline installer must resolve"):
                verify(root)

    def test_rejects_npm_lockfile_version_drift(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = self._root(temporary)
            lock = root / "packages" / "typescript" / "core" / "package-lock.json"
            lock.write_text(
                json.dumps(
                    {
                        "packages": {
                            "": {
                                "name": "@prefetchguard/core",
                                "version": "0.2.0",
                                "license": "MIT",
                            }
                        }
                    }
                ),
                encoding="utf-8",
            )
            with self.assertRaisesRegex(ValueError, "npm package or lockfile version mismatch"):
                verify(root)


if __name__ == "__main__":
    unittest.main()
