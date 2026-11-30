"""JSON Schema checks for the synthetic ERP CI fixture."""

import json
import unittest
from pathlib import Path

try:
    from jsonschema import Draft202012Validator, FormatChecker
except ImportError:
    Draft202012Validator = None
    FormatChecker = None

ROOT = Path(__file__).resolve().parents[1]
ERP_SCHEMA = json.loads(
    (ROOT / "benchmarks/fixtures/erp/workload-record.schema.json").read_text(encoding="utf-8")
)
POLICY_SCHEMA = json.loads(
    (ROOT / "schemas/policy/policy-document.schema.json").read_text(encoding="utf-8")
)
FIXTURE = ROOT / "benchmarks/fixtures/erp/ci.jsonl"


class SyntheticErpSchemaTests(unittest.TestCase):
    def test_all_ci_records_match_workload_and_policy_schemas(self):
        if Draft202012Validator is None:
            self.skipTest("Install jsonschema==4.25.1 to validate synthetic workload fixtures")
        workload_validator = Draft202012Validator(ERP_SCHEMA, format_checker=FormatChecker())
        policy_validator = Draft202012Validator(POLICY_SCHEMA, format_checker=FormatChecker())
        lines = FIXTURE.read_text(encoding="utf-8").splitlines()
        self.assertEqual(len(lines), 9)
        for line in lines:
            record = json.loads(line)
            workload_validator.validate(record)
            policy_validator.validate(record["policy"])

    def test_denials_and_outcomes_are_labeled_without_customer_data(self):
        records = [json.loads(line) for line in FIXTURE.read_text(encoding="utf-8").splitlines()]
        self.assertTrue(all(item["entity"]["synthetic"] is True for item in records))
        self.assertTrue(all(item["expected"]["decisionId"] for item in records))
        self.assertTrue(any(item["expected"]["result"] == "deny" for item in records))
        self.assertTrue(any(item["expected"]["outcomeStatus"] == "failed" for item in records))
        self.assertTrue(all("customerName" not in item["entity"]["attributes"] for item in records))


if __name__ == "__main__":
    unittest.main()
