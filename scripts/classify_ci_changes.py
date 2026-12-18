#!/usr/bin/env python3
"""Classify repository changes into the smallest safe CI validation plan.

Unknown paths, malformed diffs, and unavailable comparisons deliberately select
full validation. This module uses only the Python standard library.
"""

from __future__ import annotations

import argparse
import json
import os
import re
import subprocess
from pathlib import PurePosixPath
from typing import Iterable

OUTPUT_FLAGS = (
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

FULL_VALIDATION_PREFIXES = (
    ".github/",
    ".agents/",
    "agent-customizations/",
    "policies/",
)

ROOT_DOCS = {
    "README.md",
    "CONTRIBUTING.md",
    "CHANGELOG.md",
    "CODE_OF_CONDUCT.md",
    "SECURITY.md",
}

DEPENDENCY_FILES = {
    "pyproject.toml",
    "uv.lock",
    "requirements.txt",
    "requirements-dev.txt",
    "package.json",
    "package-lock.json",
    "pnpm-lock.yaml",
    "yarn.lock",
}

CORE_PYTHON = "packages/python/prefetchguard_core/"
CORE_POLICY = "packages/python/prefetchguard_policy/"
P0_DISTRIBUTION_SCRIPTS = {
    "scripts/release/python_publish_guard.py",
    "scripts/release/verify_existing_pypi_publication.py",
    "scripts/release/qualify_optional_python_distributions.py",
}
P0_DISTRIBUTION_TESTS = {
    "tests/release/test_python_publish_guard.py",
    "tests/release/test_verify_existing_pypi_publication.py",
    "tests/release/test_publish_workflow_contract.py",
    "tests/release/test_python_distributions_workflow_contract.py",
}


def _empty_flags() -> dict[str, bool]:
    return {name: False for name in OUTPUT_FLAGS}


def _full_plan(*, unknown: bool = False, reason: str) -> dict[str, object]:
    flags = {name: True for name in OUTPUT_FLAGS}
    return {
        **flags,
        "full_validation": True,
        "unknown": unknown,
        "reason": reason,
    }


def _valid_path(path: str) -> bool:
    if not isinstance(path, str) or not path or "\x00" in path or "\\" in path:
        return False
    candidate = PurePosixPath(path)
    return not candidate.is_absolute() and all(
        part not in ("", ".", "..") for part in candidate.parts
    )


def _classify_one(path: str, flags: dict[str, bool]) -> bool:
    """Set validation dimensions for one path; return False for unknown paths."""
    if not _valid_path(path):
        return False

    if path.startswith("docs/") or path in ROOT_DOCS:
        flags["docs"] = True
        if path in {
            "docs/compatibility.md",
            "docs/pilot/alternative-host-qualification.md",
        }:
            flags["langflow_adapter"] = True
        return True

    if path.startswith(("schemas/", "fixtures/")) or path == (
        "scripts/validate_ops_qualification_templates.py"
    ):
        flags["schema"] = True
        flags["python"] = True
        flags["typescript"] = True
        return True

    if path.startswith("packages/python/"):
        flags["python"] = True
        if path.startswith(
            (
                CORE_PYTHON,
                CORE_POLICY,
                "packages/python/prefetchguard_provenance/",
                "packages/python/prefetchguard_privacy/",
                "packages/python/prefetchguard_otel/",
                "packages/python/prefetchguard_metrics/",
                "packages/python/prefetchguard_audit/",
                "packages/python/prefetchguard_alerts/",
            )
        ):
            flags["python_distribution"] = True
        if path.startswith((CORE_PYTHON, CORE_POLICY)):
            flags["langflow_adapter"] = True
            flags["llamaindex_adapter"] = True
            flags["haystack_adapter"] = True
        if PurePosixPath(path).name in DEPENDENCY_FILES:
            flags["dependency_audit"] = True
        return True

    if path.startswith(
        ("packages/adapters/python/langflow/", "packages/adapters/python/langchain/")
    ):
        flags["langflow_adapter"] = True
        flags["python_distribution"] = True
        if PurePosixPath(path).name in DEPENDENCY_FILES:
            flags["dependency_audit"] = True
        return True
    if path.startswith("packages/adapters/python/llamaindex/"):
        flags["llamaindex_adapter"] = True
        if PurePosixPath(path).name in DEPENDENCY_FILES:
            flags["dependency_audit"] = True
        return True
    if path.startswith("packages/adapters/python/haystack/"):
        flags["haystack_adapter"] = True
        if PurePosixPath(path).name in DEPENDENCY_FILES:
            flags["dependency_audit"] = True
        return True

    if path.startswith(("packages/typescript/", "packages/adapters/typescript/")):
        flags["typescript"] = True
        if PurePosixPath(path).name in DEPENDENCY_FILES:
            flags["dependency_audit"] = True
        return True

    if path.startswith("tests/release/"):
        flags["python"] = True
        if path in P0_DISTRIBUTION_TESTS:
            flags["python_distribution"] = True
        return True

    if path.startswith("tests/"):
        flags["python"] = True
        if "schema" in path or path.startswith("tests/fixtures/"):
            flags["schema"] = True
        if "langflow" in path:
            flags["langflow_adapter"] = True
        if "llamaindex" in path:
            flags["llamaindex_adapter"] = True
        if "haystack" in path:
            flags["haystack_adapter"] = True
        return True

    if path.startswith("services/collector/"):
        flags["python"] = True
        flags["container_hardening"] = True
        return True

    if path.startswith(("deploy/", "docker/")) or PurePosixPath(path).name in {
        "Dockerfile",
        "compose.yaml",
        "compose.yml",
        "docker-compose.yml",
        "docker-compose.yaml",
        ".dockerignore",
    }:
        flags["container_hardening"] = True
        if path.startswith("deploy/langflow/"):
            flags["langflow_adapter"] = True
        if path.startswith(("deploy/collector/", "docker/collector/")):
            flags["collector_published_image"] = True
        return True

    if path == "scripts/integration/run_langflow_docker_acceptance.sh":
        flags["langflow_adapter"] = True
        flags["python"] = True
        return True

    if path == "scripts/release/test_published_collector_install.sh":
        flags["collector_published_image"] = True
        flags["container_hardening"] = True
        return True
    if path in P0_DISTRIBUTION_SCRIPTS:
        flags["python_distribution"] = True
        flags["python"] = True
        return True
    if path.startswith("scripts/release/"):
        flags["python"] = True
        return True
    if path.startswith("scripts/security/"):
        flags["container_hardening"] = True
        flags["python"] = True
        return True
    if path.startswith("scripts/"):
        flags["python"] = True
        return True

    if path in DEPENDENCY_FILES or path.endswith((".lock", ".lockb", ".toml", ".cfg", ".ini")):
        flags["dependency_audit"] = True
        if path.endswith((".json", ".yaml", ".yml")) or "package" in path:
            flags["typescript"] = True
        else:
            flags["python"] = True
        return True

    if path.startswith("benchmarks/"):
        flags["python"] = True
        return True

    return False


def classify_paths(paths: Iterable[str]) -> dict[str, object]:
    """Return a fail-closed validation plan for a complete changed-path set."""
    items = list(paths)
    if not items:
        return _full_plan(reason="empty_or_unavailable_diff")

    flags = _empty_flags()
    for path in items:
        if not _valid_path(path):
            return _full_plan(unknown=True, reason="unknown_or_unsafe_path")
        high_risk_path = (
            path == "AGENTS.md"
            or path.startswith(FULL_VALIDATION_PREFIXES)
            or path.startswith("scripts/ci/")
            or path
            in {
                "scripts/classify_ci_changes.py",
                "scripts/validate_branch_name.py",
                "scripts/validate_workflow_yaml.py",
                "scripts/check_doc_links.py",
                "scripts/validate_ops_qualification_templates.py",
                "scripts/validate_ci_results.py",
            }
            or (path.startswith("tests/") and PurePosixPath(path).name.startswith("test_ci"))
        )
        if high_risk_path:
            return _full_plan(reason="high_risk_ci_or_policy_change")
        if not _classify_one(path, flags):
            return _full_plan(unknown=True, reason="unknown_or_unsafe_path")

    if not any(flags.values()):
        return _full_plan(unknown=True, reason="no_validation_dimension_selected")

    return {
        **flags,
        "full_validation": False,
        "unknown": False,
        "reason": "targeted",
    }


def parse_name_status(raw: bytes) -> list[str]:
    """Parse git diff --name-status -z, preserving both rename/copy paths."""
    try:
        fields = raw.decode("utf-8", errors="strict").split("\x00")
    except UnicodeDecodeError as exc:
        raise ValueError("diff contains a non-UTF-8 path") from exc

    if fields and fields[-1] == "":
        fields.pop()
    if not fields:
        return []

    paths: list[str] = []
    index = 0
    while index < len(fields):
        status = fields[index]
        index += 1
        if not status:
            raise ValueError("empty diff status")
        kind = status[0]
        if kind in {"R", "C"}:
            if not re.fullmatch(r"[RC][0-9]{1,3}", status) or index + 1 >= len(fields):
                raise ValueError("rename/copy diff is malformed or missing a path")
            paths.extend((fields[index], fields[index + 1]))
            index += 2
        elif kind in {"A", "D", "M", "T", "U", "X", "B"}:
            if status != kind or index >= len(fields):
                raise ValueError("diff status is malformed or missing a path")
            paths.append(fields[index])
            index += 1
        else:
            raise ValueError(f"unsupported diff status: {status}")
    return paths


def changed_paths(base_sha: str, head_sha: str) -> list[str]:
    """Resolve the exact base-to-head diff; fail closed on any invalid input."""
    sha_pattern = re.compile(r"^[0-9a-f]{40}$")
    if not sha_pattern.fullmatch(base_sha or "") or not sha_pattern.fullmatch(head_sha or ""):
        raise ValueError("base/head SHA is missing or malformed")
    if base_sha == "0" * 40:
        raise ValueError("base SHA is unavailable for this event")
    result = subprocess.run(
        ["git", "diff", "--name-status", "--find-renames", "-z", base_sha, head_sha],
        check=False,
        capture_output=True,
    )
    if result.returncode != 0:
        raise ValueError("git diff failed")
    return parse_name_status(result.stdout)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--base-sha", required=True)
    parser.add_argument("--head-sha", required=True)
    parser.add_argument(
        "--output",
        default=os.environ.get("GITHUB_OUTPUT"),
        help="GitHub Actions output file; defaults to GITHUB_OUTPUT",
    )
    args = parser.parse_args()

    try:
        plan = classify_paths(changed_paths(args.base_sha, args.head_sha))
    except (OSError, ValueError, subprocess.SubprocessError) as exc:
        plan = _full_plan(unknown=True, reason=f"diff_unavailable:{type(exc).__name__}")

    print(json.dumps(plan, sort_keys=True))
    if args.output:
        with open(args.output, "a", encoding="utf-8") as output:
            for name, value in plan.items():
                rendered = str(value).lower() if isinstance(value, bool) else value
                output.write(f"{name}={rendered}\n")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
