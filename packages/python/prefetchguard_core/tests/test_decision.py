"""Contract and determinism tests for the Python decision SDK."""

from __future__ import annotations

import asyncio
import json
import sys
import unittest
from datetime import datetime, timezone
from pathlib import Path

from jsonschema import Draft202012Validator, FormatChecker

PACKAGE_SRC = Path(__file__).resolve().parents[1] / "src"
REPOSITORY_ROOT = Path(__file__).resolve().parents[4]
sys.path.insert(0, str(PACKAGE_SRC))

from prefetchguard_core.decision import (  # noqa: E402
    AdapterAction,
    Candidate,
    CostEstimate,
    Decision,
    DecisionResult,
    DecisionValidationError,
    Outcome,
    OutcomeStatus,
    PolicyContext,
    create_decision_record,
    create_decision_record_async,
    record_outcome,
    record_outcome_async,
)


class DecisionSdkTests(unittest.TestCase):
    def setUp(self):
        self.candidate = Candidate(
            candidate_id="candidate-001",
            predictor_name="synthetic-ranker",
            predictor_version="0.1.0",
            resource_category="public_catalog",
            confidence=0.93,
            estimated_costs=(
                CostEstimate(resource="tokens", amount=120, unit="token"),
                CostEstimate(resource="memory", amount=65536, unit="byte"),
            ),
        )
        self.policy = PolicyContext(
            policy_id="default-policy",
            version="1",
            sha256="a" * 64,
        )
        self.decision = Decision(
            result=DecisionResult.ALLOW,
            reason_code="confidence_and_budget_ok",
            matched_rule_ids=("confidence_minimum", "token_budget"),
        )
        self.clock_value = datetime(2026, 1, 15, 10, 0, 0, tzinfo=timezone.utc)

    def test_injected_clock_and_id_make_output_deterministic(self):
        kwargs = {
            "clock": lambda: self.clock_value,
            "id_provider": lambda: "decision-001",
            "trace_id": "trace-001",
        }
        first = create_decision_record(
            self.candidate, self.policy, self.decision, **kwargs
        )
        second = create_decision_record(
            self.candidate, self.policy, self.decision, **kwargs
        )
        self.assertEqual(first.to_dict(), second.to_dict())
        self.assertEqual(first.decision_id, "decision-001")
        self.assertEqual(first.occurred_at, "2026-01-15T10:00:00.000000Z")

    def test_record_matches_shared_decision_schema_shape(self):
        record = create_decision_record(
            self.candidate,
            self.policy,
            self.decision,
            adapter=AdapterAction("fixture-adapter", "1.0.0", "act-001"),
            outcome=Outcome(
                OutcomeStatus.HIT,
                "2026-01-15T10:00:01Z",
                latency_ms=12.5,
            ),
            clock=lambda: self.clock_value,
            id_provider=lambda: "decision-001",
        )
        value = record.to_dict()
        fixture = json.loads(
            (
                REPOSITORY_ROOT
                / "schemas"
                / "decision"
                / "fixtures"
                / "valid"
                / "allow.json"
            ).read_text(encoding="utf-8")
        )
        fixture["decisionId"] = "decision-001"
        fixture["candidate"]["candidateId"] = "candidate-001"
        fixture["candidate"]["predictor"] = {
            "name": "synthetic-ranker",
            "version": "0.1.0",
        }
        fixture["policyContext"]["sha256"] = "a" * 64
        fixture["decision"]["matchedRuleIds"] = [
            "confidence_minimum",
            "token_budget",
        ]
        schema = json.loads(
            (
                REPOSITORY_ROOT / "schemas" / "decision" / "decision-record.schema.json"
            ).read_text(encoding="utf-8")
        )
        validator = Draft202012Validator(schema, format_checker=FormatChecker())
        validator.validate(value)
        self.assertEqual(value, fixture)

    def test_outcome_attachment_is_immutable_and_single_assignment(self):
        record = create_decision_record(
            self.candidate,
            self.policy,
            self.decision,
            clock=lambda: self.clock_value,
            id_provider=lambda: "decision-001",
        )
        outcome = Outcome(OutcomeStatus.MISS, "2026-01-15T10:00:02Z")
        updated = record_outcome(record, outcome)
        self.assertIsNone(record.outcome)
        self.assertEqual(updated.outcome, outcome)
        with self.assertRaises(DecisionValidationError):
            record_outcome(updated, outcome)

    def test_async_and_sync_entry_points_are_semantically_equivalent(self):
        kwargs = {
            "clock": lambda: self.clock_value,
            "id_provider": lambda: "decision-001",
        }
        sync_value = create_decision_record(
            self.candidate, self.policy, self.decision, **kwargs
        )
        async_value = asyncio.run(
            create_decision_record_async(
                self.candidate, self.policy, self.decision, **kwargs
            )
        )
        self.assertEqual(sync_value.to_dict(), async_value.to_dict())

    def test_async_outcome_attachment_matches_sync(self):
        record = create_decision_record(
            self.candidate,
            self.policy,
            self.decision,
            clock=lambda: self.clock_value,
            id_provider=lambda: "decision-001",
        )
        outcome = Outcome(
            OutcomeStatus.FAILED,
            "2026-01-15T10:00:02Z",
            error_code="adapter_timeout",
        )
        self.assertEqual(
            record_outcome(record, outcome).to_dict(),
            asyncio.run(record_outcome_async(record, outcome)).to_dict(),
        )

    def test_confidence_cost_policy_hash_and_result_are_validated(self):
        with self.assertRaises(DecisionValidationError):
            Candidate("candidate-1", "ranker", "1", "public", confidence=1.1)
        with self.assertRaises(DecisionValidationError):
            CostEstimate("memory", 10, "token")
        with self.assertRaises(DecisionValidationError):
            PolicyContext("policy", "1", "not-a-sha")
        with self.assertRaises(DecisionValidationError):
            Decision("execute", "unsafe_action")

    def test_timestamps_must_have_explicit_timezone(self):
        with self.assertRaises(DecisionValidationError):
            Outcome(OutcomeStatus.HIT, "2026-01-15T10:00:00")

    def test_ids_and_reason_codes_are_bounded_and_stable(self):
        with self.assertRaises(DecisionValidationError):
            Candidate("bad id", "ranker", "1", "public")
        with self.assertRaises(DecisionValidationError):
            Decision("deny", "Sensitive Resource")
        with self.assertRaises(DecisionValidationError):
            Decision("deny", "valid_code", ("same", "same"))

    def test_core_record_contains_no_predictor_payload_or_free_text_field(self):
        record = create_decision_record(
            self.candidate,
            self.policy,
            self.decision,
            clock=lambda: self.clock_value,
            id_provider=lambda: "decision-001",
        )
        serialized = json.dumps(record.to_dict())
        for field in (
            "prompt",
            "documentText",
            "embedding",
            "toolArguments",
            "headers",
        ):
            self.assertNotIn(field, serialized)


if __name__ == "__main__":
    unittest.main()
