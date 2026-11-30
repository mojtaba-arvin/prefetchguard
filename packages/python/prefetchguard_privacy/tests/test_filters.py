import json
import sys
import unittest
from pathlib import Path

PACKAGE_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PACKAGE_ROOT / "src"))

from prefetchguard_privacy import (  # noqa: E402, I001
    PrivacyConfig,
    PrivacyError,
    pseudonymize,
    sanitize_decision_record,
    sanitize_free_text,
    sanitize_provenance_bundle,
)


FIXTURE = (
    Path(__file__).resolve().parents[4]
    / "tests"
    / "fixtures"
    / "privacy"
    / "decision-with-sensitive-data.json"
)
PROVENANCE_FIXTURE = (
    Path(__file__).resolve().parents[4] / "schemas" / "provenance" / "fixtures" / "success.json"
)


class PrivacyFilterTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.record = json.loads(FIXTURE.read_text(encoding="utf-8"))

    def test_default_projection_drops_sensitive_and_high_cardinality_fields(self):
        result = sanitize_decision_record(self.record)
        encoded = json.dumps(result)
        for secret in (
            "synthetic sensitive prompt",
            "synthetic document content",
            "customer-document-999",
            "synthetic-secret",
            "toolArguments",
            "decision-raw-123",
            "candidate-raw-789",
        ):
            self.assertNotIn(secret, encoded)
        self.assertNotIn("decisionId", result)
        self.assertNotIn("candidateId", result["candidate"])
        self.assertEqual(result["decision"]["result"], "allow")
        self.assertEqual(result["outcome"]["errorCode"], "adapter_timeout")
        self.assertNotIn("exception", result["outcome"])

    def test_keyed_pseudonyms_are_deterministic_and_do_not_expose_raw_ids(self):
        config = PrivacyConfig(pseudonym_key=b"test-only-key-material-32-bytes!!")
        first = sanitize_decision_record(self.record, config)
        second = sanitize_decision_record(self.record, config)
        self.assertEqual(first, second)
        self.assertTrue(first["decisionId"].startswith("pg_"))
        self.assertTrue(first["candidate"]["candidateId"].startswith("pg_"))
        self.assertNotEqual(first["decisionId"], self.record["decisionId"])
        self.assertNotIn(self.record["decisionId"], json.dumps(first))

    def test_raw_high_cardinality_values_require_explicit_opt_in(self):
        result = sanitize_decision_record(
            self.record,
            PrivacyConfig(include_high_cardinality=True),
        )
        self.assertEqual(result["decisionId"], self.record["decisionId"])
        self.assertEqual(
            result["candidate"]["candidateId"],
            self.record["candidate"]["candidateId"],
        )

    def test_provenance_requires_identifier_strategy_and_preserves_links(self):
        bundle = json.loads(PROVENANCE_FIXTURE.read_text(encoding="utf-8"))
        with self.assertRaises(PrivacyError):
            sanitize_provenance_bundle(bundle)
        result = sanitize_provenance_bundle(
            bundle,
            PrivacyConfig(pseudonym_key=b"test-only-key-material-32-bytes!!"),
        )
        entity_ids = {node["id"] for node in result["entities"]}
        activity_ids = {node["id"] for node in result["activities"]}
        agent_ids = {node["id"] for node in result["agents"]}
        all_ids = entity_ids | activity_ids | agent_ids
        for relation in result["relations"]:
            self.assertIn(relation["from"], all_ids)
            self.assertIn(relation["to"], all_ids)
        self.assertNotIn("cand-1", json.dumps(result))
        self.assertNotIn("decision-1", json.dumps(result))

    def test_free_text_is_never_forwarded(self):
        self.assertEqual(
            sanitize_free_text("Authorization: Bearer synthetic-secret"),
            "[redacted]",
        )
        self.assertEqual(sanitize_free_text(""), "")

    def test_extension_allow_list_is_explicit_and_deny_list_wins(self):
        record = dict(self.record)
        record["deploymentLabel"] = "staging"
        record["api_key"] = "synthetic-secret"
        result = sanitize_decision_record(
            record,
            PrivacyConfig(extra_allowed_fields=frozenset({"deploymentLabel", "api_key"})),
        )
        self.assertEqual(result["deploymentLabel"], "staging")
        self.assertNotIn("api_key", result)

    def test_payload_depth_attribute_and_list_bounds_fail_closed(self):
        with self.assertRaises(PrivacyError):
            sanitize_decision_record(
                self.record,
                PrivacyConfig(max_payload_bytes=100),
            )
        with self.assertRaises(PrivacyError):
            sanitize_decision_record(
                self.record,
                PrivacyConfig(max_depth=1),
            )
        with self.assertRaises(PrivacyError):
            sanitize_decision_record(
                self.record,
                PrivacyConfig(max_attributes=2),
            )
        with self.assertRaises(PrivacyError):
            sanitize_decision_record(
                {
                    "decisionId": "id-1",
                    "decision": {
                        "result": "allow",
                        "reasonCode": "ok",
                        "matchedRuleIds": ["a", "b", "c"],
                    },
                },
                PrivacyConfig(max_items=2),
            )

    def test_non_json_and_non_finite_values_fail_closed(self):
        with self.assertRaises(PrivacyError):
            sanitize_decision_record({"decision": object()})
        with self.assertRaises(PrivacyError):
            sanitize_decision_record({"confidence": float("nan")})

    def test_pseudonym_key_must_be_strong_enough(self):
        with self.assertRaises(ValueError):
            PrivacyConfig(pseudonym_key=b"short")
        self.assertEqual(
            pseudonymize("identifier", b"test-only-key-material-32-bytes!!"),
            pseudonymize("identifier", b"test-only-key-material-32-bytes!!"),
        )


if __name__ == "__main__":
    unittest.main()
