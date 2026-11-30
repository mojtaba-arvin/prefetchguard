"""Assemble a self-contained, validated v1.0.0 evaluation result bundle."""

from __future__ import annotations

import hashlib
import os
import json
import platform
import re
import shlex
import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from analyze_observations import analyze
from validate_result_bundle import validate_bundle

VALID_SHA = re.compile(r"^[a-f0-9]{40}(?:[a-f0-9]{24})?$")
ANALYSIS_COMMAND = (
    "python analysis/analyze_observations.py --raw raw-observations.jsonl "
    "--config configuration.json --output summary.json"
)


def _json_bytes(value: Any) -> bytes:
    return (json.dumps(value, sort_keys=True, indent=2, ensure_ascii=False, allow_nan=False) + "\n").encode("utf-8")


def _sha256(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def _artifact(root: Path, relative: str) -> dict[str, Any]:
    path = root / relative
    data = path.read_bytes()
    return {"path": relative, "sizeBytes": len(data), "sha256": _sha256(data)}


def dependency_snapshot() -> str:
    result = subprocess.run(
        [sys.executable, "-m", "pip", "freeze", "--exclude-editable"],
        check=True,
        capture_output=True,
        text=True,
    )
    return "# Exact installed third-party Python dependencies at experiment time.\n# Local PrefetchGuard packages are bound to source.commit in manifest.json.\n" + result.stdout


def create_bundle(
    *,
    bundle_dir: str | Path,
    raw_observations: list[dict[str, Any]],
    details: dict[str, Any],
    configuration: dict[str, Any],
    workload_bytes: bytes,
    source_commit: str,
    experiment_name: str,
    hypothesis: str,
    baseline: str,
    workload_id: str,
    command: str,
    started_at: str,
    repetitions: int,
    samples_per_repetition: int,
    overall_evidence: str,
    metric_evidence_classes: dict[str, str],
    metric_units: dict[str, str],
    limitations: list[str],
    workload_filename: str = "workload.jsonl",
    generator_bytes: bytes,
    generator_filename: str = "generator.py",
    supersedes_manifest: str | Path | None = None,
    correction_reason: str | None = None,
) -> dict[str, Any]:
    if not VALID_SHA.fullmatch(source_commit):
        raise ValueError("evidence bundles require an exact 40- or 64-character source commit SHA")
    if not raw_observations:
        raise ValueError("evidence bundles require retained raw observations")
    if not workload_bytes or not generator_bytes:
        raise ValueError("workload and generator artifacts must not be empty")
    if Path(workload_filename).name != workload_filename or workload_filename in {"", ".", ".."}:
        raise ValueError("workload filename must be a safe bundle-relative filename")
    if Path(generator_filename).name != generator_filename or generator_filename in {"", ".", ".."}:
        raise ValueError("generator filename must be a safe bundle-relative filename")

    if (supersedes_manifest is None) != (correction_reason is None):
        raise ValueError("supersedes_manifest and correction_reason must be provided together")
    correction_metadata = None
    if supersedes_manifest is not None:
        if not isinstance(correction_reason, str) or not correction_reason.strip() or len(correction_reason) > 1024:
            raise ValueError("correction reason must contain 1..1024 non-whitespace characters")
        old_manifest_path = Path(supersedes_manifest)
        old_validation = validate_bundle(old_manifest_path.parent, old_manifest_path.name)
        if not old_validation["valid"]:
            raise ValueError("superseded result bundle is not valid")
        old_manifest_bytes = old_manifest_path.read_bytes()
        old_manifest = json.loads(old_manifest_bytes.decode("utf-8"))
        correction_metadata = {
            "supersedesBundleId": old_manifest["bundleId"],
            "supersedesManifestSha256": _sha256(old_manifest_bytes),
            "reason": correction_reason.strip(),
        }

    root = Path(bundle_dir)
    if root.exists() and any(root.iterdir()):
        raise ValueError("bundle directory must be new or empty; existing bundles are immutable")
    root.mkdir(parents=True, exist_ok=True)
    (root / "analysis").mkdir(parents=True, exist_ok=True)
    raw_path = root / "raw-observations.jsonl"
    raw_path.write_text(
        "".join(json.dumps(row, sort_keys=True, ensure_ascii=False, allow_nan=False) + "\n" for row in raw_observations),
        encoding="utf-8",
    )
    (root / workload_filename).write_bytes(workload_bytes)
    (root / generator_filename).write_bytes(generator_bytes)
    (root / "schemas").mkdir(parents=True, exist_ok=True)
    schema_source = Path(__file__).with_name("result-bundle.schema.json")
    (root / "schemas" / "result-bundle.schema.json").write_bytes(schema_source.read_bytes())
    (root / "dependency-lock.txt").write_text(dependency_snapshot(), encoding="utf-8")
    analysis_source = Path(__file__).with_name("analyze_observations.py")
    (root / "analysis" / "analyze_observations.py").write_bytes(analysis_source.read_bytes())

    warmup_count = sum(row.get("phase") == "warmup" for row in raw_observations)
    measured = [row for row in raw_observations if row.get("phase") == "measured"]
    config = {
        **configuration,
        "warmupSamples": warmup_count,
        "metricEvidenceClasses": metric_evidence_classes,
        "metricUnits": metric_units,
        "limitations": limitations,
        "details": details,
    }
    config_path = root / "configuration.json"
    config_path.write_bytes(_json_bytes(config))
    summary = analyze(raw_observations, config)
    (root / "summary.json").write_bytes(_json_bytes(summary))

    finished_at = datetime.now(timezone.utc).isoformat().replace("+00:00", "Z")
    lock_hash = _sha256((root / "dependency-lock.txt").read_bytes())
    workload_hash = _sha256(workload_bytes)
    generator_hash = _sha256(generator_bytes)
    configuration_hash = _sha256(config_path.read_bytes())
    dataset_manifest = {
        "schemaVersion": "1.0.0",
        "datasetId": workload_id,
        "classification": overall_evidence,
        "origin": "generated",
        "license": "project-generated",
        "sourceCommit": source_commit,
        "workload": {
            "path": workload_filename,
            "sizeBytes": len(workload_bytes),
            "sha256": workload_hash,
        },
        "generator": {
            "path": generator_filename,
            "sizeBytes": len(generator_bytes),
            "sha256": generator_hash,
        },
    }
    (root / "dataset-manifest.json").write_bytes(_json_bytes(dataset_manifest))
    artifact_metadata = {
        "rawObservations": _artifact(root, "raw-observations.jsonl"),
        "summary": _artifact(root, "summary.json"),
        "configuration": _artifact(root, "configuration.json"),
        "analysisScript": _artifact(root, "analysis/analyze_observations.py"),
        "dependencyLock": _artifact(root, "dependency-lock.txt"),
        "workload": _artifact(root, workload_filename),
        "generator": _artifact(root, generator_filename),
        "datasetManifest": _artifact(root, "dataset-manifest.json"),
        "resultSchema": _artifact(root, "schemas/result-bundle.schema.json"),
    }
    measured_success = sum(row.get("status") == "success" for row in measured)
    measured_failed = sum(row.get("status") == "failed" for row in measured)
    measured_missing = sum(row.get("status") == "missing" for row in measured)
    manifest = {
        "schemaVersion": "1.0.0",
        "bundleId": f"{experiment_name}-{finished_at.replace(':', '').replace('-', '')}",
        "createdAt": finished_at,
        "experiment": {
            "name": experiment_name,
            "protocolVersion": "1.0.0",
            "hypothesis": hypothesis,
            "baseline": baseline,
            "workloadId": workload_id,
        },
        "source": {
            "commit": source_commit,
            "dependencyLockSha256": lock_hash,
            "workloadSha256": workload_hash,
            "configurationSha256": configuration_hash,
        },
        "execution": {
            "command": command,
            "analysisCommand": ANALYSIS_COMMAND,
            "startedAt": started_at,
            "finishedAt": finished_at,
        },
        "environment": {
            "os": platform.platform(),
            "architecture": platform.machine() or "unknown",
            "processor": platform.processor() or "unknown",
            "cpuCount": os.cpu_count() or 1,
            "memoryBytes": None,
            "runtime": "Python",
            "runtimeVersion": platform.python_version(),
        },
        "artifacts": artifact_metadata,
        "sampleAccounting": {
            "repetitions": repetitions,
            "samplesPerRepetition": samples_per_repetition,
            "warmupSamples": warmup_count,
            "measuredSamples": len(measured),
            "successfulSamples": measured_success,
            "failedSamples": measured_failed,
            "missingObservations": measured_missing,
            "excludedSamples": 0,
            "warmupFailures": sum(
                row.get("phase") == "warmup" and row.get("status") == "failed"
                for row in raw_observations
            ),
        },
        "evidenceClassification": {
            "overall": overall_evidence,
            "metrics": metric_evidence_classes,
        },
        "limitations": limitations,
    }
    if correction_metadata is not None:
        if correction_metadata["supersedesBundleId"] == manifest["bundleId"]:
            raise ValueError("a corrected bundle cannot supersede itself")
        manifest["correction"] = correction_metadata
    (root / "manifest.json").write_bytes(_json_bytes(manifest))
    return validate_bundle(root)
