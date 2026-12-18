"""Tests for the fail-closed CI aggregate gate."""

from __future__ import annotations

import unittest
from pathlib import Path

from scripts.classify_ci_changes import classify_paths
from scripts.validate_ci_results import (
    ALWAYS_ON_JOBS,
    PLAN_FLAGS,
    SELECTED_JOBS,
    validate_ci_results,
)


def make_needs(
    plan: dict[str, object],
    *,
    haystack_present: bool = True,
    langflow_relevant: bool | None = None,
) -> dict[str, object]:
    outputs = {name: str(bool(plan[name])).lower() for name in PLAN_FLAGS}
    outputs["full_validation"] = str(bool(plan["full_validation"])).lower()
    outputs["unknown"] = str(bool(plan["unknown"])).lower()
    needs: dict[str, object] = {
        "classify-changes": {"result": "success", "outputs": outputs},
    }
    for name in ALWAYS_ON_JOBS:
        job_outputs = {}
        if name == "haystack-paths":
            job_outputs["present"] = str(haystack_present).lower()
        if name == "langflow-paths":
            relevant = (
                bool(plan["langflow_adapter"]) if langflow_relevant is None else langflow_relevant
            )
            job_outputs["relevant"] = str(relevant).lower()
        needs[name] = {"result": "success", "outputs": job_outputs}

    for flag, job_name in SELECTED_JOBS.items():
        needs[job_name] = {
            "result": "success" if bool(plan[flag]) else "skipped",
            "outputs": {},
        }
    haystack_selected = bool(plan["haystack_adapter"]) and haystack_present
    needs["haystack-adapter"] = {
        "result": "success" if haystack_selected else "skipped",
        "outputs": {},
    }
    langflow_selected = bool(plan["langflow_adapter"]) and (
        bool(plan["langflow_adapter"]) if langflow_relevant is None else langflow_relevant
    )
    needs["langflow-docker-integration"] = {
        "result": "success" if langflow_selected else "skipped",
        "outputs": {},
    }
    return needs


class CiResultsGateTests(unittest.TestCase):
    def test_required_job_checks_out_repository_before_gate(self) -> None:
        workflow = Path(".github/workflows/ci.yml").read_text(encoding="utf-8")
        required_job = workflow.split("  required:", 1)[1]
        checkout_index = required_job.index("- uses: actions/checkout@v4")
        gate_index = required_job.index("run: python scripts/validate_ci_results.py")
        self.assertLess(checkout_index, gate_index)

    def test_docs_only_plan_passes_with_only_docs_job_selected(self) -> None:
        plan = classify_paths(["docs/operations/operational-readiness-roadmap.md"])
        validate_ci_results(make_needs(plan))

    def test_unknown_plan_requires_every_validation_dimension(self) -> None:
        plan = classify_paths(["unmapped/runtime-component.bin"])
        needs = make_needs(plan)
        validate_ci_results(needs)

        needs["python"]["result"] = "skipped"
        with self.assertRaisesRegex(ValueError, "python did not succeed"):
            validate_ci_results(needs)

    def test_p1_p2_distribution_paths_require_qualification(self) -> None:
        plan = classify_paths(
            ["packages/python/prefetchguard_provenance/src/prefetchguard_provenance/builder.py"]
        )
        self.assertTrue(plan["python_distribution"])
        needs = make_needs(plan)
        validate_ci_results(needs)
        needs["python-distribution-qualification"]["result"] = "failure"
        with self.assertRaisesRegex(
            ValueError, "python-distribution-qualification did not succeed"
        ):
            validate_ci_results(needs)

    def test_selected_job_failure_fails_gate(self) -> None:
        plan = classify_paths(["packages/python/prefetchguard_core/src/policy.py"])
        needs = make_needs(plan)
        needs["python"]["result"] = "failure"
        with self.assertRaisesRegex(ValueError, "python did not succeed"):
            validate_ci_results(needs)

    def test_selected_job_skip_fails_gate(self) -> None:
        plan = classify_paths(["packages/typescript/prefetchguard-core/src/index.ts"])
        needs = make_needs(plan)
        needs["typescript"]["result"] = "skipped"
        with self.assertRaisesRegex(ValueError, "typescript did not succeed"):
            validate_ci_results(needs)

    def test_unselected_job_running_is_a_gate_failure(self) -> None:
        plan = classify_paths(["docs/operations/operational-readiness-roadmap.md"])
        needs = make_needs(plan)
        needs["python"]["result"] = "success"
        with self.assertRaisesRegex(ValueError, "python did not skip"):
            validate_ci_results(needs)

    def test_always_on_failure_fails_gate(self) -> None:
        plan = classify_paths(["docs/operations/operational-readiness-roadmap.md"])
        needs = make_needs(plan)
        needs["security"]["result"] = "cancelled"
        with self.assertRaisesRegex(ValueError, "always-on job security"):
            validate_ci_results(needs)

    def test_missing_path_filter_output_fails_gate(self) -> None:
        plan = classify_paths(["docs/operations/operational-readiness-roadmap.md"])
        needs = make_needs(plan)
        needs["haystack-paths"]["outputs"] = None
        with self.assertRaisesRegex(ValueError, "missing outputs for job haystack-paths"):
            validate_ci_results(needs)

    def test_missing_selected_job_result_fails_gate(self) -> None:
        plan = classify_paths(["docs/operations/operational-readiness-roadmap.md"])
        needs = make_needs(plan)
        del needs["docs"]
        with self.assertRaisesRegex(ValueError, "missing result for job docs"):
            validate_ci_results(needs)

    def test_empty_classifier_plan_fails_gate(self) -> None:
        plan = classify_paths(["docs/operations/operational-readiness-roadmap.md"])
        needs = make_needs(plan)
        outputs = needs["classify-changes"]["outputs"]
        for name in PLAN_FLAGS:
            outputs[name] = "false"
        with self.assertRaisesRegex(ValueError, "selected no validation dimension"):
            validate_ci_results(needs)

    def test_classifier_failure_fails_gate(self) -> None:
        plan = classify_paths(["docs/operations/operational-readiness-roadmap.md"])
        needs = make_needs(plan)
        needs["classify-changes"]["result"] = "failure"
        with self.assertRaisesRegex(ValueError, "classifier did not succeed"):
            validate_ci_results(needs)

    def test_invalid_classifier_output_fails_gate(self) -> None:
        plan = classify_paths(["docs/operations/operational-readiness-roadmap.md"])
        needs = make_needs(plan)
        needs["classify-changes"]["outputs"]["docs"] = ""
        with self.assertRaisesRegex(ValueError, "must be the string true or false"):
            validate_ci_results(needs)

    def test_missing_haystack_package_requires_explicit_skip(self) -> None:
        plan = classify_paths(["packages/python/prefetchguard_core/src/policy.py"])
        needs = make_needs(plan, haystack_present=False)
        validate_ci_results(needs)
        needs["haystack-adapter"]["result"] = "success"
        with self.assertRaisesRegex(ValueError, "did not skip"):
            validate_ci_results(needs)

    def test_selected_langflow_changes_require_docker_acceptance(self) -> None:
        plan = classify_paths(["packages/adapters/python/langflow/adapter.py"])
        needs = make_needs(plan)
        needs["langflow-docker-integration"]["result"] = "skipped"
        with self.assertRaisesRegex(ValueError, "langflow-docker-integration did not succeed"):
            validate_ci_results(needs)

    def test_unselected_langflow_docker_job_must_skip(self) -> None:
        plan = classify_paths(["docs/operations/operational-readiness-roadmap.md"])
        needs = make_needs(plan)
        needs["langflow-docker-integration"]["result"] = "success"
        with self.assertRaisesRegex(ValueError, "did not skip"):
            validate_ci_results(needs)


if __name__ == "__main__":
    unittest.main()
