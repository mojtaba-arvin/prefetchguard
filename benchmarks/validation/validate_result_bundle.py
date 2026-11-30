"""Validate immutable evaluation bundle artifacts, hashes and sample accounting."""

from __future__ import annotations

import argparse
import hashlib
import json
import math
from pathlib import Path, PurePosixPath
from typing import Any

from jsonschema import Draft202012Validator, FormatChecker

SCHEMA_PATH = Path(__file__).with_name("result-bundle.schema.json")
SUMMARY_SCHEMA_PATH = Path(__file__).with_name("summary-report.schema.json")


def _sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def _artifact_path(root: Path, relative: str) -> Path:
    if "\\" in relative or ":" in relative:
        raise ValueError(f"unsafe artifact path: {relative}")
    parsed = PurePosixPath(relative)
    if parsed.is_absolute() or not parsed.parts or any(part in {"", ".", ".."} for part in parsed.parts):
        raise ValueError(f"unsafe artifact path: {relative}")
    candidate = root
    for part in parsed.parts:
        candidate = candidate / part
        if candidate.is_symlink():
            raise ValueError(f"artifact path contains a symlink: {relative}")
    resolved = candidate.resolve(strict=True)
    try:
        resolved.relative_to(root)
    except ValueError as exc:
        raise ValueError(f"artifact path escapes bundle root: {relative}") from exc
    if not resolved.is_file():
        raise ValueError(f"artifact is not a regular file: {relative}")
    return resolved


def _verify_artifacts(root: Path, manifest: dict[str, Any]) -> dict[str, Path]:
    resolved: dict[str, Path] = {}
    for name, metadata in manifest["artifacts"].items():
        path = _artifact_path(root, metadata["path"])
        size = path.stat().st_size
        if size != metadata["sizeBytes"]:
            raise ValueError(f"artifact size mismatch: {name}")
        digest = _sha256(path)
        if digest != metadata["sha256"]:
            raise ValueError(f"artifact SHA-256 mismatch: {name}")
        resolved[name] = path

    source = manifest["source"]
    for source_key, artifact_key in (
        ("configurationSha256", "configuration"),
        ("dependencyLockSha256", "dependencyLock"),
        ("workloadSha256", "workload"),
    ):
        if source[source_key] != manifest["artifacts"][artifact_key]["sha256"]:
            raise ValueError(f"source hash does not match {artifact_key} artifact")
    return resolved


def _load_json_object(path: Path, label: str) -> dict[str, Any]:
    try:
        value = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, UnicodeDecodeError, json.JSONDecodeError) as exc:
        raise ValueError(f"{label} must be valid UTF-8 JSON") from exc
    if not isinstance(value, dict):
        raise ValueError(f"{label} must contain a JSON object")
    return value


def _validate_dataset_manifest(
    manifest: dict[str, Any], artifacts: dict[str, Path]
) -> None:
    if "datasetManifest" not in artifacts:
        if "generator" in artifacts or "resultSchema" in artifacts:
            raise ValueError("generator and resultSchema artifacts require datasetManifest")
        return
    if not {"generator", "resultSchema", "workload"}.issubset(artifacts):
        raise ValueError("datasetManifest requires generator, resultSchema and workload artifacts")

    dataset = _load_json_object(artifacts["datasetManifest"], "dataset manifest")
    if dataset.get("schemaVersion") != "1.0.0":
        raise ValueError("unsupported dataset manifest schemaVersion")
    if dataset.get("datasetId") != manifest["experiment"]["workloadId"]:
        raise ValueError("dataset manifest ID does not match experiment workloadId")
    if dataset.get("classification") != manifest["evidenceClassification"]["overall"]:
        raise ValueError("dataset manifest classification does not match evidence classification")
    if dataset.get("origin") != "generated" or dataset.get("license") != "project-generated":
        raise ValueError("synthetic workload origin/license metadata is missing or invalid")
    if dataset.get("sourceCommit") != manifest["source"]["commit"]:
        raise ValueError("dataset manifest source commit does not match bundle source")

    for key in ("workload", "generator"):
        expected = manifest["artifacts"][key]
        actual = dataset.get(key)
        if not isinstance(actual, dict):
            raise ValueError(f"dataset manifest is missing {key} metadata")
        for field in ("path", "sizeBytes", "sha256"):
            if actual.get(field) != expected[field]:
                raise ValueError(f"dataset manifest {key} {field} does not match artifact metadata")

    result_schema = _load_json_object(artifacts["resultSchema"], "result schema snapshot")
    schema_version = result_schema.get("properties", {}).get("schemaVersion", {}).get("const")
    if schema_version != manifest["schemaVersion"]:
        raise ValueError("bundled result schema version does not match manifest")


def _validate_observations(path: Path, accounting: dict[str, int]) -> dict[str, int]:
    counts = {
        "warmup": 0,
        "warmupFailures": 0,
        "measured": 0,
        "success": 0,
        "failed": 0,
        "missing": 0,
        "metrics": {},
    }
    seen: set[str] = set()
    per_repetition: dict[int, int] = {}
    repetitions = accounting["repetitions"]
    samples_per_repetition = accounting["samplesPerRepetition"]

    try:
        lines = path.read_text(encoding="utf-8").splitlines()
    except (OSError, UnicodeDecodeError) as exc:
        raise ValueError("raw observations must be readable UTF-8 JSONL") from exc
    for line_number, line in enumerate(lines, 1):
        if not line.strip():
            raise ValueError(f"blank raw observation at line {line_number}")
        try:
            item = json.loads(line)
        except json.JSONDecodeError as exc:
            raise ValueError(f"invalid raw observation JSON at line {line_number}") from exc
        if not isinstance(item, dict):
            raise ValueError(f"raw observation at line {line_number} must be an object")
        sample_id = item.get("sampleId")
        metric = item.get("metric")
        phase = item.get("phase")
        status = item.get("status")
        repetition = item.get("repetition")
        latency = item.get("latencyMs")
        if not isinstance(sample_id, str) or not sample_id or sample_id in seen:
            raise ValueError(f"missing or duplicate sampleId at line {line_number}")
        if not isinstance(metric, str) or not metric:
            raise ValueError(f"missing metric name at line {line_number}")
        seen.add(sample_id)
        if not isinstance(phase, str) or phase not in {"warmup", "measured"}:
            raise ValueError(f"invalid sample phase at line {line_number}")
        if not isinstance(status, str) or status not in {"success", "failed", "missing"}:
            raise ValueError(f"invalid sample status at line {line_number}")
        if isinstance(repetition, bool) or not isinstance(repetition, int) or repetition < 0:
            raise ValueError(f"invalid repetition at line {line_number}")
        if latency is not None and (
            isinstance(latency, bool)
            or not isinstance(latency, (int, float))
            or not math.isfinite(latency)
            or latency < 0
        ):
            raise ValueError(f"invalid latencyMs at line {line_number}")
        if status == "success" and latency is None:
            raise ValueError(f"successful sample lacks latencyMs at line {line_number}")
        if status == "missing" and latency is not None:
            raise ValueError(f"missing observation must have null latencyMs at line {line_number}")

        if phase == "warmup":
            counts["warmup"] += 1
            if status == "failed":
                counts["warmupFailures"] += 1
            continue

        if repetition >= repetitions:
            raise ValueError(f"measured sample repetition is out of range at line {line_number}")
        counts["measured"] += 1
        per_repetition[repetition] = per_repetition.get(repetition, 0) + 1
        counts[status] += 1
        metric_counts = counts["metrics"].setdefault(
            metric, {"success": 0, "failed": 0, "missing": 0}
        )
        metric_counts[status] += 1

    if counts["warmup"] != accounting["warmupSamples"]:
        raise ValueError("warmup sample count does not match raw observations")
    if counts["warmupFailures"] != accounting["warmupFailures"]:
        raise ValueError("warmup failure count does not match raw observations")
    if counts["measured"] != accounting["measuredSamples"]:
        raise ValueError("measured sample count does not match raw observations")
    if counts["success"] != accounting["successfulSamples"]:
        raise ValueError("successful sample count does not match raw observations")
    if counts["failed"] != accounting["failedSamples"]:
        raise ValueError("failed sample count does not match raw observations")
    if counts["missing"] != accounting["missingObservations"]:
        raise ValueError("missing observation count does not match raw observations")
    if counts["measured"] != repetitions * samples_per_repetition:
        raise ValueError("measured sample count must equal repetitions × samplesPerRepetition")
    if any(per_repetition.get(index, 0) != samples_per_repetition for index in range(repetitions)):
        raise ValueError("each repetition must contain exactly samplesPerRepetition observations")
    if counts["success"] + counts["failed"] + counts["missing"] != counts["measured"]:
        raise ValueError("measured observations are not fully accounted for")
    return counts


def _validate_summary(
    path: Path, accounting: dict[str, int], observation_counts: dict[str, Any]
) -> dict[str, Any]:
    summary = _load_json_object(path, "summary artifact")
    schema = _load_json_object(SUMMARY_SCHEMA_PATH, "summary report schema")
    errors = sorted(
        Draft202012Validator(schema, format_checker=FormatChecker()).iter_errors(summary),
        key=lambda error: list(error.absolute_path),
    )
    if errors:
        detail = "; ".join(
            f"{list(error.absolute_path)}: {error.message}" for error in errors
        )
        raise ValueError(f"summary schema validation failed: {detail}")

    expected = {
        "measuredSamples": accounting["measuredSamples"],
        "successfulSamples": accounting["successfulSamples"],
        "failedSamples": accounting["failedSamples"],
        "missingObservations": accounting["missingObservations"],
    }
    if summary["sampleAccounting"] != expected:
        raise ValueError("summary sample accounting does not match raw observations")
    if set(summary["metrics"]) != set(observation_counts["metrics"]):
        raise ValueError("summary metric names do not match raw observations")
    for name, metric in summary["metrics"].items():
        observed = observation_counts["metrics"][name]
        if (
            metric["sampleCount"] != observed["success"]
            or metric["failedCount"] != observed["failed"]
            or metric["missingCount"] != observed["missing"]
        ):
            raise ValueError("metric sample accounting does not match raw observations: " + name)
        distribution = [metric[key] for key in ("p50", "p95", "p99", "mean", "variance")]
        if metric["sampleCount"] == 0:
            if any(value is not None for value in distribution):
                raise ValueError(f"metric without successful samples must use null statistics: {name}")
        elif any(value is None for value in distribution):
            raise ValueError(f"metric with successful samples must report distribution and variance: {name}")
        if metric["p50"] is not None and not (
            metric["p50"] <= metric["p95"] <= metric["p99"]
        ):
            raise ValueError(f"metric percentiles are not ordered: {name}")
    return summary


def validate_bundle(root: str | Path, manifest_name: str = "manifest.json") -> dict[str, Any]:
    root_path = Path(root).resolve(strict=True)
    manifest_path = _artifact_path(root_path, manifest_name)
    manifest = _load_json_object(manifest_path, "bundle manifest")
    schema = _load_json_object(SCHEMA_PATH, "result bundle schema")
    errors = sorted(
        Draft202012Validator(schema, format_checker=FormatChecker()).iter_errors(manifest),
        key=lambda error: list(error.absolute_path),
    )
    if errors:
        detail = "; ".join(
            f"{'/'.join(str(part) for part in error.absolute_path) or '<root>'}: {error.message}"
            for error in errors
        )
        raise ValueError(f"bundle schema validation failed: {detail}")

    correction = manifest.get("correction")
    if correction is not None:
        if correction["supersedesBundleId"] == manifest["bundleId"]:
            raise ValueError("a corrected bundle cannot supersede itself")
        if not correction["reason"].strip():
            raise ValueError("correction reason must contain non-whitespace text")

    artifacts = _verify_artifacts(root_path, manifest)
    _validate_dataset_manifest(manifest, artifacts)
    _load_json_object(artifacts["configuration"], "configuration artifact")
    counts = _validate_observations(artifacts["rawObservations"], manifest["sampleAccounting"])
    summary = _validate_summary(artifacts["summary"], manifest["sampleAccounting"], counts)
    declared_classes = manifest["evidenceClassification"]["metrics"]
    for name, metric in summary["metrics"].items():
        if declared_classes.get(name) != metric["evidenceClass"]:
            raise ValueError("metric evidence classification mismatch: " + name)
    return {
        "valid": True,
        "bundleId": manifest["bundleId"],
        "sourceCommit": manifest["source"]["commit"],
        "artifactsVerified": len(artifacts),
        "sampleAccounting": counts,
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, required=True, help="result bundle directory")
    parser.add_argument("--manifest", default="manifest.json", help="manifest path relative to --root")
    args = parser.parse_args(argv)
    try:
        result = validate_bundle(args.root, args.manifest)
    except (OSError, ValueError) as exc:
        parser.error(str(exc))
    print(json.dumps(result, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
