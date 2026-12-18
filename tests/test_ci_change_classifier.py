"""Tests for the fail-closed CI changed-path classifier."""

from __future__ import annotations

import unittest

from scripts.classify_ci_changes import (
    OUTPUT_FLAGS,
    changed_paths,
    classify_paths,
    parse_name_status,
)


class ClassifyPathsTests(unittest.TestCase):
    def assert_full(self, paths: list[str], *, unknown: bool = False) -> None:
        plan = classify_paths(paths)
        self.assertTrue(plan["full_validation"])
        self.assertEqual(plan["unknown"], unknown)
        self.assertTrue(all(plan[name] for name in OUTPUT_FLAGS))

    def test_docs_only_selects_docs_without_product_suites(self) -> None:
        plan = classify_paths(["docs/operations/operational-readiness-roadmap.md", "README.md"])
        self.assertFalse(plan["full_validation"])
        self.assertTrue(plan["docs"])
        for name in OUTPUT_FLAGS:
            if name != "docs":
                self.assertFalse(plan[name], name)

    def test_python_core_change_selects_shared_adapters_and_distribution(self) -> None:
        plan = classify_paths(["packages/python/prefetchguard_core/src/policy.py"])
        self.assertTrue(plan["python"])
        self.assertTrue(plan["python_distribution"])
        self.assertTrue(plan["langflow_adapter"])
        self.assertTrue(plan["llamaindex_adapter"])
        self.assertTrue(plan["haystack_adapter"])
        self.assertFalse(plan["full_validation"])

    def test_adapter_changes_are_narrowly_routed(self) -> None:
        langflow = classify_paths(["packages/adapters/python/langflow/adapter.py"])
        self.assertTrue(langflow["langflow_adapter"])
        self.assertTrue(langflow["python_distribution"])
        self.assertFalse(langflow["python"])
        self.assertFalse(langflow["llamaindex_adapter"])
        self.assertFalse(langflow["haystack_adapter"])

        llamaindex = classify_paths(["packages/adapters/python/llamaindex/adapter.py"])
        self.assertTrue(llamaindex["llamaindex_adapter"])
        self.assertFalse(llamaindex["langflow_adapter"])

        haystack = classify_paths(["packages/adapters/python/haystack/adapter.py"])
        self.assertTrue(haystack["haystack_adapter"])
        self.assertFalse(haystack["llamaindex_adapter"])

    def test_p1_p2_distribution_paths_select_artifact_qualification(self) -> None:
        paths = (
            "packages/python/prefetchguard_provenance/src/prefetchguard_provenance/builder.py",
            "packages/python/prefetchguard_privacy/src/prefetchguard_privacy/filters.py",
            "packages/python/prefetchguard_otel/pyproject.toml",
            "packages/python/prefetchguard_metrics/src/prefetchguard_metrics/aggregator.py",
            "packages/python/prefetchguard_audit/src/prefetchguard_audit/audit.py",
            "packages/python/prefetchguard_alerts/src/prefetchguard_alerts/manager.py",
            "packages/adapters/python/langchain/src/prefetchguard_langchain/adapter.py",
            "packages/adapters/python/langflow/src/prefetchguard_langflow/guard.py",
        )
        for path in paths:
            with self.subTest(path=path):
                plan = classify_paths([path])
                self.assertTrue(plan["python_distribution"])
                self.assertFalse(plan["full_validation"])

    def test_langflow_docker_acceptance_inputs_select_langflow(self) -> None:
        plan = classify_paths(["scripts/integration/run_langflow_docker_acceptance.sh"])
        self.assertTrue(plan["langflow_adapter"])
        self.assertTrue(plan["python"])

        docs = classify_paths(["docs/compatibility.md"])
        self.assertTrue(docs["docs"])
        self.assertTrue(docs["langflow_adapter"])

    def test_typescript_change_selects_typescript_only(self) -> None:
        plan = classify_paths(["packages/typescript/prefetchguard-core/src/index.ts"])
        self.assertTrue(plan["typescript"])
        self.assertFalse(plan["python"])
        self.assertFalse(plan["full_validation"])

    def test_collector_change_selects_python_and_container_validation(self) -> None:
        plan = classify_paths(["services/collector/api.py"])
        self.assertTrue(plan["python"])
        self.assertTrue(plan["container_hardening"])
        self.assertFalse(plan["collector_published_image"])

    def test_schema_change_selects_cross_language_contract_suites(self) -> None:
        plan = classify_paths(["schemas/decision.schema.json"])
        self.assertTrue(plan["schema"])
        self.assertTrue(plan["python"])
        self.assertTrue(plan["typescript"])

    def test_collector_release_verifier_does_not_select_pypi_matrix(self) -> None:
        plan = classify_paths(["scripts/release/test_published_collector_install.sh"])
        self.assertTrue(plan["collector_published_image"])
        self.assertTrue(plan["container_hardening"])
        self.assertFalse(plan["python_distribution"])

    def test_non_p0_release_script_does_not_select_pypi_matrix(self) -> None:
        plan = classify_paths(["scripts/release/verify_oci_release.py"])
        self.assertTrue(plan["python"])
        self.assertFalse(plan["python_distribution"])

    def test_release_adr_documentation_runs_docs_not_package_matrix(self) -> None:
        plan = classify_paths(["docs/architecture/adr/adr-013-pypi-release-authorization.md"])
        self.assertTrue(plan["docs"])
        self.assertFalse(plan["python_distribution"])
        self.assertFalse(plan["full_validation"])

    def test_p0_release_code_and_release_tests_select_distribution_matrix(self) -> None:
        code = classify_paths(["scripts/release/python_publish_guard.py"])
        self.assertTrue(code["python_distribution"])

        tests = classify_paths(["tests/release/test_python_publish_guard.py"])
        self.assertTrue(tests["python_distribution"])

    def test_root_dependency_manifest_selects_audit_not_distribution(self) -> None:
        plan = classify_paths(["uv.lock"])
        self.assertTrue(plan["dependency_audit"])
        self.assertTrue(plan["python"])
        self.assertFalse(plan["python_distribution"])

        p0_metadata = classify_paths(["packages/python/prefetchguard_core/pyproject.toml"])
        self.assertTrue(p0_metadata["python_distribution"])
        self.assertTrue(p0_metadata["dependency_audit"])

        npm = classify_paths(["packages/typescript/prefetchguard-core/package-lock.json"])
        self.assertTrue(npm["typescript"])

    def test_mixed_changes_select_the_union(self) -> None:
        plan = classify_paths(
            [
                "docs/architecture/architecture-decisions.md",
                "packages/typescript/prefetchguard-core/src/index.ts",
            ]
        )
        self.assertTrue(plan["docs"])
        self.assertTrue(plan["typescript"])
        self.assertFalse(plan["python"])
        self.assertFalse(plan["full_validation"])

    def test_workflow_and_classifier_changes_select_full_validation(self) -> None:
        for path in (
            ".github/workflows/ci.yml",
            ".agents/skills/ci-optimization/SKILL.md",
            "scripts/classify_ci_changes.py",
            "scripts/validate_branch_name.py",
            "scripts/check_doc_links.py",
            "scripts/validate_ops_qualification_templates.py",
            "scripts/validate_ci_results.py",
            "tests/test_ci_change_classifier.py",
        ):
            with self.subTest(path=path):
                self.assert_full([path])

    def test_unknown_or_unsafe_paths_select_full_validation(self) -> None:
        for path in (
            "unmapped/runtime-component.xyz",
            "../outside.py",
            "/absolute/path.py",
            "tools/unknown-special-tool.bin",
        ):
            with self.subTest(path=path):
                self.assert_full([path], unknown=True)

    def test_empty_diff_selects_full_validation(self) -> None:
        self.assert_full([])

    def test_name_status_parser_preserves_rename_and_delete_paths(self) -> None:
        raw = (
            b"R100\x00docs/old-name.md\x00docs/new-name.md\x00"
            b"D\x00packages/python/removed.py\x00"
            b"A\x00packages/python/added.py\x00"
        )
        self.assertEqual(
            parse_name_status(raw),
            [
                "docs/old-name.md",
                "docs/new-name.md",
                "packages/python/removed.py",
                "packages/python/added.py",
            ],
        )

    def test_name_status_parser_rejects_malformed_and_unknown_status(self) -> None:
        for raw in (b"R100\x00only-one-path\x00", b"Q\x00file.py\x00", b"M\x00"):
            with self.subTest(raw=raw):
                with self.assertRaises(ValueError):
                    parse_name_status(raw)

    def test_name_status_parser_rejects_non_utf8_paths(self) -> None:
        with self.assertRaises(ValueError):
            parse_name_status(b"M\x00bad-\xff-name.py\x00")

    def test_changed_paths_rejects_missing_or_malformed_shas(self) -> None:
        for base, head in (("", "a" * 40), ("a" * 39, "b" * 40), ("0" * 40, "b" * 40)):
            with self.subTest(base=base, head=head):
                with self.assertRaises(ValueError):
                    changed_paths(base, head)


if __name__ == "__main__":
    unittest.main()
