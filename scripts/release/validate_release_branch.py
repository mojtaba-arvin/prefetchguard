"""Validate that a release branch follows the canonical issue-linked branch contract."""

from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "scripts"))

from validate_branch_name import validate_branch_name  # noqa: E402


def release_version_slug(version: str) -> str:
    """Normalize a package version into the lowercase kebab-case branch slug."""
    return re.sub(r"[^a-z0-9]+", "-", version.lower()).strip("-")


def validate_release_branch(branch: str, package_version: str) -> bool:
    """Accept only a canonical issue branch whose version slug matches metadata."""
    if not validate_branch_name(branch):
        return False
    match = re.fullmatch(
        r"build/issue-[0-9]+-release-v(?P<version>[a-z0-9]+(?:-[a-z0-9]+)*)",
        branch,
    )
    return match is not None and match.group("version") == release_version_slug(
        package_version
    )


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--branch", required=True, help="exact release branch ref")
    parser.add_argument("--root", type=Path, default=ROOT)
    args = parser.parse_args()

    try:
        metadata = json.loads(
            (args.root / "release" / "versions.json").read_text(encoding="utf-8")
        )
    except (OSError, UnicodeDecodeError, json.JSONDecodeError) as exc:
        print("release/versions.json must be valid UTF-8 JSON", file=sys.stderr)
        return 1

    version = metadata.get("packageVersion")
    if not isinstance(version, str) or not version:
        print("packageVersion must be a non-empty string", file=sys.stderr)
        return 1
    if not validate_release_branch(args.branch, version):
        expected = release_version_slug(version)
        print(
            "invalid release branch; expected "
            f"build/issue-<number>-release-v{expected} "
            "(canonical issue-linked kebab-case branch)",
            file=sys.stderr,
        )
        return 1

    print(f"valid release branch: {args.branch} for package version {version}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
