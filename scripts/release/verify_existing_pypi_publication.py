"""Verify an existing PyPI publication against its original GitHub Actions artifact."""

from __future__ import annotations

import argparse
import json
import os
import re
import subprocess
import urllib.request
from pathlib import Path
from typing import Any

from python_publish_guard import (
    expected_artifact_hashes,
    validate_exact_sha,
    validate_release_ref,
    verify_published_hashes,
)

# fmt: off
P0_PROJECTS = ("prefetchguard-core", "prefetchguard-policy")
PUBLISH_STEPS = {
    "Publish P0 packages to PyPI": "Publish prefetchguard-core",
    "Publish prefetchguard-policy to PyPI": "Publish prefetchguard-policy",
}


def validate_source_run(
    run: dict[str, Any],
    jobs: list[dict[str, Any]],
    artifacts: list[dict[str, Any]],
    *,
    expected_workflow_id: int,
    expected_head_sha: str,
    expected_request_id: str,
    expected_release_tag: str,
) -> None:
    if run.get("status") != "completed":
        raise ValueError("source workflow run must be completed")
    if run.get("workflow_id") != expected_workflow_id:
        raise ValueError("source run must use the publish-python workflow")
    if run.get("head_sha") != expected_head_sha:
        raise ValueError("source workflow SHA does not match the requested exact SHA")

    event = run.get("event")
    branch = run.get("head_branch")
    run_name = str(run.get("name", ""))
    if event == "workflow_dispatch" and branch == "main":
        if not expected_request_id or expected_request_id not in run_name:
            raise ValueError(
                "Gateway source run name does not contain the expected request ID"
            )
    elif event == "release" and branch == expected_release_tag:
        if expected_request_id != expected_release_tag:
            raise ValueError(
                "release source run correlation must equal its exact release tag"
            )
        if expected_release_tag not in run_name:
            raise ValueError("release source run name does not contain its exact tag")
    else:
        raise ValueError(
            "source run must be a correlated Gateway dispatch on main "
            "or the exact release-tag run"
        )

    build_job = next(
        (
            job
            for job in jobs
            if job.get("name") == "Build and verify P0 distributions"
        ),
        None,
    )
    if not build_job or build_job.get("conclusion") != "success":
        raise ValueError(
            "source run did not successfully build and validate both distributions"
        )

    for job_name, step_name in PUBLISH_STEPS.items():
        job = next(
            (item for item in jobs if item.get("name") == job_name),
            None,
        )
        if not job:
            raise ValueError(f"source run is missing required upload job: {job_name}")
        upload_step = next(
            (
                step
                for step in job.get("steps", [])
                if step.get("name") == step_name
            ),
            None,
        )
        if not upload_step or upload_step.get("conclusion") != "success":
            raise ValueError(f"source run did not successfully upload: {step_name}")

    artifact = next(
        (
            item
            for item in artifacts
            if item.get("name") == "python-distributions"
        ),
        None,
    )
    if (
        not artifact
        or artifact.get("expired") is True
        or int(artifact.get("size_in_bytes", 0)) <= 0
    ):
        raise ValueError(
            "source run does not have an available python-distributions artifact"
        )
    source = artifact.get("workflow_run") or {}
    if source and (
        source.get("id") != run.get("id")
        or source.get("head_sha") != expected_head_sha
    ):
        raise ValueError(
            "download artifact does not belong to the qualified source run"
        )


def _api_get(url: str, token: str) -> dict[str, Any]:
    request = urllib.request.Request(
        url,
        headers={
            "Accept": "application/vnd.github+json",
            "Authorization": f"Bearer {token}",
            "X-GitHub-Api-Version": "2022-11-28",
        },
    )
    with urllib.request.urlopen(request, timeout=30) as response:
        return json.load(response)


def validate_release_and_source_run(args: argparse.Namespace) -> None:
    if not re.fullmatch(r"[1-9][0-9]{0,19}", args.source_run_id):
        raise ValueError(
            "source_run_id must be a positive decimal GitHub Actions run ID"
        )
    if not re.fullmatch(r"[0-9a-f]{40}", args.source_run_sha):
        raise ValueError("source_run_sha must be a full 40-character lowercase SHA")
    token = os.environ.get("GITHUB_TOKEN", "")
    api_url = os.environ.get("GITHUB_API_URL", "https://api.github.com")
    repository = os.environ.get("GITHUB_REPOSITORY", "")
    if not token or not repository:
        raise ValueError(
            "GITHUB_TOKEN and GITHUB_REPOSITORY are required for source-run qualification"
        )

    release_source = Path(args.release_source)
    metadata = json.loads(
        (release_source / "release" / "versions.json").read_text(encoding="utf-8")
    )
    version = metadata["packageVersion"]
    validate_release_ref(
        release_tag=args.release_tag,
        package_version=version,
        event_name=args.event_name,
        ref_name=args.ref_name,
        ref_protected=args.ref_protected == "true",
    )

    tag_sha = subprocess.check_output(
        [
            "git",
            "rev-parse",
            "--verify",
            f"refs/tags/{args.release_tag}^{{commit}}",
        ],
        text=True,
    ).strip()
    source_sha = subprocess.check_output(
        ["git", "-C", str(release_source), "rev-parse", "HEAD"],
        text=True,
    ).strip()
    validate_exact_sha(tag_sha, source_sha)

    workflow = _api_get(
        f"{api_url}/repos/{repository}/actions/workflows/publish-python.yml",
        token,
    )
    run = _api_get(
        f"{api_url}/repos/{repository}/actions/runs/{args.source_run_id}",
        token,
    )
    jobs_response = _api_get(
        f"{api_url}/repos/{repository}/actions/runs/"
        f"{args.source_run_id}/jobs?per_page=100",
        token,
    )
    artifacts_response = _api_get(
        f"{api_url}/repos/{repository}/actions/runs/"
        f"{args.source_run_id}/artifacts?per_page=100",
        token,
    )
    validate_source_run(
        run,
        jobs_response.get("jobs", []),
        artifacts_response.get("artifacts", []),
        expected_workflow_id=int(workflow["id"]),
        expected_head_sha=args.source_run_sha,
        expected_request_id=args.source_request_id,
        expected_release_tag=args.release_tag,
    )
    print(
        f"Qualified original artifact run {args.source_run_id} "
        f"at workflow SHA {args.source_run_sha} for release {args.release_tag}."
    )


def verify_artifact_hashes(args: argparse.Namespace) -> None:
    release_source = Path(args.release_source)
    version = json.loads(
        (release_source / "release" / "versions.json").read_text(encoding="utf-8")
    )["packageVersion"]
    for project in P0_PROJECTS:
        directory = Path(args.dist_dir) / project
        expected = expected_artifact_hashes(directory)
        normalized = project.replace("-", "_")
        expected_names = {
            f"{normalized}-{version}-py3-none-any.whl",
            f"{normalized}-{version}.tar.gz",
        }
        if set(expected) != expected_names:
            raise ValueError(
                f"original artifact filenames do not match {project} {version}: "
                f"{sorted(expected)}"
            )
        url = f"https://pypi.org/pypi/{project}/{version}/json"
        request = urllib.request.Request(
            url,
            headers={"Accept": "application/json"},
        )
        with urllib.request.urlopen(request, timeout=30) as response:
            metadata = json.load(response)
        if metadata.get("info", {}).get("version") != version:
            raise ValueError(f"PyPI returned unexpected project version for {project}")
        urls = metadata.get("urls", [])
        if any(item.get("yanked") for item in urls):
            raise ValueError(f"PyPI release {project} {version} contains yanked files")
        actual = {
            item["filename"]: item["digests"]["sha256"]
            for item in urls
        }
        verify_published_hashes(expected, actual)
        for filename, digest in sorted(expected.items()):
            print(f"Verified {project} {version} {filename} sha256:{digest}")


def main() -> None:
    parser = argparse.ArgumentParser()
    subparsers = parser.add_subparsers(dest="command", required=True)

    source = subparsers.add_parser("validate-source-run")
    for name in (
        "release-tag",
        "source-run-id",
        "source-run-sha",
        "source-request-id",
        "release-source",
        "event-name",
        "ref-name",
        "ref-protected",
    ):
        source.add_argument(f"--{name}", required=True)

    artifacts = subparsers.add_parser("verify-artifacts")
    artifacts.add_argument("--release-source", required=True)
    artifacts.add_argument("--dist-dir", default="dist")

    args = parser.parse_args()
    if args.command == "validate-source-run":
        validate_release_and_source_run(args)
    else:
        verify_artifact_hashes(args)


if __name__ == "__main__":
    main()
# fmt: on
