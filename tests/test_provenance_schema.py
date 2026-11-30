import json
import unittest
from pathlib import Path

try:
    from jsonschema import Draft202012Validator, FormatChecker
except ImportError:
    Draft202012Validator = None
    FormatChecker = None


ROOT = Path(__file__).resolve().parents[1]
SCHEMA_PATH = ROOT / "schemas" / "provenance" / "provenance-bundle.schema.json"
FIXTURES = ROOT / "schemas" / "provenance" / "fixtures"


@unittest.skipIf(
    Draft202012Validator is None,
    "Install jsonschema==4.25.1 to validate provenance fixtures",
)
class ProvenanceSchemaTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.schema = json.loads(SCHEMA_PATH.read_text(encoding="utf-8"))
        Draft202012Validator.check_schema(cls.schema)
        cls.validator = Draft202012Validator(cls.schema, format_checker=FormatChecker())

    def test_valid_lifecycle_fixtures(self):
        paths = sorted(FIXTURES.glob("*.json"))
        self.assertGreaterEqual(len(paths), 5)
        for path in paths:
            with self.subTest(fixture=path.name):
                bundle = json.loads(path.read_text(encoding="utf-8"))
                self.assertEqual(list(self.validator.iter_errors(bundle)), [])

    def test_graph_integrity_rules_are_explicitly_delegated_to_runtime_validator(self):
        contract = (ROOT / "docs" / "contracts" / "provenance.md").read_text(encoding="utf-8")
        self.assertIn("Node IDs are unique", contract)
        self.assertIn("Every relation endpoint resolves", contract)
        self.assertIn("Timestamps are valid RFC 3339", contract)


if __name__ == "__main__":
    unittest.main()
