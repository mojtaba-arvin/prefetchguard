#!/usr/bin/env python3
"""Build and clean-install qualify every deferred P1/P2 Python distribution."""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import shutil
import subprocess
import sys
import tempfile
import venv
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
PACKAGES = (
    {
        "name": "prefetchguard-provenance",
        "path": "packages/python/prefetchguard_provenance",
        "module": "prefetchguard_provenance",
        "tests": "packages/python/prefetchguard_provenance/tests",
        "extras": (),
        "companions": ("prefetchguard-core",),
    },
    {
        "name": "prefetchguard-privacy",
        "path": "packages/python/prefetchguard_privacy",
        "module": "prefetchguard_privacy",
        "tests": "packages/python/prefetchguard_privacy/tests",
        "extras": (),
        "companions": (),
    },
    {
        "name": "prefetchguard-langchain",
        "path": "packages/adapters/python/langchain",
        "module": "prefetchguard_langchain",
        "tests": "packages/adapters/python/langchain/tests",
        "extras": ("langchain",),
        "companions": ("prefetchguard-core",),
    },
    {
        "name": "prefetchguard-otel",
        "path": "packages/python/prefetchguard_otel",
        "module": "prefetchguard_otel",
        "tests": "packages/python/prefetchguard_otel/tests",
        "extras": ("otel",),
        "companions": (),
    },
    {
        "name": "prefetchguard-metrics",
        "path": "packages/python/prefetchguard_metrics",
        "module": "prefetchguard_metrics",
        "tests": "packages/python/prefetchguard_metrics/tests",
        "extras": (),
        "companions": (),
    },
    {
        "name": "prefetchguard-audit",
        "path": "packages/python/prefetchguard_audit",
        "module": "prefetchguard_audit",
        "tests": "packages/python/prefetchguard_audit/tests",
        "extras": (),
        "companions": (),
    },
    {
        "name": "prefetchguard-alerts",
        "path": "packages/python/prefetchguard_alerts",
        "module": "prefetchguard_alerts",
        "tests": "packages/python/prefetchguard_alerts/tests",
        "extras": (),
        "companions": (),
    },
    {
        "name": "prefetchguard-langflow",
        "path": "packages/adapters/python/langflow",
        "module": "prefetchguard_langflow",
        "tests": "packages/adapters/python/langflow/tests",
        "extras": ("langflow",),
        "companions": (
            "prefetchguard-core",
            "prefetchguard-policy",
            "prefetchguard-langchain",
        ),
    },
)
CORE = {
    "prefetchguard-core": "packages/python/prefetchguard_core",
    "prefetchguard-policy": "packages/python/prefetchguard_policy",
}


def run(command: list[str], *, env: dict[str, str] | None = None) -> None:
    print("+", " ".join(str(part) for part in command), flush=True)
    subprocess.run(command, cwd=ROOT, env=env, check=True)


def python_in(environment: Path) -> Path:
    return environment / ("Scripts/python.exe" if os.name == "nt" else "bin/python")


def install_artifact(
    artifact: Path,
    package: dict[str, object],
    distributions: dict[str, list[Path]],
    *,
    run_tests: bool,
) -> None:
    with tempfile.TemporaryDirectory(prefix="prefetchguard-pypi-") as temporary:
        environment = Path(temporary) / "venv"
        venv.EnvBuilder(with_pip=True).create(environment)
        python = python_in(environment)

        for companion in package["companions"]:
            companion_wheels = distributions[companion]
            wheel = next(path for path in companion_wheels if path.suffix == ".whl")
            run([str(python), "-m", "pip", "install", str(wheel)])

        run([str(python), "-m", "pip", "install", str(artifact)])
        run([str(python), "-c", f"import {package['module']}"])
        metadata_check = (
            "from importlib.metadata import distribution; "
            f"d=distribution({package['name']!r}); "
            f"assert d.version == {VERSION!r}; "
            f"extras=set(d.metadata.get_all('Provides-Extra') or []); "
            f"assert {set(package['extras'])!r} <= extras"
        )
        run([str(python), "-c", metadata_check])

        if package["name"] == "prefetchguard-audit":
            executable = (
                "Scripts/prefetchguard-audit.exe" if os.name == "nt" else "bin/prefetchguard-audit"
            )
            run([str(environment / executable), "--help"])

        if run_tests:
            run(
                [
                    str(python),
                    "-m",
                    "unittest",
                    "discover",
                    "-s",
                    str(ROOT / str(package["tests"])),
                    "-p",
                    "test_*.py",
                    "-v",
                ]
            )
        run([str(python), "-m", "pip", "check"])


def install_optional_extra(
    artifact: Path,
    package: dict[str, object],
    distributions: dict[str, list[Path]],
) -> None:
    if not package["extras"] or package["name"] == "prefetchguard-langflow":
        return

    with tempfile.TemporaryDirectory(prefix="prefetchguard-extra-") as temporary:
        environment = Path(temporary) / "venv"
        venv.EnvBuilder(with_pip=True).create(environment)
        python = python_in(environment)

        for companion in package["companions"]:
            wheel = next(path for path in distributions[companion] if path.suffix == ".whl")
            run([str(python), "-m", "pip", "install", str(wheel)])

        package_spec = f"{package['name']}[{','.join(package['extras'])}]"
        artifact_uri = artifact.resolve().as_uri()
        requirement = f"{package_spec} @ {artifact_uri}"
        run([str(python), "-m", "pip", "install", requirement])
        run([str(python), "-c", f"import {package['module']}"])

        if package["name"] == "prefetchguard-langchain":
            smoke = (
                "from prefetchguard_langchain import LangChainPrefetchAdapter; "
                "adapter=LangChainPrefetchAdapter(object(), lambda *_: None); "
                "runnable=adapter.as_runnable("
                "candidate_factory=lambda _: None, "
                "policy_context_factory=lambda _: None); "
                "assert runnable.__class__.__name__ == 'RunnableLambda'"
            )
            run([str(python), "-c", smoke])
        elif package["name"] == "prefetchguard-otel":
            run([str(python), "-c", "from opentelemetry import trace; assert trace"])

        run([str(python), "-m", "pip", "check"])


def main() -> int:
    global ROOT, VERSION
    parser = argparse.ArgumentParser(description="Build and qualify optional Python distributions.")
    parser.add_argument("--root", type=Path, default=ROOT)
    arguments = parser.parse_args()
    ROOT = arguments.root.resolve()
    metadata = json.loads((ROOT / "release/versions.json").read_text(encoding="utf-8"))
    VERSION = metadata["packageVersion"]
    if metadata.get("releaseStatus") != "released":
        raise SystemExit("Optional distribution qualification requires released package metadata.")

    output = ROOT / "dist" / "optional-python"
    if output.exists():
        shutil.rmtree(output)
    output.mkdir(parents=True)

    distributions: dict[str, list[Path]] = {}
    all_projects = {**CORE, **{item["name"]: item["path"] for item in PACKAGES}}
    for name, relative_path in all_projects.items():
        project = ROOT / relative_path
        destination = output / name
        destination.mkdir()
        run(
            [
                sys.executable,
                "-m",
                "build",
                "--wheel",
                "--sdist",
                "--outdir",
                str(destination),
                str(project),
            ]
        )
        artifacts = sorted(destination.iterdir())
        wheels = [path for path in artifacts if path.name.endswith(".whl")]
        sdists = [path for path in artifacts if path.name.endswith(".tar.gz")]
        if len(artifacts) != 2 or len(wheels) != 1 or len(sdists) != 1:
            raise SystemExit(f"{name}: expected exactly one wheel and one sdist.")
        distributions[name] = artifacts

    all_artifacts = [path for paths in distributions.values() for path in paths]
    run([sys.executable, "-m", "twine", "check", *map(str, all_artifacts)])

    for package in PACKAGES:
        print(f"Qualifying {package['name']} {VERSION}", flush=True)
        for artifact in distributions[package["name"]]:
            install_artifact(
                artifact,
                package,
                distributions,
                run_tests=artifact.name.endswith(".whl"),
            )
        wheel = next(path for path in distributions[package["name"]] if path.suffix == ".whl")
        install_optional_extra(wheel, package, distributions)

    summary = {
        "status": "passed",
        "package_version": VERSION,
        "source_sha": os.environ.get("PREFETCHGUARD_SOURCE_SHA")
        or subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=ROOT, text=True).strip(),
        "p1": [item["name"] for item in PACKAGES[:4]],
        "p2": [item["name"] for item in PACKAGES[4:]],
        "artifact_count": len(all_artifacts),
        "artifacts": [
            {
                "name": path.name,
                "sha256": hashlib.sha256(path.read_bytes()).hexdigest(),
            }
            for path in all_artifacts
        ],
    }
    summary_path = output / "qualification-summary.json"
    summary_path.write_text(json.dumps(summary, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(summary, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
