#!/usr/bin/env python3
"""Validate a human-authored prefetchguard branch name."""

from __future__ import annotations

import argparse
import re
import sys

BRANCH_PATTERN = re.compile(
    r"^(main|(feat|fix|test|docs|refactor|perf|ci|build|chore|audit|quality|security)/"
    r"issue-[0-9]+-[a-z0-9]+(-[a-z0-9]+)*)$"
)


def validate_branch_name(branch: str) -> bool:
    """Return whether branch fully matches the canonical human branch contract."""
    return isinstance(branch, str) and BRANCH_PATTERN.fullmatch(branch) is not None


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--branch", required=True, help="exact branch ref name to validate")
    args = parser.parse_args()

    if not validate_branch_name(args.branch):
        print(
            "invalid branch name; expected main or "
            "<feat|fix|test|docs|refactor|perf|ci|build|chore|audit|quality|security>/"
            "issue-<number>-<lowercase-kebab-slug>",
            file=sys.stderr,
        )
        return 1

    print(f"valid branch name: {args.branch}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
