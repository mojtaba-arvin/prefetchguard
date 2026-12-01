"""Resolve a safe release publication action without ever moving an existing tag."""

from __future__ import annotations

import argparse


def resolve_publish_action(
    *,
    current_sha: str,
    tag_exists: bool,
    tag_sha: str,
    release_exists: bool,
) -> str:
    """Return create/upload, rejecting inconsistent or mismatched existing releases."""
    if tag_exists:
        if not tag_sha:
            raise ValueError("remote release tag exists but its commit could not be resolved")
        if tag_sha != current_sha:
            raise ValueError("existing release tag points at a different commit")
        return "upload" if release_exists else "create"

    if tag_sha:
        raise ValueError("tag SHA was supplied although the remote tag does not exist")
    if release_exists:
        raise ValueError("GitHub release exists but its remote tag could not be found")
    return "create"


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--current-sha", required=True)
    parser.add_argument("--tag-exists", choices=("true", "false"), required=True)
    parser.add_argument("--tag-sha", default="")
    parser.add_argument("--release-exists", choices=("true", "false"), required=True)
    args = parser.parse_args()

    try:
        action = resolve_publish_action(
            current_sha=args.current_sha,
            tag_exists=args.tag_exists == "true",
            tag_sha=args.tag_sha,
            release_exists=args.release_exists == "true",
        )
    except ValueError as exc:
        parser.error(str(exc))
    print(action)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
