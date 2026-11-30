"""End-to-end tests for comparative and performance evidence bundle emission."""

from __future__ import annotations

import hashlib
import json
import subprocess
import sys
import tempfile
import unittest
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "benchmarks" / "experiments"))
sys.path.insert(0, str(ROOT / "benchmarks" / "performance"))

from run_experiment import load_jsonl, run_experiment
from run_benchmark import make_policy, run_benchmark
from create_result_bundle import create_bundle
from validate_result_bundle import validate_bundle

FIXTURE = ROOT / "benchmarks" / "fixtures" / "erp" / "ci.jsonl"


class EvidenceBundleEmitterTests(unittest.TestCase):
    def _create_and_replay_bundle(
        self, *, name, raw, details, configuration, workload_bytes, repetitions, samples_per_repetition
    ):
        metric_names = sorted({row["metric"] for row in raw if row["phase"] == "measured"})
        metric_classes = {name: "measured" for name in metric_names}
        with tempfile.TemporaryDirectory() as temporary:
            bundle = Path(temporary) / name
            started = datetime.now(timezone.utc).isoformat().replace("+00:00", "Z")
            result = create_bundle(
                bundle_dir=bundle,
                raw_observations=raw,
                details=details,
                configuration=configuration,
                workload_bytes=workload_bytes,
                generator_bytes=b"# synthetic fixture generator",
                source_commit="a" * 40,
                experiment_name=name,
                hypothesis="The retained observations support reproducible descriptive statistics.",
                baseline="synthetic baseline arm",
                workload_id=name,
                command="python synthetic-runner.py --fixture",
                started_at=started,
                repetitions=repetitions,
                samples_per_repetition=samples_per_repetition,
                overall_evidence="synthetic_fixture",
                metric_evidence_classes=metric_classes,
                metric_units={metric: "ms" for metric in metric_names},
                limitations=details["limitations"],
            )
            self.assertTrue(result["valid"])
            self.assertEqual(result["artifactsVerified"], 9)
            manifest = json.loads((bundle / "manifest.json").read_text(encoding="utf-8"))
            dataset = json.loads((bundle / "dataset-manifest.json").read_text(encoding="utf-8"))
            self.assertEqual(dataset["sourceCommit"], manifest["source"]["commit"])
            self.assertEqual(dataset["origin"], "generated")
            self.assertEqual(dataset["license"], "project-generated")
            self.assertEqual(dataset["workload"]["sha256"], manifest["source"]["workloadSha256"])
            self.assertEqual(dataset["generator"]["sha256"], manifest["artifacts"]["generator"]["sha256"])
            self.assertIn("resultSchema", manifest["artifacts"])
            self.assertEqual(manifest["sampleAccounting"]["measuredSamples"], repetitions * samples_per_repetition)
            summary_path = bundle / "summary.json"
            replay_path = bundle / "summary.recomputed.json"
            subprocess.run(
                [
                    sys.executable,
                    str(bundle / "analysis" / "analyze_observations.py"),
                    "--raw", str(bundle / "raw-observations.jsonl"),
                    "--config", str(bundle / "configuration.json"),
                    "--output", str(replay_path),
                ],
                cwd=bundle,
                check=True,
                capture_output=True,
                text=True,
            )
            self.assertEqual(
                json.loads(summary_path.read_text(encoding="utf-8")),
                json.loads(replay_path.read_text(encoding="utf-8")),
            )
            with self.assertRaisesRegex(ValueError, "must be new or empty"):
                create_bundle(
                    bundle_dir=bundle,
                    raw_observations=raw,
                    details=details,
                    configuration=configuration,
                    workload_bytes=workload_bytes,
                    generator_bytes=b"# synthetic fixture generator",
                    source_commit="a" * 40,
                    experiment_name=name,
                    hypothesis="No overwrite",
                    baseline="baseline",
                    workload_id=name,
                    command="python runner.py",
                    started_at=started,
                    repetitions=repetitions,
                    samples_per_repetition=samples_per_repetition,
                    overall_evidence="synthetic_fixture",
                    metric_evidence_classes=metric_classes,
                    metric_units={metric: "ms" for metric in metric_names},
                    limitations=details["limitations"],
                )

    def test_correction_creates_a_new_bundle_with_auditable_lineage(self):
        raw = [{
            "sampleId": "sample-1",
            "metric": "latencyMs",
            "phase": "measured",
            "status": "success",
            "repetition": 0,
            "latencyMs": 1.25,
        }]
        details = {"limitations": ["synthetic correction fixture"]}
        common = {
            "raw_observations": raw,
            "details": details,
            "configuration": {"run": "correction-test"},
            "workload_bytes": b'{"workload":"synthetic"}\n',
            "generator_bytes": b"# synthetic generator\\n",
            "source_commit": "b" * 40,
            "experiment_name": "correction-test",
            "hypothesis": "A corrected run retains its lineage.",
            "baseline": "synthetic baseline",
            "workload_id": "correction-fixture",
            "command": "python correction-test.py",
            "started_at": datetime.now(timezone.utc).isoformat().replace("+00:00", "Z"),
            "repetitions": 1,
            "samples_per_repetition": 1,
            "overall_evidence": "synthetic_fixture",
            "metric_evidence_classes": {"latencyMs": "measured"},
            "metric_units": {"latencyMs": "ms"},
            "limitations": details["limitations"],
        }
        with tempfile.TemporaryDirectory() as temporary:
            original = Path(temporary) / "original"
            corrected = Path(temporary) / "corrected"
            create_bundle(bundle_dir=original, **common)
            original_manifest_path = original / "manifest.json"
            original_bytes = original_manifest_path.read_bytes()
            original_manifest = json.loads(original_bytes)
            original_hash = hashlib.sha256(original_bytes).hexdigest()

            result = create_bundle(
                bundle_dir=corrected,
                supersedes_manifest=original_manifest_path,
                correction_reason="Corrected after discovering a documented harness configuration error.",
                **common,
            )
            self.assertTrue(result["valid"])
            corrected_manifest = json.loads((corrected / "manifest.json").read_text(encoding="utf-8"))
            self.assertEqual(
                corrected_manifest["correction"]["supersedesBundleId"],
                original_manifest["bundleId"],
            )
            self.assertEqual(
                corrected_manifest["correction"]["supersedesManifestSha256"],
                original_hash,
            )
            self.assertEqual(
                corrected_manifest["correction"]["reason"],
                "Corrected after discovering a documented harness configuration error.",
            )
            self.assertEqual(original_manifest_path.read_bytes(), original_bytes)

            with self.assertRaisesRegex(ValueError, "must be provided together"):
                create_bundle(
                    bundle_dir=Path(temporary) / "invalid",
                    supersedes_manifest=original_manifest_path,
                    correction_reason=None,
                    **common,
                )

    def test_dataset_manifest_cannot_repoint_to_another_generator(self):
        raw = [{
            "sampleId": "sample-1",
            "metric": "latencyMs",
            "phase": "measured",
            "status": "success",
            "repetition": 0,
            "latencyMs": 1.25,
        }]
        details = {"limitations": ["synthetic dataset manifest fixture"]}
        with tempfile.TemporaryDirectory() as temporary:
            bundle = Path(temporary) / "bundle"
            create_bundle(
                bundle_dir=bundle,
                raw_observations=raw,
                details=details,
                configuration={"run": "dataset-manifest-test"},
                workload_bytes=b'{"workload":"synthetic"}\n',
                generator_bytes=b"# generator",
                source_commit="c" * 40,
                experiment_name="dataset-manifest-test",
                hypothesis="Dataset manifest hashes must match the bundled files.",
                baseline="synthetic baseline",
                workload_id="dataset-manifest-test",
                command="python dataset-manifest-test.py",
                started_at=datetime.now(timezone.utc).isoformat().replace("+00:00", "Z"),
                repetitions=1,
                samples_per_repetition=1,
                overall_evidence="synthetic_fixture",
                metric_evidence_classes={"latencyMs": "measured"},
                metric_units={"latencyMs": "ms"},
                limitations=details["limitations"],
            )
            dataset_path = bundle / "dataset-manifest.json"
            dataset = json.loads(dataset_path.read_text(encoding="utf-8"))
            dataset["generator"]["sha256"] = "0" * 64
            dataset_bytes = (json.dumps(dataset, sort_keys=True, indent=2) + "\n").encode("utf-8")
            dataset_path.write_bytes(dataset_bytes)
            manifest_path = bundle / "manifest.json"
            manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
            manifest["artifacts"]["datasetManifest"]["sizeBytes"] = len(dataset_bytes)
            manifest["artifacts"]["datasetManifest"]["sha256"] = hashlib.sha256(dataset_bytes).hexdigest()
            manifest_path.write_text(json.dumps(manifest, sort_keys=True, indent=2) + "\n", encoding="utf-8")
            with self.assertRaisesRegex(ValueError, "dataset manifest generator sha256"):
                validate_bundle(bundle)

    def test_comparative_runner_emits_raw_observations_and_bundle(self):
        records = load_jsonl(FIXTURE)
        report = run_experiment(
            records, seed=42, warmup_iterations=2, source_commit="a" * 40,
            include_raw_observations=True,
        )
        raw = report.pop("rawObservations")
        self.assertEqual(len([row for row in raw if row["phase"] == "measured"]), 3 * len(records))
        self.assertEqual(len([row for row in raw if row["phase"] == "warmup"]), 2)
        workload_bytes = FIXTURE.read_bytes()
        self._create_and_replay_bundle(
            name="comparative-fixture",
            raw=raw,
            details=report,
            configuration={"seed": 42, "warmupIterations": 2},
            workload_bytes=workload_bytes,
            repetitions=1,
            samples_per_repetition=3 * len(records),
        )


    def test_comparative_cli_emits_a_valid_bundle(self):
        with tempfile.TemporaryDirectory() as temporary:
            output = Path(temporary) / "report.json"
            bundle = Path(temporary) / "bundle"
            subprocess.run(
                [
                    sys.executable,
                    str(ROOT / "benchmarks" / "experiments" / "run_experiment.py"),
                    "--workload", str(FIXTURE),
                    "--output", str(output),
                    "--source-commit", "a" * 40,
                    "--warmup-iterations", "1",
                    "--bundle-dir", str(bundle),
                ],
                cwd=ROOT,
                check=True,
                capture_output=True,
                text=True,
            )
            self.assertTrue(output.is_file())
            self.assertTrue(validate_bundle(bundle)["valid"])

    def test_performance_cli_emits_a_valid_bundle(self):
        with tempfile.TemporaryDirectory() as temporary:
            output = Path(temporary) / "report.json"
            bundle = Path(temporary) / "bundle"
            subprocess.run(
                [
                    sys.executable,
                    str(ROOT / "benchmarks" / "performance" / "run_benchmark.py"),
                    "--iterations", "2",
                    "--repetitions", "2",
                    "--warmup-iterations", "1",
                    "--complexities", "0,1",
                    "--output", str(output),
                    "--source-commit", "a" * 40,
                    "--bundle-dir", str(bundle),
                ],
                cwd=ROOT,
                check=True,
                capture_output=True,
                text=True,
            )
            self.assertTrue(output.is_file())
            self.assertTrue(validate_bundle(bundle)["valid"])

    def test_performance_runner_emits_repeated_profile_observations_and_bundle(self):
        report = run_benchmark(
            iterations=3,
            repetitions=2,
            warmup_iterations=1,
            policy_complexities=(0, 2),
            source_commit="a" * 40,
            include_raw_observations=True,
        )
        raw = report.pop("rawObservations")
        metric_count = 2 * len((0, 2))
        self.assertEqual(len([row for row in raw if row["phase"] == "measured"]), 3 * 2 * metric_count)
        self.assertEqual(len([row for row in raw if row["phase"] == "warmup"]), metric_count)
        workload = {
            "profiles": [{"complexity": value, "policy": make_policy(value)} for value in (0, 2)]
        }
        self._create_and_replay_bundle(
            name="performance-fixture",
            raw=raw,
            details=report,
            configuration={"iterations": 3, "repetitions": 2, "warmupIterations": 1},
            workload_bytes=(json.dumps(workload, sort_keys=True, indent=2) + "\n").encode("utf-8"),
            repetitions=2,
            samples_per_repetition=3 * metric_count,
        )


if __name__ == "__main__":
    unittest.main()
