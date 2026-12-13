"""Tests for release package metadata consistency checks."""

from __future__ import annotations

import json
import tempfile
import unittest
from pathlib import Path

import verify_metadata

CONTRACT_VERSION_SOURCES = verify_metadata.CONTRACT_VERSION_SOURCES
DASHBOARD_MANIFEST = verify_metadata.DASHBOARD_MANIFEST
LANGFLOW_DOCKERFILE = verify_metadata.LANGFLOW_DOCKERFILE
LANGFLOW_DOCKER_PACKAGES = verify_metadata.LANGFLOW_DOCKER_PACKAGES
MCP_INSTALL_TEST = verify_metadata.MCP_INSTALL_TEST
POLICY_AGENT_VERSION_SOURCE = verify_metadata.POLICY_AGENT_VERSION_SOURCE
PYTHON_VERSION_MODULES = verify_metadata.PYTHON_VERSION_MODULES
verify = verify_metadata.verify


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
        policy = root / "packages" / "python" / "prefetchguard_policy"
        policy.mkdir(parents=True)
        (policy / "pyproject.toml").write_text(
            "[project]\nname='prefetchguard-policy'\nversion='0.1.0'\nlicense='MIT'\n"
            "[project.optional-dependencies]\ncore=['prefetchguard-core>=0.1.0,<2']\n",
            encoding="utf-8",
        )
        npm = root / "packages" / "typescript" / "core"
        npm.mkdir(parents=True)
        package = {"name": "@prefetchguard/core", "version": "0.1.0", "license": "MIT"}
        (npm / "package.json").write_text(json.dumps(package), encoding="utf-8")
        (npm / "package-lock.json").write_text(
            json.dumps({"packages": {"": package}}), encoding="utf-8"
        )
        for relative in PYTHON_VERSION_MODULES:
            path = root / relative
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text('__version__ = "0.1.0"\n', encoding="utf-8")
        agent = root / POLICY_AGENT_VERSION_SOURCE
        agent.parent.mkdir(parents=True, exist_ok=True)
        agent.write_text('policy_agent_version: str = "0.1.0"\n', encoding="utf-8")
        dashboard = root / DASHBOARD_MANIFEST
        dashboard.parent.mkdir(parents=True, exist_ok=True)
        dashboard.write_text(json.dumps({"version": "0.1.0"}), encoding="utf-8")
        mcp_test = root / MCP_INSTALL_TEST
        mcp_test.parent.mkdir(parents=True, exist_ok=True)
        mcp_test.write_text(
            "packageMetadata.name packageMetadata.version\n",
            encoding="utf-8",
        )
        for relative in CONTRACT_VERSION_SOURCES:
            path = root / relative
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text('SCHEMA_VERSION = "1.0.0"\n', encoding="utf-8")
        offline_installer = root / "scripts" / "offline" / "install_and_test.sh"
        offline_installer.parent.mkdir(parents=True, exist_ok=True)
        offline_installer.write_text(
            'CORE_TARBALL="$(find "$BUNDLE/npm" -name \'prefetchguard-core-*.tgz\')"\n',
            encoding="utf-8",
        )
        langflow_dockerfile = root / LANGFLOW_DOCKERFILE
        langflow_dockerfile.parent.mkdir(parents=True, exist_ok=True)
        langflow_dockerfile.write_text(
            "RUN python -m pip install --no-index --find-links=/tmp/wheelhouse \\\n"
            "      prefetchguard-core==0.1.0 \\\n"
            "      prefetchguard-policy==0.1.0 \\\n"
            "      prefetchguard-langchain==0.1.0 \\\n"
            "      prefetchguard-langflow==0.1.0\n",
            encoding="utf-8",
        )
        (root / "LICENSE").write_text("MIT License\n", encoding="utf-8")
        return root

    def test_accepts_consistent_package_runtime_and_contract_metadata(self):
        with tempfile.TemporaryDirectory() as temporary:
            result = verify(self._root(temporary))
        self.assertTrue(result["valid"])
        self.assertEqual(result["packageManifestCount"], 3)
        self.assertEqual(result["contractVersionSourceCount"], len(CONTRACT_VERSION_SOURCES))
        self.assertEqual(
            result["packageVersionSourceCount"],
            len(PYTHON_VERSION_MODULES) + 3 + len(LANGFLOW_DOCKER_PACKAGES),
        )
        self.assertEqual(result["contractVersion"], "1.0.0")
        self.assertTrue(result["offlineInstallerVersionAgnostic"])
        self.assertEqual(result["langflowDockerPackagePinCount"], len(LANGFLOW_DOCKER_PACKAGES))

    def test_rejects_python_manifest_version_drift(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = self._root(temporary, package_version="0.2.0")
            with self.assertRaisesRegex(ValueError, "Python package version mismatch"):
                verify(root)

    def test_rejects_python_runtime_version_drift(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = self._root(temporary)
            module = root / PYTHON_VERSION_MODULES[0]
            module.write_text('__version__ = "0.2.0"\n', encoding="utf-8")
            with self.assertRaisesRegex(ValueError, "Python runtime version mismatch"):
                verify(root)

    def test_rejects_policy_agent_default_version_drift(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = self._root(temporary)
            agent = root / POLICY_AGENT_VERSION_SOURCE
            agent.write_text('policy_agent_version: str = "0.2.0"\n', encoding="utf-8")
            with self.assertRaisesRegex(ValueError, "policy agent version mismatch"):
                verify(root)

    def test_rejects_dashboard_version_drift(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = self._root(temporary)
            dashboard = root / DASHBOARD_MANIFEST
            dashboard.write_text(json.dumps({"version": "0.2.0"}), encoding="utf-8")
            with self.assertRaisesRegex(ValueError, "dashboard package version mismatch"):
                verify(root)

    def test_rejects_missing_policy_core_extra(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = self._root(temporary)
            policy = root / "packages" / "python" / "prefetchguard_policy" / "pyproject.toml"
            policy.write_text(
                "[project]\nname='prefetchguard-policy'\nversion='0.1.0'\nlicense='MIT'\n",
                encoding="utf-8",
            )
            with self.assertRaisesRegex(ValueError, "policy core extra"):
                verify(root)

    def test_rejects_policy_core_extra_version_drift(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = self._root(temporary)
            policy = root / "packages" / "python" / "prefetchguard_policy" / "pyproject.toml"
            source = policy.read_text(encoding="utf-8").replace(
                "prefetchguard-core>=0.1.0,<2",
                "prefetchguard-core>=0.2.0,<2",
            )
            policy.write_text(source, encoding="utf-8")
            with self.assertRaisesRegex(ValueError, "policy core extra"):
                verify(root)

    def test_rejects_mcp_package_test_version_pin(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = self._root(temporary)
            mcp_test = root / MCP_INSTALL_TEST
            mcp_test.write_text("prefetchguard-mcp-middleware-0.1.0.tgz\n", encoding="utf-8")
            with self.assertRaisesRegex(ValueError, "MCP package installation test"):
                verify(root)

    def test_rejects_contract_version_drift(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = self._root(temporary)
            contract = root / CONTRACT_VERSION_SOURCES[0]
            contract.write_text('SCHEMA_VERSION = "0.9.0"\n', encoding="utf-8")
            with self.assertRaisesRegex(ValueError, "contract version mismatch"):
                verify(root)

    def test_rejects_hardcoded_offline_package_version(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = self._root(temporary)
            installer = root / "scripts" / "offline" / "install_and_test.sh"
            installer.write_text(
                'CORE_TARBALL="$BUNDLE/npm/prefetchguard-core-0.1.0.tgz"\n',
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

    def test_rejects_langflow_dockerfile_package_version_drift(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = self._root(temporary)
            dockerfile = root / LANGFLOW_DOCKERFILE
            source = dockerfile.read_text(encoding="utf-8").replace(
                "prefetchguard-core==0.1.0", "prefetchguard-core==0.2.0"
            )
            dockerfile.write_text(source, encoding="utf-8")
            with self.assertRaisesRegex(ValueError, "Langflow Dockerfile package version mismatch"):
                verify(root)


if __name__ == "__main__":
    unittest.main()
