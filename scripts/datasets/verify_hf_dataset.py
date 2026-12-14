#!/usr/bin/env python3
"""Independently verify a downloaded Hugging Face dataset snapshot."""

from __future__ import annotations

import argparse
import hashlib
import json
import subprocess
import sys
import tempfile
from pathlib import Path
from typing import Any

EXPECTED_SCENARIOS = {
    "allow_hit",
    "low_confidence_deny",
    "sensitive_resource_deny",
    "data_saver_budget_deny",
    "cache_miss",
    "unused_prefetch",
    "stale_candidate",
    "cancelled",
    "adapter_failure",
}
REQUIRED_FILES = {
    "README.md",
    "LICENSE",
    "data/train.jsonl",
    "schema/workload-record.schema.json",
    "generation/generate.py",
    "generation/README.md",
    "provenance/manifest.json",
}


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def verify(root: Path) -> dict[str, Any]:
    manifest_path = root / "provenance/manifest.json"
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    if manifest.get("classification") != (
        "fixture-derived synthetic data; not empirical production evidence"
    ):
        raise ValueError("unexpected dataset classification")

    declared = set(manifest.get("files", {}))
    if declared != REQUIRED_FILES - {"provenance/manifest.json"}:
        raise ValueError(f"manifest file allowlist mismatch: {sorted(declared)}")

    for relative, metadata in manifest["files"].items():
        path = root / relative
        if not path.is_file():
            raise ValueError(f"manifest file is missing: {relative}")
        if path.stat().st_size != metadata["bytes"]:
            raise ValueError(f"byte-size mismatch: {relative}")
        if sha256(path) != metadata["sha256"]:
            raise ValueError(f"SHA-256 mismatch: {relative}")

    schema = json.loads(
        (root / "schema/workload-record.schema.json").read_text(encoding="utf-8")
    )
    try:
        from jsonschema import Draft202012Validator, FormatChecker
    except ImportError as exc:
        raise RuntimeError("jsonschema is required for dataset read-back verification") from exc
    Draft202012Validator.check_schema(schema)
    validator = Draft202012Validator(schema, format_checker=FormatChecker())

    data_path = root / "data/train.jsonl"
    raw = data_path.read_bytes()
    records = [json.loads(line) for line in raw.decode("utf-8").splitlines() if line.strip()]
    if len(records) != 9:
        raise ValueError(f"expected 9 records, found {len(records)}")

    scenarios: set[str] = set()
    for index, record in enumerate(records, start=1):
        validator.validate(record)
        if record.get("entity", {}).get("synthetic") is not True:
            raise ValueError(f"record {index} is not marked synthetic")
        scenarios.add(record["scenario"])
    if scenarios != EXPECTED_SCENARIOS:
        raise ValueError(f"scenario coverage mismatch: {sorted(scenarios)}")

    generation = manifest["generation"]
    if generation.get("count") != len(records) or generation.get("seed") != 42:
        raise ValueError("generation metadata does not match the downloaded records")
    if generation.get("fixtureSchemaVersion") != records[0].get("fixtureSchemaVersion"):
        raise ValueError("fixture schema version mismatch")
    if sorted(generation.get("scenarios", [])) != sorted(EXPECTED_SCENARIOS):
        raise ValueError("manifest scenario list mismatch")

    with tempfile.TemporaryDirectory() as temporary:
        regenerated = Path(temporary) / "regenerated.jsonl"
        subprocess.run(
            [
                sys.executable,
                str(root / "generation/generate.py"),
                "--count",
                "9",
                "--seed",
                "42",
                "--output",
                str(regenerated),
            ],
            check=True,
            capture_output=True,
            text=True,
        )
        if regenerated.read_bytes() != raw:
            raise ValueError("downloaded JSONL is not reproducible from the published generator")

    return {
        "records": len(records),
        "scenarios": sorted(scenarios),
        "sourceCommit": manifest["source"]["commit"],
        "verifiedFiles": len(manifest["files"]),
        "reproducible": True,
    }


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--dataset-dir", type=Path, required=True)
    args = parser.parse_args()
    result = verify(args.dataset_dir.resolve())
    print(json.dumps(result, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
