import json
import unittest
from pathlib import Path

try:
    from jsonschema import Draft202012Validator, FormatChecker
except ImportError:  # The dedicated schema workflow installs the pinned extra.
    Draft202012Validator = None
    FormatChecker = None


ROOT = Path(__file__).resolve().parents[1]
SCHEMA_PATH = ROOT / "schemas" / "decision" / "decision-record.schema.json"
FIXTURES = ROOT / "schemas" / "decision" / "fixtures"


@unittest.skipIf(
    Draft202012Validator is None,
    "Install jsonschema==4.25.1 to run decision-schema validation",
)
class DecisionSchemaTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.schema = json.loads(SCHEMA_PATH.read_text(encoding="utf-8"))
        Draft202012Validator.check_schema(cls.schema)
        cls.validator = Draft202012Validator(cls.schema, format_checker=FormatChecker())

    def test_valid_fixtures(self):
        paths = sorted((FIXTURES / "valid").glob("*.json"))
        self.assertGreaterEqual(len(paths), 5, "expected allow/deny/defer/budget/failure fixtures")
        for path in paths:
            with self.subTest(fixture=path.name):
                record = json.loads(path.read_text(encoding="utf-8"))
                self.assertEqual(list(self.validator.iter_errors(record)), [])

    def test_invalid_fixtures(self):
        paths = sorted((FIXTURES / "invalid").glob("*.json"))
        self.assertGreaterEqual(len(paths), 4, "expected negative contract fixtures")
        for path in paths:
            with self.subTest(fixture=path.name):
                record = json.loads(path.read_text(encoding="utf-8"))
                self.assertNotEqual(list(self.validator.iter_errors(record)), [])

    def test_schema_rejects_unexpected_content_fields(self):
        record = json.loads((FIXTURES / "valid" / "allow.json").read_text(encoding="utf-8"))
        record["prompt"] = "synthetic prompt content"
        self.assertNotEqual(list(self.validator.iter_errors(record)), [])


if __name__ == "__main__":
    unittest.main()
