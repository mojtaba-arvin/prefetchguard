"""Deterministically derive a statistical summary from retained JSONL observations."""

from __future__ import annotations

import argparse
import json
import statistics
from collections import defaultdict
from pathlib import Path
from typing import Any


def percentile(values: list[float], fraction: float) -> float | None:
    if not values:
        return None
    ordered = sorted(values)
    index = max(0, min(len(ordered) - 1, int((len(ordered) - 1) * fraction + 0.5)))
    return round(ordered[index], 9)


def load_observations(path: Path) -> list[dict[str, Any]]:
    rows = []
    for line_number, line in enumerate(path.read_text(encoding="utf-8").splitlines(), 1):
        if not line.strip():
            raise ValueError(f"blank observation at line {line_number}")
        try:
            row = json.loads(line)
        except json.JSONDecodeError as exc:
            raise ValueError(f"invalid observation JSON at line {line_number}") from exc
        if not isinstance(row, dict):
            raise ValueError(f"observation at line {line_number} must be an object")
        rows.append(row)
    return rows


def analyze(observations: list[dict[str, Any]], configuration: dict[str, Any]) -> dict[str, Any]:
    measured = [row for row in observations if row.get("phase") == "measured"]
    warmup = [row for row in observations if row.get("phase") == "warmup"]
    counts = {
        "measuredSamples": len(measured),
        "successfulSamples": sum(row.get("status") == "success" for row in measured),
        "failedSamples": sum(row.get("status") == "failed" for row in measured),
        "missingObservations": sum(row.get("status") == "missing" for row in measured),
    }
    grouped: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for row in measured:
        metric = row.get("metric")
        if not isinstance(metric, str) or not metric:
            raise ValueError("every measured observation must declare a metric")
        grouped[metric].append(row)

    evidence_classes = configuration.get("metricEvidenceClasses", {})
    metric_units = configuration.get("metricUnits", {})
    metrics = {}
    for name, rows in sorted(grouped.items()):
        successful = [row for row in rows if row.get("status") == "success"]
        failed = [row for row in rows if row.get("status") == "failed"]
        missing = [row for row in rows if row.get("status") == "missing"]
        latencies = [float(row["latencyMs"]) for row in successful if row.get("latencyMs") is not None]
        if len(latencies) != len(successful):
            raise ValueError(f"successful metric observations lack latencyMs: {name}")
        total_seconds = sum(latencies) / 1000
        resource_keys = sorted({
            key
            for row in successful
            for key in row.get("resourceUse", {})
        })
        resource_use = {}
        for key in resource_keys:
            values = [
                float(row["resourceUse"][key])
                for row in successful
                if key in row.get("resourceUse", {})
            ]
            resource_use[key] = round(statistics.fmean(values), 9) if values else 0.0
        metrics[name] = {
            "evidenceClass": evidence_classes.get(name, "measured"),
            "unit": metric_units.get(name, "ms"),
            "sampleCount": len(successful),
            "failedCount": len(failed),
            "missingCount": len(missing),
            "p50": percentile(latencies, 0.50),
            "p95": percentile(latencies, 0.95),
            "p99": percentile(latencies, 0.99),
            "mean": round(statistics.fmean(latencies), 9) if latencies else None,
            "variance": round(statistics.pvariance(latencies), 12) if latencies else None,
            "throughputPerSecond": (
                round(len(latencies) / total_seconds, 9) if total_seconds > 0 else 0.0
            ),
            "resourceUse": resource_use,
        }

    if not metrics:
        raise ValueError("no measured observations were available for analysis")
    summary = {
        "schemaVersion": "1.0.0",
        "sampleAccounting": counts,
        "metrics": metrics,
        "limitations": configuration.get(
            "limitations", ["Derived statistics describe only the retained observations."]
        ),
    }
    if "details" in configuration:
        summary["details"] = configuration["details"]
    if len(warmup) != configuration.get("warmupSamples", len(warmup)):
        raise ValueError("warm-up observation count differs from configuration")
    return summary


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--raw", type=Path, required=True)
    parser.add_argument("--config", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args(argv)
    try:
        observations = load_observations(args.raw)
        configuration = json.loads(args.config.read_text(encoding="utf-8"))
        if not isinstance(configuration, dict):
            raise ValueError("configuration must be a JSON object")
        summary = analyze(observations, configuration)
    except (OSError, UnicodeDecodeError, json.JSONDecodeError, ValueError) as exc:
        parser.error(str(exc))
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(
        json.dumps(summary, sort_keys=True, indent=2, allow_nan=False) + "\n",
        encoding="utf-8",
    )
    print(json.dumps({"output": str(args.output), "metrics": len(summary["metrics"])}, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
