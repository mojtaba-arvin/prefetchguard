"""Schema and execution correctness tests for the decision overhead benchmark."""

import json
import unittest
from pathlib import Path

from jsonschema import Draft202012Validator

from run_benchmark import run_benchmark

ROOT = Path(__file__).resolve().parents[2]
SCHEMA = ROOT / "benchmarks/performance/performance-report.schema.json"


class PerformanceBenchmarkTests(unittest.TestCase):
    def test_small_benchmark_reports_all_required_measurements(self):
        report = run_benchmark(
            iterations=20,
            repetitions=2,
            warmup_iterations=3,
            policy_complexities=(0, 2),
            source_commit="test-sha",
        )
        self.assertEqual(len(report["profiles"]), 2)
        for profile in report["profiles"]:
            self.assertEqual(profile["baseline"]["samples"], 40)
            self.assertEqual(profile["governed"]["samples"], 40)
            self.assertEqual(profile["baseline"]["errors"], 0)
            self.assertEqual(profile["governed"]["errors"], 0)
            self.assertGreater(profile["payloadBytes"], 0)
            self.assertGreaterEqual(profile["governed"]["latencyMs"]["p99"], 0)
            self.assertGreaterEqual(profile["governed"]["peakMemoryBytes"], 0)
            self.assertGreaterEqual(profile["governed"]["throughputPerSecond"], 0)

    def test_report_matches_machine_readable_schema(self):
        report = run_benchmark(
            iterations=5,
            repetitions=1,
            warmup_iterations=0,
            policy_complexities=(0,),
        )
        schema = json.loads(SCHEMA.read_text(encoding="utf-8"))
        self.assertEqual(list(Draft202012Validator(schema).iter_errors(report)), [])

    def test_invalid_run_configuration_is_rejected(self):
        with self.assertRaises(ValueError):
            run_benchmark(iterations=0)
        with self.assertRaises(ValueError):
            run_benchmark(repetitions=0)
        with self.assertRaises(ValueError):
            run_benchmark(policy_complexities=(-1,))


if __name__ == "__main__":
    unittest.main()
