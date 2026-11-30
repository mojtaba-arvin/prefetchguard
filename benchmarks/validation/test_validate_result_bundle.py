"""Adversarial tests for immutable evaluation result bundle validation."""

from __future__ import annotations

import hashlib
import json
import tempfile
import unittest
from pathlib import Path

from validate_result_bundle import validate_bundle


class ResultBundleValidationTests(unittest.TestCase):
    def setUp(self):
        self.temporary = tempfile.TemporaryDirectory()
        self.root = Path(self.temporary.name)
        (self.root / "raw").mkdir()
        (self.root / "analysis").mkdir()
        self.observations = [
            {"sampleId": "warmup-1", "metric": "latencyMs", "phase": "warmup", "status": "success", "repetition": 0, "latencyMs": 0.5},
            {"sampleId": "sample-1", "metric": "latencyMs", "phase": "measured", "status": "success", "repetition": 0, "latencyMs": 1.0},
            {"sampleId": "sample-2", "metric": "latencyMs", "phase": "measured", "status": "failed", "repetition": 0, "latencyMs": 2.0},
            {"sampleId": "sample-3", "metric": "latencyMs", "phase": "measured", "status": "missing", "repetition": 1, "latencyMs": None},
            {"sampleId": "sample-4", "metric": "latencyMs", "phase": "measured", "status": "success", "repetition": 1, "latencyMs": 3.0},
        ]
        self._write_jsonl("raw/observations.jsonl", self.observations)
        self._write_json("summary.json", {
            "schemaVersion": "1.0.0",
            "sampleAccounting": {
                "measuredSamples": 4,
                "successfulSamples": 2,
                "failedSamples": 1,
                "missingObservations": 1,
            },
            "metrics": {
                "latencyMs": {
                    "evidenceClass": "measured",
                    "unit": "ms",
                    "sampleCount": 2,
                    "failedCount": 1,
                    "missingCount": 1,
                    "p50": 1.0,
                    "p95": 3.0,
                    "p99": 3.0,
                    "mean": 2.0,
                    "variance": 1.0,
                    "throughputPerSecond": 2.5,
                    "resourceUse": {"cpuMs": 0.2},
                }
            },
            "limitations": ["Fixture data is not production evidence."],
        })
        self._write_json("config.json", {"iterations": 2, "repetitions": 2, "seed": 42})
        self._write_json("requirements.lock.json", {"dependencies": []})
        self._write_json("workload.json", {"fixture": "synthetic", "seed": 42})
        (self.root / "analysis" / "analyze.py").write_text(
            "print('recompute summary from raw observations')\n", encoding="utf-8"
        )
        self.manifest = self._manifest()
        self._write_json("manifest.json", self.manifest)

    def tearDown(self):
        self.temporary.cleanup()

    def _write_json(self, relative, value):
        (self.root / relative).write_text(
            json.dumps(value, sort_keys=True) + "\n", encoding="utf-8"
        )

    def _write_jsonl(self, relative, values):
        (self.root / relative).write_text(
            "".join(json.dumps(value, sort_keys=True) + "\n" for value in values),
            encoding="utf-8",
        )

    def _artifact(self, relative):
        path = self.root / relative
        data = path.read_bytes()
        return {"path": relative, "sizeBytes": len(data), "sha256": hashlib.sha256(data).hexdigest()}

    def _manifest(self):
        artifacts = {
            "rawObservations": self._artifact("raw/observations.jsonl"),
            "summary": self._artifact("summary.json"),
            "configuration": self._artifact("config.json"),
            "analysisScript": self._artifact("analysis/analyze.py"),
            "dependencyLock": self._artifact("requirements.lock.json"),
            "workload": self._artifact("workload.json"),
        }
        return {
            "schemaVersion": "1.0.0",
            "bundleId": "synthetic-test-bundle-42",
            "createdAt": "2026-11-30T12:00:00Z",
            "experiment": {
                "name": "fixture-replay",
                "protocolVersion": "1.0.0",
                "hypothesis": "the validator accounts for every recorded observation",
                "baseline": "no-prefetch",
                "workloadId": "synthetic-erp-ci",
            },
            "source": {
                "commit": "a" * 40,
                "dependencyLockSha256": artifacts["dependencyLock"]["sha256"],
                "workloadSha256": artifacts["workload"]["sha256"],
                "configurationSha256": artifacts["configuration"]["sha256"],
            },
            "execution": {
                "command": "python run_fixture.py --seed 42",
                "analysisCommand": "python analysis/analyze.py --raw raw/observations.jsonl --config config.json --output summary.json",
                "startedAt": "2026-11-30T11:59:00Z",
                "finishedAt": "2026-11-30T12:00:00Z",
            },
            "environment": {
                "os": "Linux",
                "architecture": "x86_64",
                "processor": "synthetic-ci-runner",
                "cpuCount": 2,
                "memoryBytes": None,
                "runtime": "Python",
                "runtimeVersion": "3.12.0",
            },
            "artifacts": artifacts,
            "sampleAccounting": {
                "repetitions": 2,
                "samplesPerRepetition": 2,
                "warmupSamples": 1,
                "measuredSamples": 4,
                "successfulSamples": 2,
                "failedSamples": 1,
                "missingObservations": 1,
                "excludedSamples": 0,
                "warmupFailures": 0,
            },
            "evidenceClassification": {
                "overall": "synthetic_fixture",
                "metrics": {"latencyMs": "measured", "estimatedCost": "estimated"},
            },
            "limitations": ["Fixture data is not production evidence."],
        }

    def _save_manifest(self):
        self._write_json("manifest.json", self.manifest)

    def test_valid_bundle_verifies_all_artifacts_and_samples(self):
        result = validate_bundle(self.root)
        self.assertTrue(result["valid"])
        self.assertEqual(result["artifactsVerified"], 6)
        self.assertEqual(result["sampleAccounting"]["measured"], 4)
        self.assertEqual(result["sampleAccounting"]["missing"], 1)

    def test_tampered_artifact_is_rejected(self):
        (self.root / "summary.json").write_text('{"changed":true}\n', encoding="utf-8")
        with self.assertRaisesRegex(ValueError, "size mismatch|SHA-256 mismatch"):
            validate_bundle(self.root)

    def test_sample_accounting_must_match_raw_observations(self):
        self.manifest["sampleAccounting"]["failedSamples"] = 0
        self._save_manifest()
        with self.assertRaisesRegex(ValueError, "failed sample count"):
            validate_bundle(self.root)

    def test_path_traversal_is_rejected(self):
        self.manifest["artifacts"]["summary"]["path"] = "../outside.json"
        self._save_manifest()
        with self.assertRaisesRegex(ValueError, "unsafe artifact path"):
            validate_bundle(self.root)

    def test_duplicate_sample_ids_are_rejected(self):
        duplicated = list(self.observations)
        duplicated[-1] = {**duplicated[-1], "sampleId": "sample-1"}
        self._write_jsonl("raw/observations.jsonl", duplicated)
        self.manifest = self._manifest()
        self._save_manifest()
        with self.assertRaisesRegex(ValueError, "duplicate sampleId"):
            validate_bundle(self.root)

    def test_repetition_counts_must_be_complete(self):
        self.manifest["sampleAccounting"]["samplesPerRepetition"] = 3
        self.manifest["sampleAccounting"]["measuredSamples"] = 6
        self._save_manifest()
        with self.assertRaisesRegex(ValueError, "measured sample count"):
            validate_bundle(self.root)


    def test_summary_accounting_must_match_raw_observations(self):
        summary_path = self.root / "summary.json"
        summary = json.loads(summary_path.read_text(encoding="utf-8"))
        summary["sampleAccounting"]["missingObservations"] = 0
        summary_path.write_text(json.dumps(summary) + "\n", encoding="utf-8")
        self.manifest["artifacts"]["summary"] = self._artifact("summary.json")
        self._save_manifest()
        with self.assertRaisesRegex(ValueError, "summary sample accounting"):
            validate_bundle(self.root)

    def test_metric_variance_is_required(self):
        summary_path = self.root / "summary.json"
        summary = json.loads(summary_path.read_text(encoding="utf-8"))
        del summary["metrics"]["latencyMs"]["variance"]
        summary_path.write_text(json.dumps(summary) + "\n", encoding="utf-8")
        self.manifest["artifacts"]["summary"] = self._artifact("summary.json")
        self._save_manifest()
        with self.assertRaisesRegex(ValueError, "summary schema validation"):
            validate_bundle(self.root)

    def test_excluded_samples_are_not_permitted_in_protocol_v1(self):
        self.manifest["sampleAccounting"]["excludedSamples"] = 1
        self._save_manifest()
        with self.assertRaisesRegex(ValueError, "schema validation failed"):
            validate_bundle(self.root)

    def test_missing_observations_require_null_latency(self):
        altered = list(self.observations)
        altered[3] = {**altered[3], "latencyMs": 1.5}
        self._write_jsonl("raw/observations.jsonl", altered)
        self.manifest = self._manifest()
        self._save_manifest()
        with self.assertRaisesRegex(ValueError, "missing observation must have null"):
            validate_bundle(self.root)


if __name__ == "__main__":
    unittest.main()
