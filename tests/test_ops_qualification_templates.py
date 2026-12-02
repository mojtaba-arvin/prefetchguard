from pathlib import Path
import unittest

import yaml


ROOT = Path(__file__).resolve().parents[1]
TEMPLATES = {
    "postgres-ha-deployment-qualification.yaml": "postgres-ha",
    "sqlite-target-filesystem-qualification.yaml": "sqlite-filesystem",
    "collector-capacity-qualification.yaml": "capacity",
}


class OperationalQualificationTemplateTests(unittest.TestCase):
    def test_templates_are_parseable_and_fail_closed_by_default(self):
        for filename, expected_kind in TEMPLATES.items():
            with self.subTest(template=filename):
                path = ROOT / "docs" / "operations" / "templates" / filename
                record = yaml.safe_load(path.read_text(encoding="utf-8"))

                self.assertEqual(record["schema_version"], 1)
                self.assertEqual(record["qualification"]["status"], "not_authorized")
                self.assertEqual(record["qualification"]["decision"], "not_run")
                self.assertFalse(record["authorization"]["operator_approval_recorded"])

                workload = record["workload"]
                synthetic_only = (
                    workload["dataset_is_synthetic"]
                    if expected_kind == "postgres-ha"
                    else workload["synthetic_only"]
                )
                self.assertTrue(synthetic_only)
                self.assertTrue(all(value is False for value in record["claims"].values()))

                if expected_kind == "postgres-ha":
                    self.assertGreaterEqual(len(record["repetitions"]), 3)
                    self.assertTrue(
                        all(case["outcome"] == "not_run" for case in record["fault_matrix"])
                    )
                elif expected_kind == "sqlite-filesystem":
                    self.assertTrue(
                        all(value["outcome"] == "not_run" for value in record["faults"].values())
                    )
                    self.assertEqual(record["recovery"]["restored_integrity_check"], "not_run")
                else:
                    self.assertTrue(all(value == "not_run" for value in record["faults"].values()))
                    self.assertEqual(record["runs"][0]["result"], "not_run")


if __name__ == "__main__":
    unittest.main()
