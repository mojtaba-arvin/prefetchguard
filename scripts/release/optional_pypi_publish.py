"""Fail-closed PyPI read-back and clean-install checks for optional distributions."""

from __future__ import annotations

import argparse
import json
import os
import subprocess
import sys
import tempfile
import time
import urllib.error
import urllib.request
import venv
import pathlib

from python_publish_guard import (
    expected_artifact_hashes,
    should_publish,
    validate_exact_sha,
    verify_environment as verify_github_environment,
    verify_published_hashes,
)


def run(command: list[str]) -> None:
    subprocess.run(command, check=True)


def run_with_retries(command: list[str], attempts: int = 24) -> None:
    for attempt in range(attempts):
        result = subprocess.run(command, check=False)
        if result.returncode == 0:
            return
        if attempt + 1 < attempts:
            time.sleep(5)
    raise subprocess.CalledProcessError(result.returncode, command)


def read_pypi_hashes(package: str, version: str) -> dict[str, str] | None:
    url = f"https://pypi.org/pypi/{package}/{version}/json"
    try:
        with urllib.request.urlopen(url, timeout=30) as response:
            payload = json.loads(response.read())
    except urllib.error.HTTPError as error:
        if error.code == 404:
            return None
        raise
    return {
        item["filename"]: item["digests"]["sha256"]
        for item in payload.get("urls", [])
    }


def verify_environment_and_source(arguments: argparse.Namespace) -> None:
    repository = os.environ["GITHUB_REPOSITORY"]
    environment = json.loads(
        subprocess.check_output(
            ["gh", "api", f"/repos/{repository}/environments/pypi"], text=True
        )
    )
    policies = json.loads(
        subprocess.check_output(
            [
                "gh",
                "api",
                f"/repos/{repository}/environments/pypi/deployment-branch-policies",
            ],
            text=True,
        )
    ).get("branch_policies", [])
    python_publish_guard.verify_environment(environment, policies)

    checked_out_sha = subprocess.check_output(
        ["git", "rev-parse", "HEAD"], text=True
    ).strip()
    python_publish_guard.validate_exact_sha(os.environ["WORKFLOW_SHA"], checked_out_sha)

    artifact_dir = arguments.artifact_dir
    summary = json.loads((artifact_dir.parent / "summary.json").read_text(encoding="utf-8"))
    if summary.get("source_sha") != os.environ["SOURCE_SHA"]:
        raise ValueError("qualified artifact source SHA does not match the release source")
    if summary.get("package_version") != arguments.version:
        raise ValueError("qualified artifact version does not match the release version")


def preflight(arguments: argparse.Namespace) -> None:
    verify_environment_and_source(arguments)
    expected = python_publish_guard.expected_artifact_hashes(arguments.artifact_dir)
    published = read_pypi_hashes(arguments.package, arguments.version)
    publish = python_publish_guard.should_publish(expected, published)
    output = os.environ["GITHUB_OUTPUT"]
    with pathlib.Path(output).open("a", encoding="utf-8") as handle:
        handle.write(f"publish={'true' if publish else 'false'}\n")
    print(
        json.dumps(
            {
                "package": arguments.package,
                "version": arguments.version,
                "publish": publish,
                "expected": expected,
                "existing": published,
            },
            sort_keys=True,
        )
    )


def readback(arguments: argparse.Namespace) -> None:
    verify_environment_and_source(arguments)
    expected = expected_artifact_hashes(arguments.artifact_dir)
    for attempt in range(24):
        published = read_pypi_hashes(arguments.package, arguments.version)
        if published is not None:
            python_publish_guard.verify_published_hashes(expected, published)
            print(f"Verified PyPI read-back for {arguments.package}=={arguments.version}.")
            return
        if attempt < 23:
            time.sleep(5)
    package_version = f"{arguments.package}=={arguments.version}"
    raise RuntimeError(f"PyPI did not expose {package_version} after upload.")


def install_from_pypi(arguments: argparse.Namespace) -> None:
    with tempfile.TemporaryDirectory(prefix="prefetchguard-pypi-install-") as temporary:
        environment = pathlib.Path(temporary) / "venv"
        venv.EnvBuilder(with_pip=True).create(environment)
        python = (
            environment / "Scripts" / "python.exe"
            if os.name == "nt"
            else environment / "bin" / "python"
        )

        for companion in filter(None, arguments.companions.split(",")):
            run(
                [
                    str(python),
                    "-m",
                    "pip",
                    "install",
                    "--retries",
                    "5",
                    "--timeout",
                    "30",
                    f"{companion}=={arguments.version}",
                ]
            )

        requirement = f"{arguments.package}=={arguments.version}"
        if arguments.extra:
            requirement = f"{arguments.package}[{arguments.extra}]=={arguments.version}"
        run_with_retries(
            [
                str(python),
                "-m",
                "pip",
                "install",
                "--retries",
                "5",
                "--timeout",
                "30",
                requirement,
            ]
        )
        run([str(python), "-c", f"import {arguments.module}"])

        if arguments.cli:
            executable = (
                environment / "Scripts" / "prefetchguard-audit.exe"
                if os.name == "nt"
                else environment / "bin" / "prefetchguard-audit"
            )
            run([str(executable), "--help"])

        run([str(python), "-m", "pip", "check"])


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("command", choices=("preflight", "readback", "install"))
    parser.add_argument("--package", required=True)
    parser.add_argument("--version", required=True)
    parser.add_argument("--module", required=True)
    parser.add_argument("--extra", default="")
    parser.add_argument("--companions", default="")
    parser.add_argument("--cli", action="store_true")
    parser.add_argument("--artifact-dir", type=pathlib.Path, default=pathlib.Path("dist/optional-python"))
    arguments = parser.parse_args()

    if arguments.command == "preflight":
        preflight(arguments)
    elif arguments.command == "readback":
        readback(arguments)
    else:
        install_from_pypi(arguments)
    return 0


if __name__ == "__main__":
    sys.exit(main())
