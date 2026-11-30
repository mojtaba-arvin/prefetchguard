"""Reproducible local Python policy-evaluator overhead benchmark."""

from __future__ import annotations

import argparse
import json
import os
import platform
import shlex
import statistics
import sys
import time
import tracemalloc
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Callable

from prefetchguard_policy import EvaluationContext, evaluate_policy, parse_policy


def make_policy(rule_count: int) -> dict[str, Any]:
    rules = []
    for index in range(rule_count):
        rules.append({
            "id": f"benchmark-no-match-{index:03d}",
            "priority": index,
            "enabled": True,
            "when": {"resourceCategories": ["never_match"]},
            "then": {"result": "deny", "reasonCode": "benchmark_rule"},
        })
    rules.append({
        "id": "benchmark-allow",
        "priority": 1000,
        "enabled": True,
        "when": {
            "minConfidence": 0.8,
            "resourceCategories": ["public_catalog"],
            "dataSaverMode": False,
        },
        "then": {"result": "allow", "reasonCode": "prefetch_within_policy"},
    })
    return {
        "schemaVersion": "1.0.0",
        "policyId": "performance-benchmark",
        "version": "1",
        "defaultAction": "defer",
        "rules": rules,
    }


def percentile(values: list[float], fraction: float) -> float:
    ordered = sorted(values)
    index = max(0, min(len(ordered) - 1, int((len(ordered) - 1) * fraction + 0.5)))
    return round(ordered[index], 6)


def measure(
    operation: Callable[[], Any],
    *,
    iterations: int,
    repetitions: int,
    warmup_iterations: int,
    metric_name: str = "latencyMs",
    sample_id_prefix: str = "sample",
    include_raw_observations: bool = False,
) -> dict[str, Any]:
    raw_observations = []
    for index in range(warmup_iterations):
        started = time.perf_counter_ns()
        status = "success"
        try:
            operation()
        except Exception:
            status = "failed"
        if include_raw_observations:
            raw_observations.append({
                "sampleId": f"{sample_id_prefix}:warmup:{index}",
                "metric": metric_name,
                "phase": "warmup",
                "status": status,
                "repetition": 0,
                "latencyMs": (time.perf_counter_ns() - started) / 1_000_000,
            })

    successful_samples = []
    errors = 0
    attempted = 0
    elapsed_total = 0.0
    cpu_total = 0.0
    for repetition in range(repetitions):
        started = time.perf_counter_ns()
        cpu_started = time.process_time_ns()
        for iteration in range(iterations):
            attempted += 1
            one_started = time.perf_counter_ns()
            one_cpu_started = time.process_time_ns()
            status = "success"
            try:
                operation()
            except Exception:
                errors += 1
                status = "failed"
            latency_ms = (time.perf_counter_ns() - one_started) / 1_000_000
            cpu_ms = (time.process_time_ns() - one_cpu_started) / 1_000_000
            if status == "success":
                successful_samples.append(latency_ms)
            if include_raw_observations:
                raw_observations.append({
                    "sampleId": f"{sample_id_prefix}:rep-{repetition}:sample-{iteration}",
                    "metric": metric_name,
                    "phase": "measured",
                    "status": status,
                    "repetition": repetition,
                    "latencyMs": latency_ms,
                    "resourceUse": {"cpuMs": cpu_ms},
                })
        cpu_total += (time.process_time_ns() - cpu_started) / 1_000_000
        elapsed_total += (time.perf_counter_ns() - started) / 1_000_000_000

    tracemalloc.start()
    try:
        operation()
        _, peak_memory = tracemalloc.get_traced_memory()
    finally:
        tracemalloc.stop()

    mean = statistics.fmean(successful_samples) if successful_samples else 0.0
    report = {
        "samples": attempted,
        "errors": errors,
        "latencyMs": {
            "p50": percentile(successful_samples, 0.50) if successful_samples else 0.0,
            "p95": percentile(successful_samples, 0.95) if successful_samples else 0.0,
            "p99": percentile(successful_samples, 0.99) if successful_samples else 0.0,
            "mean": round(mean, 6),
        },
        "throughputPerSecond": (
            round(len(successful_samples) / elapsed_total, 3) if elapsed_total else 0.0
        ),
        "cpuMs": round(cpu_total, 6),
        "peakMemoryBytes": peak_memory,
        "varianceMs2": (
            round(statistics.pvariance(successful_samples), 9)
            if len(successful_samples) > 1
            else 0.0
        ),
    }
    if include_raw_observations:
        report["rawObservations"] = raw_observations
    return report

def run_benchmark(
    *,
    iterations: int = 10000,
    repetitions: int = 5,
    warmup_iterations: int = 1000,
    policy_complexities: tuple[int, ...] = (0, 1, 8, 32),
    source_commit: str = "unspecified",
    include_raw_observations: bool = False,
) -> dict[str, Any]:
    if isinstance(iterations, bool) or not isinstance(iterations, int) or iterations < 1:
        raise ValueError("iterations must be positive")
    if isinstance(repetitions, bool) or not isinstance(repetitions, int) or repetitions < 1:
        raise ValueError("repetitions must be positive")
    if isinstance(warmup_iterations, bool) or not isinstance(warmup_iterations, int) or warmup_iterations < 0:
        raise ValueError("warmup_iterations must be non-negative")
    if not policy_complexities or any(
        isinstance(value, bool) or not isinstance(value, int) or value < 0
        for value in policy_complexities
    ):
        raise ValueError("policy_complexities must contain non-negative integers")

    context = EvaluationContext(
        confidence=0.95,
        resource_category="public_catalog",
        data_saver_mode=False,
    )
    profiles = []
    raw_observations = []
    for complexity in policy_complexities:
        policy_document = make_policy(complexity)
        policy_text = json.dumps(policy_document, sort_keys=True, separators=(",", ":"))
        policy = parse_policy(policy_text)
        payload_bytes = len(policy_text.encode("utf-8"))

        baseline_metric = f"complexity_{complexity}.baseline.latencyMs"
        governed_metric = f"complexity_{complexity}.governed.latencyMs"
        baseline = measure(
            lambda: "allow",
            iterations=iterations,
            repetitions=repetitions,
            warmup_iterations=warmup_iterations,
            metric_name=baseline_metric,
            sample_id_prefix=f"complexity-{complexity}-baseline",
            include_raw_observations=include_raw_observations,
        )
        governed = measure(
            lambda: evaluate_policy(policy, context),
            iterations=iterations,
            repetitions=repetitions,
            warmup_iterations=warmup_iterations,
            metric_name=governed_metric,
            sample_id_prefix=f"complexity-{complexity}-governed",
            include_raw_observations=include_raw_observations,
        )
        if include_raw_observations:
            raw_observations.extend(baseline.pop("rawObservations"))
            raw_observations.extend(governed.pop("rawObservations"))
        baseline_mean = baseline["latencyMs"]["mean"]
        governed_mean = governed["latencyMs"]["mean"]
        overhead = (
            round((governed_mean - baseline_mean) / baseline_mean * 100, 6)
            if baseline_mean > 0
            else None
        )
        profiles.append({
            "ruleCount": complexity + 1,
            "payloadBytes": payload_bytes,
            "baseline": baseline,
            "governed": governed,
            "overheadPercent": overhead,
        })

    report = {
        "schemaVersion": "1.0.0",
        "createdAt": datetime.now(timezone.utc).isoformat().replace("+00:00", "Z"),
        "environment": {
            "python": platform.python_version(),
            "platform": platform.platform(),
            "processor": platform.processor() or "unknown",
            "cpuCount": os.cpu_count() or 1,
            "sourceCommit": source_commit,
        },
        "config": {
            "iterations": iterations,
            "repetitions": repetitions,
            "warmupIterations": warmup_iterations,
            "policyComplexities": list(policy_complexities),
        },
        "profiles": profiles,
        "limitations": [
            "The baseline is a local no-op branch and governed measurements are local Python policy-evaluator calls.",
            "This is not end-to-end request, retrieval, network, storage or model latency.",
            "Peak memory is traced Python allocation for one operation, not process RSS or total service memory.",
            "CPU time and throughput are local runner measurements and vary with hardware, load, interpreter and instrumentation.",
            "The benchmark uses synthetic policies and a fixed in-memory context; it does not represent a production workload.",
            "Overhead is computed against a very small no-op baseline and may be unstable when the baseline approaches timer resolution.",
            "The 5 percent overhead and 1000 decisions/second values are targets, not acceptance assertions or demonstrated guarantees.",
        ],
    }
    if include_raw_observations:
        report["rawObservations"] = raw_observations
    return report


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--iterations", type=int, default=10000)
    parser.add_argument("--repetitions", type=int, default=5)
    parser.add_argument("--warmup-iterations", type=int, default=1000)
    parser.add_argument("--complexities", default="0,1,8,32")
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--source-commit", default=os.environ.get("GITHUB_SHA", "unspecified"))
    parser.add_argument("--bundle-dir", type=Path)
    parser.add_argument("--supersedes-manifest", type=Path)
    parser.add_argument("--correction-reason")
    parser.add_argument("--hypothesis", default="Policy evaluator overhead remains bounded as synthetic policy complexity increases.")
    parser.add_argument("--baseline", default="local no-op branch")
    parser.add_argument("--workload-id", default="synthetic-policy-complexity")
    args = parser.parse_args(argv)
    if (args.supersedes_manifest is not None or args.correction_reason is not None) and args.bundle_dir is None:
        parser.error("--supersedes-manifest and --correction-reason require --bundle-dir")
    if (args.supersedes_manifest is None) != (args.correction_reason is None):
        parser.error("--supersedes-manifest and --correction-reason must be provided together")
    try:
        complexities = tuple(int(value) for value in args.complexities.split(","))
        started_at = datetime.now(timezone.utc).isoformat().replace("+00:00", "Z")
        report = run_benchmark(
            iterations=args.iterations,
            repetitions=args.repetitions,
            warmup_iterations=args.warmup_iterations,
            policy_complexities=complexities,
            source_commit=args.source_commit,
            include_raw_observations=args.bundle_dir is not None,
        )
        bundle_result = None
        if args.bundle_dir is not None:
            sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "validation"))
            from create_result_bundle import create_bundle

            raw_observations = report.pop("rawObservations")
            metric_names = [
                f"complexity_{complexity}.{arm}.latencyMs"
                for complexity in complexities
                for arm in ("baseline", "governed")
            ]
            workload = {
                "kind": "synthetic-policy-complexity",
                "context": {
                    "confidence": 0.95,
                    "resourceCategory": "public_catalog",
                    "dataSaverMode": False,
                },
                "profiles": [
                    {"complexity": complexity, "policy": make_policy(complexity)}
                    for complexity in complexities
                ],
            }
            workload_bytes = (
                json.dumps(workload, sort_keys=True, indent=2, allow_nan=False) + "\n"
            ).encode("utf-8")
            bundle_result = create_bundle(
                bundle_dir=args.bundle_dir,
                raw_observations=raw_observations,
                details=report,
                configuration={
                    "iterations": args.iterations,
                    "repetitions": args.repetitions,
                    "warmupIterations": args.warmup_iterations,
                    "policyComplexities": list(complexities),
                },
                workload_bytes=workload_bytes,
                workload_filename="workload.json",
                generator_bytes=Path(__file__).read_bytes(),
                generator_filename="run_benchmark.py",
                source_commit=args.source_commit,
                experiment_name="prefetchguard-policy-performance",
                hypothesis=args.hypothesis,
                baseline=args.baseline,
                workload_id=args.workload_id,
                command=shlex.join(sys.argv),
                started_at=started_at,
                repetitions=args.repetitions,
                samples_per_repetition=args.iterations * 2 * len(complexities),
                overall_evidence="synthetic_fixture",
                metric_evidence_classes={name: "measured" for name in metric_names},
                metric_units={name: "ms" for name in metric_names},
                limitations=report["limitations"],
            )
    except ValueError as exc:
        parser.error(str(exc))
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(
        json.dumps(report, sort_keys=True, indent=2, allow_nan=False) + "\n",
        encoding="utf-8",
    )
    print(json.dumps({
        "output": str(args.output),
        "profiles": len(report["profiles"]),
        "samplesPerArm": args.iterations * args.repetitions,
        "bundle": str(args.bundle_dir) if args.bundle_dir is not None else None,
        "bundleValid": bundle_result["valid"] if args.bundle_dir is not None else None,
    }, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
