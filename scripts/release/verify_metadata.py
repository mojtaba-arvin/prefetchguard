"""Verify release package versions, lockfiles, and license metadata."""

from __future__ import annotations

from pathlib import Path

import argparse
import json
import sys
import tomllib


CONTRACT_VERSION_SOURCES = (
    "schemas/decision/decision-record.schema.json",
    "schemas/provenance/provenance-bundle.schema.json",
    "benchmarks/validation/result-bundle.schema.json",
    "benchmarks/validation/summary-report.schema.json",
    "benchmarks/experiments/experiment-report.schema.json",
    "benchmarks/performance/performance-report.schema.json",
    "benchmarks/fixtures/erp/workload-record.schema.json",
    "packages/python/prefetchguard_core/src/prefetchguard_core/decision.py",
    "packages/python/prefetchguard_policy/src/prefetchguard_policy/evaluator.py",
    "packages/python/prefetchguard_audit/src/prefetchguard_audit/schemas.py",
    "packages/python/prefetchguard_metrics/src/prefetchguard_metrics/schema.py",
    "packages/typescript/prefetchguard-core/src/decision.ts",
    "services/collector/src/prefetchguard_collector/app.py",
    "services/collector/src/prefetchguard_collector/schemas.py",
    "docs/contracts/decision-record.md",
    "docs/contracts/policy-language.md",
    "services/collector/README.md",
)


def _license(value: object) -> str | None:
    if isinstance(value, str):
        return value
    if isinstance(value, dict):
        text = value.get("text")
        return text if isinstance(text, str) else None
    return None


def verify(root: Path) -> dict[str, object]:
    versions_path = root / "release" / "versions.json"
    try:
        versions = json.loads(versions_path.read_text(encoding="utf-8"))
    except (OSError, UnicodeDecodeError, json.JSONDecodeError) as exc:
        raise ValueError("release/versions.json must be valid UTF-8 JSON") from exc

    package_version = versions.get("packageVersion")
    contract_version = versions.get("contractVersion")
    expected_license = versions.get("license")
    if not all(isinstance(item, str) and item for item in (
        package_version, contract_version, expected_license
    )):
        raise ValueError("release version and license fields must be non-empty strings")
    if versions.get("releaseStatus") not in {"pre-1.0", "release-candidate", "released"}:
        raise ValueError("releaseStatus must be pre-1.0, release-candidate, or released")

    python_manifests = sorted(
        (root / "packages" / "python").glob("*/pyproject.toml")
    ) + sorted((root / "packages" / "adapters" / "python").glob("*/pyproject.toml"))
    collector_manifest = root / "services" / "collector" / "pyproject.toml"
    if collector_manifest.is_file():
        python_manifests.append(collector_manifest)
    if not python_manifests:
        raise ValueError("no Python package manifests were found")

    checked = []
    for path in python_manifests:
        try:
            project = tomllib.loads(path.read_text(encoding="utf-8"))["project"]
        except (OSError, UnicodeDecodeError, KeyError, tomllib.TOMLDecodeError) as exc:
            raise ValueError(f"invalid Python package metadata: {path.relative_to(root)}") from exc
        if project.get("version") != package_version:
            raise ValueError(f"Python package version mismatch: {path.relative_to(root)}")
        if _license(project.get("license")) != expected_license:
            raise ValueError(f"Python package license mismatch: {path.relative_to(root)}")
        checked.append(str(path.relative_to(root)))

    npm_manifests = sorted(
        (root / "packages" / "typescript").glob("*/package.json")
    ) + sorted((root / "packages" / "adapters" / "typescript").glob("*/package.json"))
    if not npm_manifests:
        raise ValueError("no TypeScript package manifests were found")
    for path in npm_manifests:
        try:
            package = json.loads(path.read_text(encoding="utf-8"))
            lock_path = path.with_name("package-lock.json")
            lock = json.loads(lock_path.read_text(encoding="utf-8"))
            lock_root = lock["packages"][""]
        except (OSError, UnicodeDecodeError, json.JSONDecodeError, KeyError) as exc:
            raise ValueError(f"invalid npm package metadata: {path.relative_to(root)}") from exc
        if package.get("version") != package_version or lock_root.get("version") != package_version:
            raise ValueError(f"npm package or lockfile version mismatch: {path.relative_to(root)}")
        if (
            package.get("license") != expected_license
            or lock_root.get("license") != expected_license
        ):
            raise ValueError(f"npm package or lockfile license mismatch: {path.relative_to(root)}")
        checked.append(str(path.relative_to(root)))

    for relative in CONTRACT_VERSION_SOURCES:
        path = root / relative
        try:
            content = path.read_text(encoding="utf-8")
        except (OSError, UnicodeDecodeError) as exc:
            raise ValueError(f"missing contract version source: {relative}") from exc
        if contract_version not in content:
            raise ValueError(f"contract version mismatch: {relative}")
        checked.append(relative)

    installer_path = root / "scripts" / "offline" / "install_and_test.sh"
    try:
        installer = installer_path.read_text(encoding="utf-8")
    except (OSError, UnicodeDecodeError) as exc:
        raise ValueError("offline installer version resolver is missing") from exc
    if (
        "prefetchguard-core-*.tgz" not in installer
        or "prefetchguard-core-0.1.0.tgz" in installer
    ):
        raise ValueError(
            "offline installer must resolve the core tarball without a hardcoded version"
        )
    checked.append(str(installer_path.relative_to(root)))

    if not (root / "LICENSE").is_file():
        raise ValueError("repository LICENSE file is missing")

    return {
        "valid": True,
        "releaseStatus": versions["releaseStatus"],
        "packageVersion": package_version,
        "contractVersion": contract_version,
        "license": expected_license,
        "packageManifestCount": len(python_manifests) + len(npm_manifests),
        "contractVersionSourceCount": len(CONTRACT_VERSION_SOURCES),
        "offlineInstallerVersionAgnostic": True,
        "checkedPathCount": len(checked),
        "checkedPaths": checked,
    }


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, default=Path(__file__).resolve().parents[2])
    args = parser.parse_args()
    try:
        result = verify(args.root.resolve())
    except ValueError as exc:
        print(str(exc), file=sys.stderr)
        return 1
    print(json.dumps(result, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
