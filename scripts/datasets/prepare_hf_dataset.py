#!/usr/bin/env python3
"""Build a minimal, validated Hugging Face dataset staging directory."""

from __future__ import annotations

import argparse
import hashlib
import json
import shutil
import subprocess
import sys
from pathlib import Path
from typing import Any

SCENARIOS = {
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
SOURCE_FILES = {
    "schema/workload-record.schema.json": "benchmarks/fixtures/erp/workload-record.schema.json",
    "generation/generate.py": "benchmarks/fixtures/erp/generate.py",
    "LICENSE": "LICENSE",
    "docs/versioning.md": "docs/huggingface-dataset-engineering/versioning.md",
    "docs/schema-evolution.md": "docs/huggingface-dataset-engineering/schema-evolution.md",
    "docs/data-quality-and-benchmarks.md": (
        "docs/huggingface-dataset-engineering/data-quality-and-benchmarks.md"
    ),
    "docs/operations-and-governance.md": (
        "docs/huggingface-dataset-engineering/operations-and-governance.md"
    ),
    "dataset-version.json": "datasets/huggingface/dataset-version.json",
}
DATASET_ID = "mojtaba-arvin/prefetchguard-synthetic-erp-prefetch-workload"
EXPECTED_CONTRACTS = {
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


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def validate_records(root: Path, records: list[dict[str, Any]]) -> None:
    try:
        from jsonschema import Draft202012Validator, FormatChecker
    except ImportError as exc:
        raise RuntimeError("Install jsonschema==4.25.1 before preparing the dataset") from exc

    workload_schema = json.loads(
        (root / "benchmarks/fixtures/erp/workload-record.schema.json").read_text(encoding="utf-8")
    )
    policy_schema = json.loads(
        (root / "schemas/policy/policy-document.schema.json").read_text(encoding="utf-8")
    )
    Draft202012Validator.check_schema(workload_schema)
    Draft202012Validator.check_schema(policy_schema)
    workload_validator = Draft202012Validator(workload_schema, format_checker=FormatChecker())
    policy_validator = Draft202012Validator(policy_schema, format_checker=FormatChecker())

    observed: set[str] = set()
    identifiers = {"entity": set(), "candidate": set(), "decision": set()}
    for index, record in enumerate(records, start=1):
        workload_validator.validate(record)
        policy_validator.validate(record["policy"])
        if record.get("entity", {}).get("synthetic") is not True:
            raise ValueError(f"record {index} is not explicitly synthetic")
        scenario = record["scenario"]
        expected = record["expected"]
        actual_contract = (
            expected["result"],
            expected["outcomeStatus"],
            expected["groundTruthPrefetchUseful"],
        )
        if EXPECTED_CONTRACTS.get(scenario) != actual_contract:
            raise ValueError(f"scenario outcome invariant mismatch for {scenario}")
        for label, value in (
            ("entity", record["entity"]["id"]),
            ("candidate", record["candidate"]["candidateId"]),
            ("decision", expected["decisionId"]),
        ):
            if value in identifiers[label]:
                raise ValueError(f"duplicate {label} identifier: {value}")
            identifiers[label].add(value)
        observed.add(scenario)
    if observed != SCENARIOS:
        raise ValueError(
            f"scenario coverage mismatch: expected {sorted(SCENARIOS)}, got {sorted(observed)}"
        )


def dataset_card(source_sha: str) -> str:
    return f"""---
license: mit
pretty_name: PrefetchGuard Synthetic ERP Prefetch Workload
size_categories:
  - n<1K
tags:
  - synthetic
  - synthetic-data
  - erp
  - prefetchguard
  - policy-evaluation
  - workload
  - jsonl
configs:
  - config_name: default
    data_files:
      - split: train
        path: data/train.jsonl
---

# PrefetchGuard Synthetic ERP Prefetch Workload

A deterministic, entirely synthetic ERP-style workload for testing and evaluating policy-driven
prefetch decisions, expected outcomes, and failure scenarios.

> **Scope:** This release contains the repository's 9-record CI fixture. It is a compact,
> schema-backed test set—not a measured performance benchmark, production ERP export, or
> evidence of real-world model accuracy.

## Dataset contents

- Dataset version: 1.0.0
- Records: 9
- Schema version: 1.0.0
- Generator seed: 42
- Format: JSON Lines
- Privacy: synthetic records only; no customer, personal, or real enterprise records

## Scenario coverage

One record per scenario: `allow_hit`, `low_confidence_deny`, `sensitive_resource_deny`,
`data_saver_budget_deny`, `cache_miss`, `unused_prefetch`, `stale_candidate`, `cancelled`,
and `adapter_failure`.

## Load

```python
from datasets import load_dataset

dataset = load_dataset("{DATASET_ID}")
print(dataset["train"][0])
```

## Reproduce

From the root of the source repository:

```bash
python benchmarks/fixtures/erp/generate.py --count 9 --seed 42 --output data/train.jsonl
```

The same generator version, seed, and count produce byte-identical output. The publication workflow
regenerates the JSONL from source and validates each record against the workload and policy JSON
Schemas before upload.

## Engineering and operations

- [Dataset versioning](docs/versioning.md)
- [Schema evolution](docs/schema-evolution.md)
- [Data quality and benchmark policy](docs/data-quality-and-benchmarks.md)
- [Consumer, recovery, monitoring, and governance](docs/operations-and-governance.md)

## Interpretation and limitations

The `expected` fields and `groundTruthPrefetchUseful` label are synthetic fixture expectations, not
observed production outcomes, measured user value, or real-world prefetch quality. No external
dataset or live ERP system is used.

## Provenance

- Source repository: https://github.com/mojtaba-arvin/prefetchguard
- Source commit: `{source_sha}`
- Fixture: `benchmarks/fixtures/erp/ci.jsonl`
- Generator: `benchmarks/fixtures/erp/generate.py`
- Schema: `benchmarks/fixtures/erp/workload-record.schema.json`
- Machine-readable file hashes and generation parameters: `provenance/manifest.json`

## License

MIT. See [LICENSE](LICENSE), copied from the source repository.
"""


def prepare(root: Path, output: Path, source_sha: str) -> dict[str, Any]:
    fixture = root / "benchmarks/fixtures/erp/ci.jsonl"
    generator = root / "benchmarks/fixtures/erp/generate.py"
    generated = subprocess.run(
        [sys.executable, str(generator), "--count", "9", "--seed", "42"],
        check=True,
        capture_output=True,
        text=True,
    ).stdout
    checked_in = fixture.read_text(encoding="utf-8")
    if generated != checked_in:
        raise ValueError("checked-in ci.jsonl differs from deterministic generator output")

    records = [json.loads(line) for line in generated.splitlines() if line.strip()]
    if len(records) != 9:
        raise ValueError(f"expected exactly 9 records, got {len(records)}")
    validate_records(root, records)

    if output.exists():
        shutil.rmtree(output)
    (output / "data").mkdir(parents=True)
    (output / "schema").mkdir()
    (output / "generation").mkdir()
    (output / "provenance").mkdir()

    (output / "data/train.jsonl").write_text(generated, encoding="utf-8")
    for destination, source in SOURCE_FILES.items():
        target = output / destination
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(root / source, target)
    (output / "README.md").write_text(dataset_card(source_sha), encoding="utf-8")
    (output / "generation/README.md").write_text(
        f"""# Generation and provenance

This directory contains the deterministic generator copied from the canonical PrefetchGuard source.

- Repository: https://github.com/mojtaba-arvin/prefetchguard
- Source commit: `{source_sha}`
- Generator path: `benchmarks/fixtures/erp/generate.py`
- Schema path: `benchmarks/fixtures/erp/workload-record.schema.json`

Reproduce the included fixture from the source repository root:

```bash
python benchmarks/fixtures/erp/generate.py --count 9 --seed 42 --output data/train.jsonl
```

The nine records are synthetic test fixtures. Expected decisions and outcome labels are generated
by the fixture and are not empirical observations.
""",
        encoding="utf-8",
    )

    files = sorted(
        path
        for path in output.rglob("*")
        if path.is_file() and path.relative_to(output).as_posix() != "provenance/manifest.json"
    )
    manifest = {
        "dataset": DATASET_ID,
        "source": {
            "repository": "https://github.com/mojtaba-arvin/prefetchguard",
            "commit": source_sha,
            "fixture": "benchmarks/fixtures/erp/ci.jsonl",
            "generator": "benchmarks/fixtures/erp/generate.py",
            "schema": "benchmarks/fixtures/erp/workload-record.schema.json",
        },
        "generation": {
            "count": len(records),
            "seed": 42,
            "fixtureSchemaVersion": records[0]["fixtureSchemaVersion"],
            "scenarios": sorted({record["scenario"] for record in records}),
        },
        "classification": "fixture-derived synthetic data; not empirical production evidence",
        "files": {
            path.relative_to(output).as_posix(): {
                "sha256": sha256(path),
                "bytes": path.stat().st_size,
            }
            for path in files
        },
    }
    (output / "provenance/manifest.json").write_text(
        json.dumps(manifest, indent=2, sort_keys=True) + "\n", encoding="utf-8"
    )
    return manifest


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--root", type=Path, default=Path.cwd())
    parser.add_argument("--output-dir", type=Path, required=True)
    parser.add_argument("--source-sha", required=True)
    args = parser.parse_args()
    if not args.source_sha or len(args.source_sha) != 40:
        parser.error("--source-sha must be a full 40-character Git commit SHA")
    manifest = prepare(args.root.resolve(), args.output_dir.resolve(), args.source_sha)
    print(
        json.dumps(
            {
                "records": manifest["generation"]["count"],
                "scenarios": manifest["generation"]["scenarios"],
                "sourceCommit": args.source_sha,
                "files": len(manifest["files"]),
            },
            sort_keys=True,
        )
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
