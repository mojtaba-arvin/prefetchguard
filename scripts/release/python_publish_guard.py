"""Pure fail-closed checks for the PrefetchGuard PyPI release workflow."""

from __future__ import annotations

import hashlib
from collections.abc import Mapping, Sequence
from pathlib import Path


def validate_exact_sha(expected_sha: str, checked_out_sha: str) -> None:
    if not expected_sha or expected_sha != checked_out_sha:
        raise ValueError("approval and publication must use the exact workflow SHA")


def validate_release_ref(
    *,
    release_tag: str,
    package_version: str,
    event_name: str,
    ref_name: str,
    ref_protected: bool,
    changed_paths: Sequence[str] = (),
    release_is_draft: bool = False,
    release_is_prerelease: bool = False,
) -> None:
    if release_tag != f"v{package_version}":
        raise ValueError("release tag must exactly match the canonical package version")
    if not ref_protected:
        raise ValueError("publishing ref is not protected")

    if event_name == "workflow_dispatch":
        if ref_name != "main":
            raise ValueError("manual initial publication must run from protected main")
        forbidden = [
            path
            for path in changed_paths
            if path.startswith("packages/python/prefetchguard_core/src/")
            or path.startswith("packages/python/prefetchguard_policy/src/")
        ]
        if forbidden:
            raise ValueError(f"initial packaging-only repack changed package source: {forbidden}")
    elif event_name == "release":
        if ref_name != release_tag:
            raise ValueError("published release event and checked-out tag do not match")
        if release_is_draft or release_is_prerelease:
            raise ValueError("only a published stable GitHub release may be sent to PyPI")
    else:
        raise ValueError(f"unsupported publication event: {event_name}")


def validate_project_manifests(manifests: Mapping[str, Path], version: str) -> None:
    import tomllib

    for distribution, manifest in manifests.items():
        project = tomllib.loads(Path(manifest).read_text(encoding="utf-8")).get("project", {})
        if project.get("name") != distribution or project.get("version") != version:
            raise ValueError(
                f"{manifest} must declare project {distribution!r} at version {version!r}"
            )


def expected_artifact_hashes(directory: Path) -> dict[str, str]:
    files = [path for path in Path(directory).iterdir() if path.is_file()]
    wheels = [path for path in files if path.name.endswith(".whl")]
    sdists = [path for path in files if path.name.endswith(".tar.gz")]
    if len(files) != 2 or len(wheels) != 1 or len(sdists) != 1:
        raise ValueError("exactly one wheel and one source distribution are required")
    return {path.name: hashlib.sha256(path.read_bytes()).hexdigest() for path in files}


def should_publish(expected: Mapping[str, str], published: Mapping[str, str] | None) -> bool:
    if published is None:
        return True
    if dict(published) != dict(expected):
        raise ValueError("existing PyPI version has different artifact filenames or SHA-256 hashes")
    return False


def verify_published_hashes(expected: Mapping[str, str], published: Mapping[str, str]) -> None:
    if dict(published) != dict(expected):
        raise ValueError("PyPI read-back artifact filenames or SHA-256 hashes do not match")


def verify_environment(
    environment: Mapping[str, object],
    branch_policies: Sequence[Mapping[str, str]],
    *,
    require_reviewers: bool,
) -> None:
    deployment = environment.get("deployment_branch_policy") or {}
    if not isinstance(deployment, Mapping) or deployment.get("custom_branch_policies") is not True:
        raise ValueError("custom deployment branch policies are required")

    # GitHub's list deployment branch policies response currently exposes only
    # id/name, even though create accepts an explicit branch/tag type. Validate the
    # required patterns from the API read-back and validate types when a provider
    # response does include them; do not require undocumented response fields.
    policy_names = {item.get("name") for item in branch_policies}
    if not {"main", "v*"}.issubset(policy_names):
        raise ValueError("deployment policies must include main and v* patterns")
    for item in branch_policies:
        if item.get("name") == "main" and item.get("type") not in (None, "branch"):
            raise ValueError("main deployment policy must target branches")
        if item.get("name") == "v*" and item.get("type") not in (None, "tag"):
            raise ValueError("v* deployment policy must target tags")

    if require_reviewers:
        rules = environment.get("protection_rules") or []
        if not any(
            rule.get("type") == "required_reviewers" and bool(rule.get("reviewers"))
            for rule in rules
        ):
            raise ValueError("release-approval Environment requires at least one reviewer")
