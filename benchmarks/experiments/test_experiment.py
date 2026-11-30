"""Correctness and reproducibility tests for paired synthetic A/B experiments."""

import json
import unittest
from pathlib import Path

from jsonschema import Draft202012Validator

from run_experiment import load_jsonl, run_experiment

ROOT = Path(__file__).resolve().parents[2]
FIXTURE = ROOT / "benchmarks/fixtures/erp/ci.jsonl"
REPORT_SCHEMA = ROOT / "benchmarks/experiments/experiment-report.schema.json"


class ComparativeExperimentTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.records = load_jsonl(FIXTURE)
        cls.schema = json.loads(REPORT_SCHEMA.read_text(encoding="utf-8"))

    def test_three_treatment_semantics_and_denominators(self):
        report = run_experiment(self.records, seed=42, warmup_iterations=2)
        arms = report["arms"]
        total = len(self.records)

        self.assertEqual(arms["no_prefetch"]["candidateCount"], total)
        self.assertEqual(arms["no_prefetch"]["prefetchAttempts"], 0)
        self.assertEqual(arms["ungoverned_prefetch"]["prefetchAttempts"], total)
        self.assertGreater(arms["governed_prefetch"]["policyBlocks"], 0)
        self.assertLess(
            arms["governed_prefetch"]["prefetchAttempts"],
            arms["ungoverned_prefetch"]["prefetchAttempts"],
        )
        self.assertEqual(
            arms["governed_prefetch"]["prefetchAttempts"]
            + arms["governed_prefetch"]["policyBlocks"],
            total,
        )
        self.assertIsNone(arms["no_prefetch"]["precision"])
        self.assertIsNone(arms["no_prefetch"]["unusedPrefetchRate"])
        self.assertLess(arms["ungoverned_prefetch"]["outcomeObservedRate"], 1.0)

    def test_same_seed_reproduces_cohorts_and_derived_counts(self):
        first = run_experiment(self.records, seed=73)
        second = run_experiment(self.records, seed=73)
        self.assertEqual(first["experimentId"], second["experimentId"])
        self.assertEqual(first["workload"], second["workload"])
        self.assertEqual(first["cohorts"], second["cohorts"])
        for arm in first["arms"]:
            for key in (
                "candidateCount",
                "prefetchAttempts",
                "usefulPrefetches",
                "wastedPrefetches",
                "precision",
                "recall",
                "unusedPrefetchRate",
                "outcomeObservedRate",
                "policyBlocks",
                "estimatedCosts",
            ):
                self.assertEqual(first["arms"][arm][key], second["arms"][arm][key])

    def test_report_matches_machine_readable_schema(self):
        report = run_experiment(self.records, seed=42)
        errors = list(Draft202012Validator(self.schema).iter_errors(report))
        self.assertEqual(errors, [])

    def test_workload_hash_changes_when_input_changes(self):
        altered = [dict(record) for record in self.records]
        altered[0] = json.loads(json.dumps(altered[0]))
        altered[0]["scenario"] = "modified_synthetic_scenario"
        first = run_experiment(self.records, seed=42)
        second = run_experiment(altered, seed=42)
        self.assertNotEqual(first["workload"]["sha256"], second["workload"]["sha256"])

    def test_duplicate_decision_ids_are_rejected(self):
        altered = [json.loads(json.dumps(record)) for record in self.records]
        altered[1]["expected"]["decisionId"] = altered[0]["expected"]["decisionId"]
        with self.assertRaises(ValueError):
            run_experiment(altered, seed=42)

    def test_missing_workload_is_rejected(self):
        with self.assertRaises(ValueError):
            run_experiment([], seed=42)


if __name__ == "__main__":
    unittest.main()
