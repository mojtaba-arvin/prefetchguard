"""Verify the collector embeds the exact canonical decision schema."""

import json
import unittest
from pathlib import Path

from prefetchguard_collector.schemas import DECISION_RECORD_SCHEMA

ROOT = Path(__file__).resolve().parents[3]


class CollectorSchemaTests(unittest.TestCase):
    def test_embedded_schema_matches_repository_contract(self):
        canonical = json.loads(
            (ROOT / "schemas/decision/decision-record.schema.json").read_text(
                encoding="utf-8"
            )
        )
        self.assertEqual(DECISION_RECORD_SCHEMA, canonical)


if __name__ == "__main__":
    unittest.main()
