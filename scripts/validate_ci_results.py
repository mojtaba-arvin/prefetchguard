#!/usr/bin/env python3
"""Fail-closed aggregate gate for path-selected GitHub Actions jobs."""

from __future__ import annotations

import json
import os
import sys
from typing import Any

PLAN_FLAGS = (
    "docs",
    "python",
    "typescript",
    "langflow_adapter",
    "llamaindex_adapter",
    "haystack_adapter",
    "schema",
    "container_hardening",
    "collector_published_image",
    "dependency_audit",
    "python_distribution",
)

ALWAYS_ON_JOBS = (
    "lint",
    "security",
    "haystack-paths",
    "langflow-paths",
)

SELECTED_JOBS = {
    "python": "python",
    "typescript": "typescript",
    "langflow_adapter": "langflow-adapter",
    "llamaindex_adapter": "llamaindex-adapter",
    "schema": "schema",
    "docs": "docs",
    "dependency_audit": "dependency-audit",
    "python_distribution": "python-distribution-qualification",
    "container_hardening": "container-hardening",
    "collector_published_image": "collector-published-image",
}


def _job(needs: dict[str, Any], name: str) -> dict[str, Any]:
    value = needs.get(name)
    if not isinstance(value, dict) or not isinstance(value.get("result"), str):
        raise ValueError(f"missing result for job {name}")
    return value


def _result(needs: dict[str, Any], name: str) -> str:
    return _job(needs, name)["result"]


def _outputs(needs: dict[str, Any], name: str) -> dict[str, Any]:
    outputs = _job(needs, name).get("outputs")
    if not isinstance(outputs, dict):
        raise ValueError(f"missing outputs for job {name}")
    return outputs


def _boolean(value: Any, label: str) -> bool:
    if value not in ("true", "false"):
        raise ValueError(f"{label} must be the string true or false")
    return value == "true"


def validate_ci_results(needs: dict[str, Any]) -> None:
    """Validate all always-on jobs and exact selected/skipped job outcomes."""
    if not isinstance(needs, dict):
        raise ValueError("needs context must be an object")

    classifier = _job(needs, "classify-changes")
    if classifier["result"] != "success":
        raise ValueError(f"change classifier did not succeed: {classifier['result']}")
    outputs = classifier.get("outputs")
    if not isinstance(outputs, dict):
        raise ValueError("change classifier outputs are missing")

    selected = {
        name: _boolean(outputs.get(name), f"classifier output {name}") for name in PLAN_FLAGS
    }
    full_validation = _boolean(outputs.get("full_validation"), "classifier output full_validation")
    unknown = _boolean(outputs.get("unknown"), "classifier output unknown")
    if unknown and not full_validation:
        raise ValueError("unknown changes must select full validation")
    if not any(selected.values()):
        raise ValueError("classifier selected no validation dimension")
    if full_validation and not all(selected.values()):
        raise ValueError("full validation must select every validation dimension")

    for name in ALWAYS_ON_JOBS:
        result = _result(needs, name)
        if result != "success":
            raise ValueError(f"always-on job {name} did not succeed: {result}")

    haystack_present = _boolean(
        _outputs(needs, "haystack-paths").get("present"),
        "Haystack package-presence output",
    )
    langflow_relevant = _boolean(
        _outputs(needs, "langflow-paths").get("relevant"),
        "Langflow selection output",
    )

    expected = dict(selected)
    expected["haystack_adapter"] = selected["haystack_adapter"] and haystack_present
    expected["langflow_docker"] = selected["langflow_adapter"] and langflow_relevant

    for flag, job_name in SELECTED_JOBS.items():
        result = _result(needs, job_name)
        should_run = expected[flag]
        if should_run and result != "success":
            raise ValueError(f"selected job {job_name} did not succeed: {result}")
        if not should_run and result != "skipped":
            raise ValueError(f"unselected job {job_name} did not skip: {result}")

    haystack_result = _result(needs, "haystack-adapter")
    if expected["haystack_adapter"] and haystack_result != "success":
        raise ValueError(f"selected job haystack-adapter did not succeed: {haystack_result}")
    if not expected["haystack_adapter"] and haystack_result != "skipped":
        raise ValueError(f"unselected job haystack-adapter did not skip: {haystack_result}")

    langflow_result = _result(needs, "langflow-docker-integration")
    if expected["langflow_docker"] and langflow_result != "success":
        raise ValueError(
            f"selected job langflow-docker-integration did not succeed: {langflow_result}"
        )
    if not expected["langflow_docker"] and langflow_result != "skipped":
        raise ValueError(
            f"unselected job langflow-docker-integration did not skip: {langflow_result}"
        )


def main() -> int:
    try:
        raw = os.environ["CI_NEEDS_JSON"]
        needs = json.loads(raw)
        validate_ci_results(needs)
    except (KeyError, json.JSONDecodeError, TypeError, ValueError) as exc:
        print(f"CI aggregate validation failed: {exc}", file=sys.stderr)
        return 1

    print("All always-on and selected validation jobs passed.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
