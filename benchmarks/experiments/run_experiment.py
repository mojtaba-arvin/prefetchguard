"""Paired, deterministic no-prefetch / ungoverned / governed experiment runner.

Timings measure local Python path processing and policy-evaluation overhead only.
They are not end-to-end retrieval or production service latency measurements.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import platform
import shlex
import statistics
import sys
import time
from collections import Counter, defaultdict
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Iterable

from prefetchguard_policy import EvaluationContext, evaluate_policy, parse_policy


def canonical_json(value: Any) -> bytes:
    return json.dumps(
        value, sort_keys=True, separators=(",", ":"), ensure_ascii=False, allow_nan=False
    ).encode("utf-8")


def cohort_for(seed: int, decision_id: str) -> int:
    digest = hashlib.sha256(f"{seed}:{decision_id}".encode()).hexdigest()
    return int(digest[:8], 16) % 10


def load_jsonl(path: str | Path) -> list[dict[str, Any]]:
    records = []
    for line_number, line in enumerate(Path(path).read_text(encoding="utf-8").splitlines(), 1):
        try:
            item = json.loads(line)
        except json.JSONDecodeError as exc:
            raise ValueError(f"invalid workload JSON on line {line_number}") from exc
        if not isinstance(item, dict) or not isinstance(item.get("expected"), dict):
            raise ValueError(f"invalid workload record on line {line_number}")
        if not isinstance(item.get("decisionId", item["expected"].get("decisionId")), str):
            raise ValueError(f"workload record {line_number} has no decision ID")
        records.append(item)
    if not records:
        raise ValueError("workload must contain at least one record")
    return records


def _context(record: dict[str, Any]) -> EvaluationContext:
    candidate = record["candidate"]
    runtime = record["evaluationContext"]
    costs = {
        item["resource"]: (item["amount"], item["unit"])
        for item in candidate.get("estimatedCosts", [])
    }
    return EvaluationContext(
        confidence=candidate.get("confidence"),
        resource_category=candidate.get("resourceCategory"),
        estimated_costs=costs,
        data_saver_mode=runtime.get("dataSaverMode"),
        candidate_age_ms=runtime.get("candidateAgeMs"),
    )


def _percentile(values: list[float], percentile: float) -> float:
    if not values:
        return 0.0
    ordered = sorted(values)
    index = max(0, min(len(ordered) - 1, int((len(ordered) - 1) * percentile + 0.5)))
    return round(ordered[index], 6)


def _summarize(
    records: list[dict[str, Any]],
    attempts: list[bool],
    blocked: int,
    elapsed_ms: list[float],
) -> dict[str, Any]:
    total = len(records)
    attempts_count = sum(attempts)
    useful = sum(
        1 for record, attempted in zip(records, attempts)
        if attempted and record["expected"].get("groundTruthPrefetchUseful") is True
    )
    unused = sum(
        1 for record, attempted in zip(records, attempts)
        if attempted and record["expected"].get("outcomeStatus") == "unused"
    )
    observed = sum(
        1 for record, attempted in zip(records, attempts)
        if attempted and record["expected"].get("outcomeStatus") is not None
    )
    total_useful = sum(
        1 for record in records
        if record["expected"].get("groundTruthPrefetchUseful") is True
    )
    costs: dict[str, float] = defaultdict(float)
    for record, attempted in zip(records, attempts):
        if not attempted:
            continue
        for item in record["candidate"].get("estimatedCosts", []):
            key = f'{item["resource"]}:{item["unit"]}'
            costs[key] += float(item["amount"])
    mean_latency = statistics.fmean(elapsed_ms) if elapsed_ms else 0.0
    elapsed_seconds = sum(elapsed_ms) / 1000
    return {
        "candidateCount": total,
        "prefetchAttempts": attempts_count,
        "usefulPrefetches": useful,
        "wastedPrefetches": attempts_count - useful,
        "precision": round(useful / attempts_count, 6) if attempts_count else None,
        "recall": round(useful / total_useful, 6) if total_useful else None,
        "unusedPrefetchRate": round(unused / attempts_count, 6) if attempts_count else None,
        "outcomeObservedRate": round(observed / attempts_count, 6) if attempts_count else None,
        "policyBlocks": blocked,
        "estimatedCosts": {key: round(value, 6) for key, value in sorted(costs.items())},
        "latencyMs": {
            "p50": _percentile(elapsed_ms, 0.50),
            "p95": _percentile(elapsed_ms, 0.95),
            "p99": _percentile(elapsed_ms, 0.99),
            "mean": round(mean_latency, 6),
        },
        "throughputPerSecond": round(total / elapsed_seconds, 3) if elapsed_seconds else 0.0,
    }


def run_experiment(
    records: list[dict[str, Any]],
    *,
    seed: int,
    warmup_iterations: int = 2,
    source_commit: str = "unspecified",
    include_raw_observations: bool = False,
) -> dict[str, Any]:
    if not records:
        raise ValueError("records must not be empty")
    if isinstance(warmup_iterations, bool) or not isinstance(warmup_iterations, int) or warmup_iterations < 0:
        raise ValueError("warmup_iterations must be a non-negative integer")
    decision_ids = []
    for record in records:
        expected = record.get("expected")
        if not isinstance(expected, dict) or not isinstance(expected.get("decisionId"), str):
            raise ValueError("each workload record needs expected.decisionId")
        decision_ids.append(expected["decisionId"])
    if len(set(decision_ids)) != len(decision_ids):
        raise ValueError("workload decision IDs must be unique")

    raw_observations = []

    def capture(observation: dict[str, Any]) -> None:
        if include_raw_observations:
            raw_observations.append(observation)

    # Warm-up observations are retained separately and never enter measured statistics.
    for index, record in enumerate(records[: min(warmup_iterations, len(records))]):
        started = time.perf_counter_ns()
        status = "success"
        try:
            policy = parse_policy(json.dumps(record["policy"], sort_keys=True))
            evaluate_policy(policy, _context(record))
        except Exception:
            status = "failed"
        capture({
            "sampleId": f"warmup-{index}",
            "metric": "governed_prefetch.latencyMs",
            "phase": "warmup",
            "status": status,
            "repetition": 0,
            "latencyMs": (time.perf_counter_ns() - started) / 1_000_000,
        })

    arms = {
        "no_prefetch": {"attempts": [], "blocked": 0, "elapsed": []},
        "ungoverned_prefetch": {"attempts": [], "blocked": 0, "elapsed": []},
        "governed_prefetch": {"attempts": [], "blocked": 0, "elapsed": []},
    }
    cohorts: Counter[str] = Counter()
    workload_digest = hashlib.sha256()
    for record in records:
        workload_digest.update(canonical_json(record) + b"\n")
        cohorts[str(cohort_for(seed, record["expected"]["decisionId"]))] += 1

    for record in records:
        # Paired replay: all three arms see the same synthetic request and ground truth.
        decision_id = record["expected"]["decisionId"]
        started = time.perf_counter_ns()
        arms["no_prefetch"]["attempts"].append(False)
        elapsed = (time.perf_counter_ns() - started) / 1_000_000
        arms["no_prefetch"]["elapsed"].append(elapsed)
        capture({
            "sampleId": f"{decision_id}:no-prefetch",
            "metric": "no_prefetch.latencyMs",
            "phase": "measured",
            "status": "success",
            "repetition": 0,
            "latencyMs": elapsed,
        })

        started = time.perf_counter_ns()
        arms["ungoverned_prefetch"]["attempts"].append(True)
        elapsed = (time.perf_counter_ns() - started) / 1_000_000
        arms["ungoverned_prefetch"]["elapsed"].append(elapsed)
        capture({
            "sampleId": f"{decision_id}:ungoverned-prefetch",
            "metric": "ungoverned_prefetch.latencyMs",
            "phase": "measured",
            "status": "success",
            "repetition": 0,
            "latencyMs": elapsed,
        })

        started = time.perf_counter_ns()
        status = "success"
        try:
            policy = parse_policy(json.dumps(record["policy"], sort_keys=True))
            result = evaluate_policy(policy, _context(record))
            allowed = result.result == "allow"
        except Exception:
            status = "failed"
            allowed = False
        elapsed = (time.perf_counter_ns() - started) / 1_000_000
        arms["governed_prefetch"]["attempts"].append(allowed)
        if not allowed:
            arms["governed_prefetch"]["blocked"] += 1
        arms["governed_prefetch"]["elapsed"].append(elapsed)
        capture({
            "sampleId": f"{decision_id}:governed-prefetch",
            "metric": "governed_prefetch.latencyMs",
            "phase": "measured",
            "status": status,
            "repetition": 0,
            "latencyMs": elapsed,
        })

    report_arms = {
        name: _summarize(records, data["attempts"], data["blocked"], data["elapsed"])
        for name, data in arms.items()
    }
    report = {
        "schemaVersion": "1.0.0",
        "experimentId": f"prefetchguard-ab-{seed}-{workload_digest.hexdigest()[:12]}",
        "seed": seed,
        "createdAt": datetime.now(timezone.utc).isoformat().replace("+00:00", "Z"),
        "environment": {
            "python": platform.python_version(),
            "platform": platform.platform(),
            "sourceCommit": source_commit,
        },
        "workload": {
            "sha256": workload_digest.hexdigest(),
            "records": len(records),
            "warmupIterations": min(warmup_iterations, len(records)),
            "outliersExcluded": 0,
        },
        "cohorts": dict(sorted(cohorts.items(), key=lambda item: int(item[0]))),
        "arms": report_arms,
        "limitations": [
            "All workload records and outcomes are synthetic fixtures, not production observations.",
            "The experiment is paired replay over the same records, not a randomized live deployment.",
            "Latency measures local Python path processing and policy evaluation only; it excludes retrieval, network, storage and model time.",
            "Resource totals are supplied estimates from the fixture, not measured CPU, memory, network or token consumption.",
            "No outliers or missing outcomes are silently removed; precision and recall denominators are explicit.",
            "Results do not establish causal effects or production performance guarantees.",
        ],
    }
    if include_raw_observations:
        report["rawObservations"] = raw_observations
    return report


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--workload", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--seed", type=int, default=42)
    parser.add_argument("--warmup-iterations", type=int, default=2)
    parser.add_argument("--source-commit", default=os.environ.get("GITHUB_SHA", "unspecified"))
    parser.add_argument("--bundle-dir", type=Path)
    parser.add_argument("--supersedes-manifest", type=Path)
    parser.add_argument("--correction-reason")
    parser.add_argument("--hypothesis", default="Policy gating reduces disallowed speculative attempts relative to ungoverned prefetch.")
    parser.add_argument("--baseline", default="paired no-prefetch and ungoverned-prefetch arms")
    parser.add_argument("--workload-id", default=None)
    args = parser.parse_args(argv)
    if (args.supersedes_manifest is not None or args.correction_reason is not None) and args.bundle_dir is None:
        parser.error("--supersedes-manifest and --correction-reason require --bundle-dir")
    if (args.supersedes_manifest is None) != (args.correction_reason is None):
        parser.error("--supersedes-manifest and --correction-reason must be provided together")
    records = load_jsonl(args.workload)
    started_at = datetime.now(timezone.utc).isoformat().replace("+00:00", "Z")
    report = run_experiment(
        records,
        seed=args.seed,
        warmup_iterations=args.warmup_iterations,
        source_commit=args.source_commit,
        include_raw_observations=args.bundle_dir is not None,
    )
    bundle_result = None
    if args.bundle_dir is not None:
        sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "validation"))
        from create_result_bundle import create_bundle

        raw_observations = report.pop("rawObservations")
        metric_names = [
            "no_prefetch.latencyMs",
            "ungoverned_prefetch.latencyMs",
            "governed_prefetch.latencyMs",
        ]
        bundle_result = create_bundle(
            bundle_dir=args.bundle_dir,
            raw_observations=raw_observations,
            details=report,
            configuration={
                "seed": args.seed,
                "warmupIterations": min(args.warmup_iterations, len(records)),
                "workloadFile": args.workload.name,
            },
            workload_bytes=args.workload.read_bytes(),
            generator_bytes=(
                Path(__file__).resolve().parents[1] / "fixtures" / "erp" / "generate.py"
            ).read_bytes(),
            generator_filename="generate_erp_fixture.py",
            source_commit=args.source_commit,
            experiment_name="prefetchguard-comparative-experiment",
            hypothesis=args.hypothesis,
            baseline=args.baseline,
            workload_id=args.workload_id or args.workload.stem,
            command=shlex.join(sys.argv),
            started_at=started_at,
            repetitions=1,
            samples_per_repetition=3 * len(records),
            overall_evidence="synthetic_fixture",
            metric_evidence_classes={
                **{name: "measured" for name in metric_names},
                "groundTruth": "synthetic_fixture",
                "estimatedCosts": "estimated",
            },
            metric_units={name: "ms" for name in metric_names},
            limitations=report["limitations"],
            supersedes_manifest=args.supersedes_manifest,
            correction_reason=args.correction_reason,
        )
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(
        json.dumps(report, sort_keys=True, indent=2, allow_nan=False) + "\n",
        encoding="utf-8",
    )
    print(json.dumps({
        "experimentId": report["experimentId"],
        "records": report["workload"]["records"],
        "report": str(args.output),
        "bundle": str(args.bundle_dir) if args.bundle_dir is not None else None,
        "bundleValid": bundle_result["valid"] if bundle_result is not None else None,
        "governed": report["arms"]["governed_prefetch"],
    }, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
