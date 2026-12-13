"""Fail closed unless the next P0 package version is absent from PyPI."""

from __future__ import annotations

import argparse
import json
from pathlib import Path
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen

P0_PROJECTS = ("prefetchguard-core", "prefetchguard-policy")


def require_version_absent(project: str, version: str) -> None:
    url = f"https://pypi.org/pypi/{project}/{version}/json"
    request = Request(
        url,
        headers={
            "Accept": "application/json",
            "User-Agent": "prefetchguard-release-preflight/1.0",
        },
    )
    try:
        with urlopen(request, timeout=20) as response:
            if response.status == 200:
                raise ValueError(
                    f"{project} {version} already exists on PyPI; choose an unused version"
                )
            raise RuntimeError(
                f"unexpected PyPI response for {project} {version}: HTTP {response.status}"
            )
    except HTTPError as error:
        if error.code == 404:
            return
        raise RuntimeError(
            f"PyPI availability check failed for {project} {version}: HTTP {error.code}"
        ) from error
    except URLError as error:
        raise RuntimeError(
            f"PyPI availability check failed for {project} {version}: {error.reason}"
        ) from error


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, default=Path(__file__).resolve().parents[2])
    args = parser.parse_args()
    metadata_path = args.root / "release" / "versions.json"
    try:
        metadata = json.loads(metadata_path.read_text(encoding="utf-8"))
        version = metadata["packageVersion"]
        if not isinstance(version, str) or not version:
            raise ValueError("packageVersion must be a non-empty string")
        for project in P0_PROJECTS:
            require_version_absent(project, version)
            print(f"{project} {version}: absent from PyPI")
    except (
        OSError,
        UnicodeDecodeError,
        json.JSONDecodeError,
        KeyError,
        ValueError,
        RuntimeError,
    ) as error:
        parser.exit(1, f"{error}\n")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
