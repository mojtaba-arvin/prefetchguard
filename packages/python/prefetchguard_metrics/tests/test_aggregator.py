"""Operational metric formulas, provenance and bounded aggregation tests."""

import copy
import json
import unittest
from pathlib import Path

from prefetchguard_metrics import MetricValidationError, aggregate_metrics
from prefetchguard_metrics.schema import DECISION_RECORD_SCHEMA

ROOT = Path(__file__).resolve().parents[4]
BASE_RECORD = json.loads(
    (ROOT / "schemas/decision/fixtures/valid/allow.json").read_text(encoding="utf-8")
)


def make_event(
    decision_id,
    *,
    result="allow",
    reason="confidence_and_budget_ok",
    occurred_at="2026-01-15T10:00:00Z",
    outcome_status=None,
    observed_at="2026-01-15T10:00:01Z",
    latency=None,
    ground_truth=None,
    actual_costs=None,
):
    record = copy.deepcopy(BASE_RECORD)
    record["decisionId"] = decision_id
    record["occurredAt"] = occurred_at
    record["decision"]["result"] = result
    record["decision"]["reasonCode"] = reason
    record["decision"]["matchedRuleIds"] = ["matched-rule"] if result == "deny" else []
    if outcome_status is None:
        record.pop("outcome", None)
    else:
        record["outcome"] = {"status": outcome_status, "observedAt": observed_at}
        if latency is not None:
            record["outcome"]["latencyMs"] = latency
    event = {"decisionRecord": record}
    if ground_truth is not None:
        event["groundTruthPrefetchUseful"] = ground_truth
    if actual_costs is not None:
        event["actualCosts"] = actual_costs
    return event


def actual_cost(
    measurement_id, amount, *, source="billing-meter", observed_at="2026-01-15T10:00:02Z"
):
    return {
        "measurementId": measurement_id,
        "resource": "tokens",
        "amount": amount,
        "unit": "token",
        "source": source,
        "observedAt": observed_at,
    }


class OperationalMetricsTests(unittest.TestCase):
    def test_embedded_decision_schema_matches_canonical_contract(self):
        canonical = json.loads(
            (ROOT / "schemas/decision/decision-record.schema.json").read_text(encoding="utf-8")
        )
        self.assertEqual(DECISION_RECORD_SCHEMA, canonical)

    def test_zero_denominators_return_null_not_zero_or_nan(self):
        result = aggregate_metrics([make_event("decision-zero", result="deny")])
        self.assertIsNone(result["cacheHitRate"])
        self.assertIsNone(result["unusedPrefetchRate"])
        self.assertIsNone(result["groundTruth"]["precision"])
        self.assertIsNone(result["groundTruth"]["recall"])
        self.assertEqual(result["latencyMs"]["sampleCount"], 0)
        self.assertEqual(result["latencyMs"]["p50"], None)

    def test_denial_hit_unused_and_ground_truth_formulas(self):
        events = [
            make_event(
                "decision-1",
                outcome_status="hit",
                latency=10,
                ground_truth=True,
                actual_costs=[actual_cost("measure-1", 100)],
            ),
            make_event(
                "decision-2",
                outcome_status="miss",
                latency=20,
                ground_truth=False,
                actual_costs=[actual_cost("measure-2", 140)],
            ),
            make_event(
                "decision-3",
                result="deny",
                reason="restricted_category",
                outcome_status="hit",
                latency=30,
                ground_truth=True,
            ),
            make_event(
                "decision-4",
                outcome_status="unused",
                latency=40,
                ground_truth=False,
                actual_costs=[actual_cost("measure-4", 80, source="resource-meter")],
            ),
        ]
        result = aggregate_metrics(events)
        self.assertEqual(result["decisionCount"], 4)
        self.assertEqual(result["denialRate"], 0.25)
        self.assertEqual(result["attemptedViolations"], 1)
        self.assertAlmostEqual(result["cacheHitRate"], 2 / 3)
        self.assertEqual(result["unusedPrefetchRate"], 0.25)
        self.assertAlmostEqual(result["groundTruth"]["precision"], 1 / 3)
        self.assertEqual(result["groundTruth"]["recall"], 0.5)
        self.assertEqual(result["latencyMs"]["p50"], 20)
        self.assertEqual(result["latencyMs"]["p95"], 40)
        tokens = next(item for item in result["costComparison"] if item["resource"] == "tokens")
        self.assertEqual(tokens["estimatedAmount"], 480)
        self.assertEqual(tokens["measuredAmount"], 320)
        self.assertEqual(tokens["delta"], -160)
        self.assertEqual(len(result["costRecords"]), 11)
        measured = [item for item in result["costRecords"] if item["kind"] == "measured"]
        self.assertEqual(measured[0]["source"], "billing-meter")
        self.assertEqual(measured[0]["measurementId"], "measure-1")

    def test_duplicate_decision_merges_late_outcome_without_double_counting(self):
        original = make_event("decision-late")
        late = make_event(
            "decision-late",
            outcome_status="hit",
            observed_at="2026-01-15T10:02:00Z",
            latency=18,
            actual_costs=[actual_cost("late-measure", 120)],
        )
        result = aggregate_metrics([original, late])
        self.assertEqual(result["decisionCount"], 1)
        self.assertEqual(result["outcomeCounts"]["hit"], 1)
        self.assertEqual(result["deduplication"]["duplicateEvents"], 1)
        self.assertEqual(result["deduplication"]["lateOutcomesMerged"], 1)
        self.assertEqual(result["deduplication"]["outcomeUpdates"], 0)
        tokens = next(item for item in result["costComparison"] if item["resource"] == "tokens")
        self.assertEqual(tokens["measuredAmount"], 120)

    def test_newer_outcome_replaces_older_and_equal_time_conflict_fails(self):
        old = make_event(
            "decision-update", outcome_status="miss", observed_at="2026-01-15T10:00:01Z"
        )
        new = make_event(
            "decision-update", outcome_status="hit", observed_at="2026-01-15T10:00:02Z"
        )
        result = aggregate_metrics([old, new])
        self.assertEqual(result["outcomeCounts"]["hit"], 1)
        self.assertEqual(result["deduplication"]["outcomeUpdates"], 1)
        conflict = make_event(
            "decision-update", outcome_status="hit", observed_at="2026-01-15T10:00:01Z"
        )
        with self.assertRaises(MetricValidationError):
            aggregate_metrics([old, conflict])

    def test_decision_time_window_is_start_inclusive_and_end_exclusive(self):
        events = [
            make_event("before", occurred_at="2026-01-15T09:59:59Z"),
            make_event("at-start", occurred_at="2026-01-15T10:00:00Z"),
            make_event("at-end", occurred_at="2026-01-15T11:00:00Z"),
        ]
        result = aggregate_metrics(
            events,
            window_start="2026-01-15T10:00:00Z",
            window_end="2026-01-15T11:00:00Z",
        )
        self.assertEqual(result["decisionCount"], 1)
        self.assertEqual(result["window"]["basis"], "decision.occurredAt")

    def test_unknown_ground_truth_is_excluded_from_precision_and_recall(self):
        result = aggregate_metrics(
            [
                make_event("known", result="deny", ground_truth=True),
                make_event("unknown"),
            ]
        )
        self.assertEqual(result["groundTruth"]["sampleCount"], 1)
        self.assertIsNone(result["groundTruth"]["precision"])
        self.assertEqual(result["groundTruth"]["recall"], 0.0)

    def test_missing_costs_remain_null_and_are_not_fabricated(self):
        event = make_event("no-costs")
        event["decisionRecord"]["candidate"].pop("estimatedCosts", None)
        result = aggregate_metrics([event])
        self.assertEqual(result["costComparison"], [])
        self.assertEqual(result["costRecords"], [])

    def test_aggregation_and_group_cardinality_are_bounded(self):
        events = [
            make_event("group-1", reason="reason_one"),
            make_event("group-2", reason="reason_two"),
        ]
        with self.assertRaises(MetricValidationError):
            aggregate_metrics(events, max_events=1)
        result = aggregate_metrics(events, group_by=["reason_code"], max_groups=1)
        self.assertEqual(len(result["groups"]), 1)
        self.assertEqual(result["droppedGroupRecords"], 1)
        self.assertEqual(result["bounds"]["maxEvents"], 100000)

    def test_invalid_cost_provenance_and_unsupported_grouping_are_rejected(self):
        bad = make_event("bad-cost", actual_costs=[actual_cost("bad-unit", 10)])
        bad["actualCosts"][0]["unit"] = "byte"
        with self.assertRaises(MetricValidationError):
            aggregate_metrics([bad])
        with self.assertRaises(MetricValidationError):
            aggregate_metrics([make_event("bad-group")], group_by=["decision_id"])

    def test_invalid_duplicate_ground_truth_is_rejected(self):
        with self.assertRaises(MetricValidationError):
            aggregate_metrics(
                [
                    make_event("truth-conflict", ground_truth=True),
                    make_event("truth-conflict", ground_truth=False),
                ]
            )


if __name__ == "__main__":
    unittest.main()
