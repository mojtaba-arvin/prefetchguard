# ruff: noqa: I001

"""Contract and determinism tests for the policy evaluator."""

import json
import unittest
from pathlib import Path

from prefetchguard_policy import (
    EvaluationContext,
    PolicyValidationError,
    canonical_policy_sha256,
    evaluate_policy,
    evaluate_policy_core,
    parse_policy,
    validate_policy,
)
from prefetchguard_policy.schema import POLICY_SCHEMA


POLICY = {
    "schemaVersion": "1.0.0",
    "policyId": "test-policy",
    "version": "1",
    "defaultAction": "defer",
    "denyList": ["restricted_record"],
    "rules": [
        {
            "id": "allow-public",
            "priority": 20,
            "enabled": True,
            "when": {"minConfidence": 0.8, "resourceCategories": ["public_catalog"]},
            "then": {"result": "allow", "reasonCode": "confidence_threshold_met"},
        },
        {
            "id": "deny-data-saver",
            "priority": 10,
            "enabled": True,
            "when": {
                "dataSaverMode": True,
                "maxEstimatedCosts": [{"resource": "tokens", "amount": 1000, "unit": "token"}],
            },
            "then": {"result": "deny", "reasonCode": "data_saver_budget"},
        },
    ],
}


class PolicyEvaluatorTests(unittest.TestCase):
    def test_priority_first_match_and_stable_rule_trace(self):
        result = evaluate_policy(
            POLICY,
            EvaluationContext(
                confidence=0.95,
                resource_category="public_catalog",
                data_saver_mode=True,
                estimated_costs={"tokens": (100, "token")},
            ),
        )
        self.assertEqual(result.result, "deny")
        self.assertEqual(result.reason_code, "data_saver_budget")
        self.assertEqual(result.matched_rule_ids, ("deny-data-saver",))

    def test_global_deny_list_precedes_allow_rules(self):
        result = evaluate_policy(
            POLICY,
            EvaluationContext(confidence=1.0, resource_category="restricted_record"),
        )
        self.assertEqual(result.result, "deny")
        self.assertEqual(result.reason_code, "resource_category_denied")
        self.assertEqual(result.matched_rule_ids, ())

    def test_unknown_predicates_do_not_match(self):
        result = evaluate_policy(POLICY, EvaluationContext(resource_category="public_catalog"))
        self.assertEqual(result.result, "defer")
        self.assertEqual(result.reason_code, "default_action")

    def test_threshold_and_budget_boundaries_are_inclusive(self):
        result = evaluate_policy(
            POLICY,
            EvaluationContext(
                confidence=0.8,
                resource_category="public_catalog",
                data_saver_mode=False,
                estimated_costs={"tokens": (1000, "token")},
            ),
        )
        self.assertEqual(result.result, "allow")
        self.assertEqual(result.matched_rule_ids, ("allow-public",))

    def test_missing_cost_and_wrong_unit_fail_closed(self):
        rule_policy = {
            **POLICY,
            "rules": [
                {
                    "id": "cost-cap",
                    "priority": 1,
                    "enabled": True,
                    "when": {
                        "maxEstimatedCosts": [
                            {"resource": "memory", "amount": 4096, "unit": "byte"}
                        ]
                    },
                    "then": {"result": "allow", "reasonCode": "within_memory_budget"},
                }
            ],
        }
        missing = evaluate_policy(rule_policy, EvaluationContext())
        self.assertEqual(missing.result, "defer")
        with self.assertRaises(PolicyValidationError):
            EvaluationContext(estimated_costs={"memory": (10, "token")})

    def test_freshness_and_remaining_ttl_predicates(self):
        rule_policy = {
            **POLICY,
            "rules": [
                {
                    "id": "fresh",
                    "priority": 1,
                    "enabled": True,
                    "when": {"maxCandidateAgeMs": 500, "minRemainingTtlMs": 100},
                    "then": {"result": "allow", "reasonCode": "candidate_fresh"},
                }
            ],
        }
        good = evaluate_policy(
            rule_policy, EvaluationContext(candidate_age_ms=500, remaining_ttl_ms=100)
        )
        unknown = evaluate_policy(rule_policy, EvaluationContext(candidate_age_ms=1))
        stale = evaluate_policy(
            rule_policy, EvaluationContext(candidate_age_ms=501, remaining_ttl_ms=1000)
        )
        self.assertEqual(good.result, "allow")
        self.assertEqual(unknown.result, "defer")
        self.assertEqual(stale.result, "defer")

    def test_json_and_yaml_have_identical_normalization_and_hash(self):
        json_text = json.dumps(POLICY)
        yaml_text = """schemaVersion: "1.0.0"
policyId: test-policy
version: "1"
defaultAction: defer
denyList: [restricted_record]
rules:
  - id: allow-public
    priority: 20
    enabled: true
    when:
      minConfidence: 0.8
      resourceCategories: [public_catalog]
    then:
      result: allow
      reasonCode: confidence_threshold_met
  - id: deny-data-saver
    priority: 10
    enabled: true
    when:
      dataSaverMode: true
      maxEstimatedCosts:
        - resource: tokens
          amount: 1000
          unit: token
    then:
      result: deny
      reasonCode: data_saver_budget
"""
        parsed_json = parse_policy(json_text)
        parsed_yaml = parse_policy(yaml_text)
        self.assertEqual(parsed_json, parsed_yaml)
        self.assertEqual(canonical_policy_sha256(parsed_json), canonical_policy_sha256(parsed_yaml))

    def test_canonical_hash_is_independent_of_mapping_order(self):
        reversed_policy = dict(reversed(list(POLICY.items())))
        self.assertEqual(canonical_policy_sha256(POLICY), canonical_policy_sha256(reversed_policy))

    def test_duplicate_priorities_and_rule_ids_are_rejected(self):
        duplicate_priority = {
            **POLICY,
            "rules": [
                POLICY["rules"][0],
                {**POLICY["rules"][1], "priority": POLICY["rules"][0]["priority"]},
            ],
        }
        duplicate_id = {
            **POLICY,
            "rules": [POLICY["rules"][0], {**POLICY["rules"][1], "id": POLICY["rules"][0]["id"]}],
        }
        with self.assertRaises(PolicyValidationError):
            validate_policy(duplicate_priority)
        with self.assertRaises(PolicyValidationError):
            validate_policy(duplicate_id)

    def test_unsafe_expressions_and_unknown_fields_are_rejected(self):
        unsafe = {**POLICY, "expression": "__import__('os').system('id')"}
        unsupported = {**POLICY, "rules": [{**POLICY["rules"][0], "when": {"python": "True"}}]}
        with self.assertRaises(PolicyValidationError):
            validate_policy(unsafe)
        with self.assertRaises(PolicyValidationError):
            validate_policy(unsupported)

    def test_default_allow_and_cost_unit_mismatch_are_rejected(self):
        default_allow = {**POLICY, "defaultAction": "allow"}
        wrong_unit = {
            **POLICY,
            "rules": [
                {
                    "id": "bad-cost",
                    "priority": 1,
                    "enabled": True,
                    "when": {
                        "maxEstimatedCosts": [
                            {"resource": "tokens", "amount": 10, "unit": "byte"}
                        ]
                    },
                    "then": {"result": "allow", "reasonCode": "budget_ok"},
                }
            ],
        }
        with self.assertRaises(PolicyValidationError):
            validate_policy(default_allow)
        with self.assertRaises(PolicyValidationError):
            validate_policy(wrong_unit)

    def test_embedded_schema_matches_canonical_repository_contract(self):
        root = Path(__file__).resolve().parents[3]
        canonical = json.loads(
            (root / "schemas/policy/policy-document.schema.json").read_text(
                encoding="utf-8"
            )
        )
        self.assertEqual(POLICY_SCHEMA, canonical)

    def test_policy_result_adapts_to_shared_python_core_types(self):
        decision, policy_context = evaluate_policy_core(
            POLICY,
            EvaluationContext(confidence=0.95, resource_category="public_catalog"),
        )
        self.assertEqual(decision.result.value, "allow")
        self.assertEqual(decision.reason_code, "confidence_threshold_met")
        self.assertEqual(policy_context.policy_id, "test-policy")
        self.assertEqual(len(policy_context.sha256), 64)

    def test_disabled_rules_are_ignored_and_policy_hash_is_emitted(self):
        disabled = {**POLICY, "rules": [{**POLICY["rules"][0], "enabled": False}]}
        result = evaluate_policy(
            disabled, EvaluationContext(confidence=1, resource_category="public_catalog")
        )
        self.assertEqual(result.result, "defer")
        self.assertEqual(len(result.policy_sha256), 64)
        self.assertEqual(result.policy_id, "test-policy")


if __name__ == "__main__":
    unittest.main()
