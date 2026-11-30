"""CLI for OSS audit verification and export-before-delete retention."""

from __future__ import annotations

import argparse
import json
from pathlib import Path

from .audit import (
    SQLiteEventRetentionStore,
    export_before_delete,
    verify_jsonl,
)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)

    verify = commands.add_parser("verify", help="verify a JSONL export and manifest")
    verify.add_argument("jsonl", type=Path)
    verify.add_argument("--manifest", type=Path, required=True)

    prune = commands.add_parser(
        "export-and-prune",
        help="export and verify old collector events before deleting them",
    )
    prune.add_argument("--database", required=True)
    prune.add_argument("--before", required=True, help="RFC 3339 retention cutoff")
    prune.add_argument("--jsonl", type=Path, required=True)
    prune.add_argument("--manifest", type=Path, required=True)
    prune.add_argument("--limit", type=int, default=10_000)
    prune.add_argument("--overwrite", action="store_true")

    args = parser.parse_args()
    if args.command == "verify":
        result = verify_jsonl(
            args.jsonl.read_text(encoding="utf-8"),
            json.loads(args.manifest.read_text(encoding="utf-8")),
        )
        print(json.dumps(result, sort_keys=True))
        return 0 if result["valid"] else 1

    store = SQLiteEventRetentionStore(args.database)
    try:
        result = export_before_delete(
            store,
            cutoff=args.before,
            jsonl_path=args.jsonl,
            manifest_path=args.manifest,
            limit=args.limit,
            overwrite=args.overwrite,
        )
        print(json.dumps(result, sort_keys=True))
        return 0
    finally:
        store.close()


if __name__ == "__main__":
    raise SystemExit(main())
