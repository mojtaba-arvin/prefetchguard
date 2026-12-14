#!/usr/bin/env python3
"""Independently verify a downloaded Hugging Face dataset snapshot."""

from __future__ import annotations

import argparse
import collections
import hashlib
import json
import subprocess
import sys
import tempfile
from pathlib import Path
from typing import Any

EXPECTED_SCENARIOS = {
    "allow_hit": ("allow", "hit", True),
    "low_confidence_deny": ("deny", None, False),
    "sensitive_resource_deny": ("deny", None, False),
    "data_saver_budget_deny": ("deny", None, False),
    "cache_miss": ("allow", "miss", False),
    "unused_prefetch": ("allow", "unused", False),
    "stale_candidate": ("deny", None, False),
    "cancelled": ("allow", "cancelled", False),
    "adapter_failure": ("allow", "failed", False),
}
REQUIRED_FILES = {
    "README.md",
    "LICENSE",
    "data/train.jsonl",
    "schema/workload-record.schema.json",
    "generation/generate.py",
    "generation/README.md",
    "provenance/manifest.json",
    "docs/versioning.md",
    "docs/schema-evolution.md",
    "docs/data-quality-and-benchmarks.md",
    "docs/operations-and-governance.md",
    "dataset-version.json",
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

    dataset_version = json.loads((root / "dataset-version.json").read_text(encoding="utf-8"))
    schema = json.loads((root / "schema/workload-record.schema.json").read_text(encoding="utf-8"))
    schema_version = schema.get("$id", "").rsplit(":", 1)[-1]
    if dataset_version.get("schemaVersion") != schema_version:
        raise ValueError("dataset release metadata and schema version do not match")
    if dataset_version.get("recordCount") != 9:
        raise ValueError("dataset release metadata record count mismatch")
    try:
        from jsonschema import Draft202012Validator, FormatChecker
    except ImportError as exc:
        raise RuntimeError("jsonschema is required for dataset read-back verification") from exc
    Draft202012Validator.check_schema(schema)
    validator = Draft202012Validator(schema, format_checker=FormatChecker())

    data_path = root / "data/train.jsonl"
    raw = data_path.read_bytes()
    records = [json.loads(line) for line in raw.decode("utf-8").splitlines() if line.strip()]
    if len(records) != len(EXPECTED_SCENARIOS):
        raise ValueError(f"expected {len(EXPECTED_SCENARIOS)} records, found {len(records)}")

    scenario_counts = collections.Counter()
    decision_counts = collections.Counter()
    outcome_counts = collections.Counter()
    entity_ids: set[str] = set()
    candidate_ids: set[str] = set()
    decision_ids: set[str] = set()

    for index, record in enumerate(records, start=1):
        validator.validate(record)
        scenario = record["scenario"]
        if scenario not in EXPECTED_SCENARIOS:
            raise ValueError(f"unexpected scenario in record {index}: {scenario}")
        if record.get("entity", {}).get("synthetic") is not True:
            raise ValueError(f"record {index} is not marked synthetic")
        if record.get("seed") != 42:
            raise ValueError(f"unexpected seed in record {index}")
        expected = record["expected"]
        actual_invariant = (
            expected["result"],
            expected["outcomeStatus"],
            expected["groundTruthPrefetchUseful"],
        )
        if actual_invariant != EXPECTED_SCENARIOS[scenario]:
            raise ValueError(
                f"scenario invariant mismatch for {scenario}: "
                f"expected {EXPECTED_SCENARIOS[scenario]}, got {actual_invariant}"
            )

        for value, seen, label in (
            (record["entity"]["id"], entity_ids, "entity"),
            (record["candidate"]["candidateId"], candidate_ids, "candidate"),
            (expected["decisionId"], decision_ids, "decision"),
        ):
            if value in seen:
                raise ValueError(f"duplicate {label} identifier: {value}")
            seen.add(value)

        scenario_counts[scenario] += 1
        decision_counts[expected["result"]] += 1
        outcome_counts[str(expected["outcomeStatus"])] += 1

    if set(scenario_counts) != set(EXPECTED_SCENARIOS):
        raise ValueError(f"scenario coverage mismatch: {sorted(scenario_counts)}")
    if any(count != 1 for count in scenario_counts.values()):
        raise ValueError(f"expected exactly one record per scenario: {dict(scenario_counts)}")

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
        "scenarios": dict(sorted(scenario_counts.items())),
        "decisions": dict(sorted(decision_counts.items())),
        "outcomes": dict(sorted(outcome_counts.items())),
        "uniqueEntityIds": len(entity_ids),
        "uniqueCandidateIds": len(candidate_ids),
        "uniqueDecisionIds": len(decision_ids),
        "sourceCommit": manifest["source"]["commit"],
        "verifiedFiles": len(manifest["files"]),
        "reproducible": True,
        "classification": "synthetic fixture integrity; not empirical benchmark evidence",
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
