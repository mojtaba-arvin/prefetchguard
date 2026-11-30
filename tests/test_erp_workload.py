"""Determinism and scalable-output tests for the synthetic ERP workload."""

import json
import subprocess
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
GENERATOR = ROOT / "benchmarks" / "fixtures" / "erp" / "generate.py"
FIXTURE = ROOT / "benchmarks" / "fixtures" / "erp" / "ci.jsonl"


class SyntheticErpGeneratorTests(unittest.TestCase):
    def run_generator(self, count, seed):
        result = subprocess.run(
            [sys.executable, str(GENERATOR), "--count", str(count), "--seed", str(seed)],
            check=True,
            capture_output=True,
            text=True,
        )
        return result.stdout

    def test_same_seed_produces_byte_identical_records(self):
        first = self.run_generator(18, 42)
        second = self.run_generator(18, 42)
        self.assertEqual(first, second)
        self.assertEqual(len(first.splitlines()), 18)

    def test_different_seed_changes_synthetic_entity_attributes(self):
        first = [json.loads(line) for line in self.run_generator(9, 42).splitlines()]
        second = [json.loads(line) for line in self.run_generator(9, 43).splitlines()]
        self.assertNotEqual(
            [item["entity"]["attributes"] for item in first],
            [item["entity"]["attributes"] for item in second],
        )

    def test_ci_fixture_matches_small_generator_output(self):
        generated = self.run_generator(9, 42)
        self.assertEqual(generated, FIXTURE.read_text(encoding="utf-8"))

    def test_all_required_scenarios_are_generated(self):
        records = [json.loads(line) for line in self.run_generator(9, 42).splitlines()]
        self.assertEqual(
            {item["scenario"] for item in records},
            {
                "allow_hit",
                "low_confidence_deny",
                "sensitive_resource_deny",
                "data_saver_budget_deny",
                "cache_miss",
                "unused_prefetch",
                "stale_candidate",
                "cancelled",
                "adapter_failure",
            },
        )

    def test_generator_rejects_non_positive_count(self):
        result = subprocess.run(
            [sys.executable, str(GENERATOR), "--count", "0"],
            capture_output=True,
            text=True,
            check=False,
        )
        self.assertEqual(result.returncode, 2)
        self.assertIn("count must be a positive integer", result.stderr)


if __name__ == "__main__":
    unittest.main()
