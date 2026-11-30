import json
import unittest
from pathlib import Path

try:
    from jsonschema import Draft202012Validator
except ImportError:
    Draft202012Validator = None


ROOT = Path(__file__).resolve().parents[1]
SCHEMA_PATH = ROOT / "schemas" / "policy" / "policy-document.schema.json"
FIXTURES = ROOT / "schemas" / "policy" / "fixtures"


def semantic_errors(policy):
    errors = []
    priorities = [rule["priority"] for rule in policy["rules"]]
    if len(priorities) != len(set(priorities)):
        errors.append("duplicate rule priority")
    return errors


@unittest.skipIf(
    Draft202012Validator is None,
    "Install jsonschema==4.25.1 to validate policy fixtures",
)
class PolicySchemaTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.schema = json.loads(SCHEMA_PATH.read_text(encoding="utf-8"))
        Draft202012Validator.check_schema(cls.schema)
        cls.validator = Draft202012Validator(cls.schema)

    def test_valid_fixtures(self):
        paths = sorted((FIXTURES / "valid").glob("*.json"))
        self.assertGreaterEqual(len(paths), 2)
        for path in paths:
            with self.subTest(fixture=path.name):
                data = json.loads(path.read_text(encoding="utf-8"))
                self.assertEqual(list(self.validator.iter_errors(data)), [])

    def test_invalid_fixtures(self):
        paths = sorted((FIXTURES / "invalid").glob("*.json"))
        self.assertGreaterEqual(len(paths), 5)
        for path in paths:
            with self.subTest(fixture=path.name):
                data = json.loads(path.read_text(encoding="utf-8"))
                self.assertNotEqual(list(self.validator.iter_errors(data)), [])

    def test_duplicate_priorities_are_semantically_invalid(self):
        data = json.loads((FIXTURES / "valid" / "default-policy.json").read_text(encoding="utf-8"))
        data["rules"][1]["priority"] = data["rules"][0]["priority"]
        self.assertEqual(list(self.validator.iter_errors(data)), [])
        self.assertIn("duplicate rule priority", semantic_errors(data))

    def test_yaml_example_is_present_and_documents_same_rule_ids(self):
        yaml_path = ROOT / "examples" / "policies" / "default-policy.yaml"
        content = yaml_path.read_text(encoding="utf-8")
        self.assertIn("policyId: \"default-policy\"", content)
        self.assertIn("allow-high-confidence", content)
        self.assertIn("data-saver-token-cap", content)


if __name__ == "__main__":
    unittest.main()
