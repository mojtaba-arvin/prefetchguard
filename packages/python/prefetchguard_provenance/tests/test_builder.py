"""Graph integrity, lifecycle and round-trip tests for provenance bundles."""

import unittest

from prefetchguard_core.decision import (
    AdapterAction,
    Candidate,
    Decision,
    Outcome,
    PolicyContext,
    create_decision_record,
)
from prefetchguard_provenance import (
    ProvenanceValidationError,
    create_bundle,
    create_decision_bundle,
    export_json,
    parse_bundle,
    validate_bundle,
)


def allowed_bundle():
    return create_bundle(
        bundle_id="bundle-1",
        generated_at="2026-01-15T10:00:05Z",
        completeness={"state": "complete", "missingElements": []},
        entities=[
            {
                "id": "candidate-1",
                "type": "candidate",
                "createdAt": "2026-01-15T10:00:00Z",
                "attributes": {"resourceCategory": "public_catalog"},
            },
            {
                "id": "policy-1",
                "type": "policy",
                "createdAt": "2026-01-15T10:00:00Z",
                "attributes": {"policyVersion": "1"},
            },
            {
                "id": "decision-1",
                "type": "decision",
                "createdAt": "2026-01-15T10:00:01Z",
                "attributes": {"decisionResult": "allow", "reasonCode": "confidence_ok"},
            },
            {"id": "action-1", "type": "adapter_action", "createdAt": "2026-01-15T10:00:03Z"},
            {
                "id": "outcome-1",
                "type": "outcome",
                "createdAt": "2026-01-15T10:00:04Z",
                "attributes": {"outcomeStatus": "hit"},
            },
        ],
        activities=[
            {
                "id": "evaluate-1",
                "type": "policy_evaluation",
                "startedAt": "2026-01-15T10:00:00Z",
                "endedAt": "2026-01-15T10:00:01Z",
            },
            {
                "id": "execute-1",
                "type": "adapter_execution",
                "startedAt": "2026-01-15T10:00:01Z",
                "endedAt": "2026-01-15T10:00:03Z",
            },
            {
                "id": "observe-1",
                "type": "outcome_observation",
                "startedAt": "2026-01-15T10:00:03Z",
                "endedAt": "2026-01-15T10:00:04Z",
            },
        ],
        agents=[
            {"id": "policy-agent", "type": "policy_engine", "name": "policy", "version": "1"},
            {"id": "adapter-agent", "type": "adapter", "name": "cache-adapter", "version": "1"},
        ],
        relations=[
            {"type": "used", "from": "evaluate-1", "to": "candidate-1"},
            {"type": "used", "from": "evaluate-1", "to": "policy-1"},
            {"type": "wasGeneratedBy", "from": "decision-1", "to": "evaluate-1"},
            {"type": "wasAssociatedWith", "from": "evaluate-1", "to": "policy-agent"},
            {"type": "used", "from": "execute-1", "to": "decision-1"},
            {"type": "wasGeneratedBy", "from": "action-1", "to": "execute-1"},
            {"type": "wasAssociatedWith", "from": "execute-1", "to": "adapter-agent"},
            {"type": "used", "from": "observe-1", "to": "action-1"},
            {"type": "wasGeneratedBy", "from": "outcome-1", "to": "observe-1"},
        ],
    )


def denied_bundle():
    return create_bundle(
        bundle_id="bundle-denied",
        generated_at="2026-01-15T10:00:02Z",
        completeness={"state": "complete", "missingElements": []},
        entities=[
            {"id": "candidate-1", "type": "candidate", "createdAt": "2026-01-15T10:00:00Z"},
            {"id": "policy-1", "type": "policy", "createdAt": "2026-01-15T10:00:00Z"},
            {
                "id": "decision-1",
                "type": "decision",
                "createdAt": "2026-01-15T10:00:01Z",
                "attributes": {"decisionResult": "deny", "reasonCode": "category_denied"},
            },
        ],
        activities=[
            {
                "id": "evaluate-1",
                "type": "policy_evaluation",
                "startedAt": "2026-01-15T10:00:00Z",
                "endedAt": "2026-01-15T10:00:01Z",
            }
        ],
        agents=[{"id": "policy-agent", "type": "policy_engine", "name": "policy", "version": "1"}],
        relations=[
            {"type": "used", "from": "evaluate-1", "to": "candidate-1"},
            {"type": "used", "from": "evaluate-1", "to": "policy-1"},
            {"type": "wasGeneratedBy", "from": "decision-1", "to": "evaluate-1"},
            {"type": "wasAssociatedWith", "from": "evaluate-1", "to": "policy-agent"},
        ],
    )


class ProvenanceBuilderTests(unittest.TestCase):
    def test_allowed_lifecycle_round_trips_as_canonical_json(self):
        bundle = allowed_bundle()
        encoded = export_json(bundle)
        self.assertEqual(parse_bundle(encoded), bundle)
        self.assertEqual(export_json(parse_bundle(encoded)), encoded)

    def test_denial_is_complete_without_adapter_or_outcome(self):
        bundle = denied_bundle()
        self.assertEqual(bundle["completeness"]["state"], "complete")
        self.assertFalse(any(item["type"] == "adapter_action" for item in bundle["entities"]))
        self.assertFalse(any(item["type"] == "outcome" for item in bundle["entities"]))

    def test_missing_outcome_is_awaiting_not_success(self):
        bundle = allowed_bundle()
        bundle["entities"] = [item for item in bundle["entities"] if item["type"] != "outcome"]
        bundle["activities"] = [
            item for item in bundle["activities"] if item["type"] != "outcome_observation"
        ]
        bundle["relations"] = [
            item
            for item in bundle["relations"]
            if item["from"] not in {"observe-1", "outcome-1"}
            and item["to"] not in {"observe-1", "outcome-1"}
        ]
        bundle["completeness"] = {"state": "awaiting_outcome", "missingElements": ["outcome"]}
        validated = validate_bundle(bundle)
        self.assertEqual(validated["completeness"]["state"], "awaiting_outcome")

    def test_dangling_references_and_invalid_relation_direction_are_rejected(self):
        bundle = allowed_bundle()
        bundle["relations"].append({"type": "used", "from": "execute-1", "to": "missing"})
        with self.assertRaises(ProvenanceValidationError):
            validate_bundle(bundle)
        bundle = allowed_bundle()
        bundle["relations"][0] = {"type": "used", "from": "candidate-1", "to": "evaluate-1"}
        with self.assertRaises(ProvenanceValidationError):
            validate_bundle(bundle)

    def test_duplicate_node_ids_and_duplicate_relations_are_rejected(self):
        bundle = allowed_bundle()
        bundle["agents"].append(
            {"id": "candidate-1", "type": "adapter", "name": "duplicate", "version": "1"}
        )
        with self.assertRaises(ProvenanceValidationError):
            validate_bundle(bundle)
        bundle = allowed_bundle()
        bundle["relations"].append(dict(bundle["relations"][0]))
        with self.assertRaises(ProvenanceValidationError):
            validate_bundle(bundle)

    def test_invalid_time_ordering_is_rejected(self):
        bundle = allowed_bundle()
        bundle["activities"][0]["endedAt"] = "2026-01-15T09:59:59Z"
        with self.assertRaises(ProvenanceValidationError):
            validate_bundle(bundle)
        bundle = allowed_bundle()
        bundle["entities"][2]["createdAt"] = "2026-01-15T09:59:59Z"
        with self.assertRaises(ProvenanceValidationError):
            validate_bundle(bundle)

    def test_redacted_resource_reference_is_metadata_only(self):
        bundle = allowed_bundle()
        bundle["entities"].append(
            {
                "id": "resource-1",
                "type": "resource_reference",
                "createdAt": "2026-01-15T10:00:00Z",
                "attributes": {"redacted": True, "referenceKind": "document"},
            }
        )
        validated = validate_bundle(bundle)
        self.assertTrue(validated["entities"][-1]["attributes"]["redacted"])
        bundle["entities"][-1]["attributes"]["documentText"] = "private content"
        with self.assertRaises(ProvenanceValidationError):
            validate_bundle(bundle)

    def test_missing_relation_completeness_is_explicit(self):
        bundle = denied_bundle()
        bundle["completeness"] = {"state": "partial", "missingElements": ["relation"]}
        bundle["relations"] = bundle["relations"][:-1]
        # The graph validator still requires the semantic policy-engine relation.
        with self.assertRaises(ProvenanceValidationError):
            validate_bundle(bundle)

    def test_shared_core_record_builds_complete_allow_lineage(self):
        record = create_decision_record(
            Candidate(
                candidate_id="candidate-core-1",
                predictor_name="ranker",
                predictor_version="1",
                resource_category="public_catalog",
                confidence=0.95,
            ),
            PolicyContext("policy-core-1", "2", "a" * 64),
            Decision("allow", "safe_prefetch", ("allow-safe",)),
            adapter=AdapterAction("cache_lookup", "1", "action-core-1"),
            outcome=Outcome("hit", "2026-01-15T10:00:04Z", latency_ms=8),
            occurred_at="2026-01-15T10:00:01Z",
            id_provider=lambda: "decision-core-1",
        )
        bundle = create_decision_bundle(
            record,
            evaluation_started_at="2026-01-15T10:00:00Z",
            evaluation_ended_at="2026-01-15T10:00:01Z",
            adapter_started_at="2026-01-15T10:00:01Z",
            adapter_ended_at="2026-01-15T10:00:03Z",
            generated_at="2026-01-15T10:00:05Z",
        )
        self.assertEqual(bundle["completeness"]["state"], "complete")
        self.assertTrue(any(item["type"] == "outcome" for item in bundle["entities"]))
        self.assertEqual(
            parse_bundle(export_json(bundle)),
            bundle,
        )

    def test_shared_core_denial_is_complete_without_adapter_execution(self):
        record = create_decision_record(
            Candidate(
                candidate_id="candidate-denied-1",
                predictor_name="ranker",
                predictor_version="1",
                resource_category="restricted_record",
            ),
            PolicyContext("policy-denied-1", "1", "b" * 64),
            Decision("deny", "resource_category_denied"),
            occurred_at="2026-01-15T10:00:01Z",
            id_provider=lambda: "decision-denied-1",
        )
        bundle = create_decision_bundle(
            record,
            evaluation_started_at="2026-01-15T10:00:00Z",
            evaluation_ended_at="2026-01-15T10:00:01Z",
            generated_at="2026-01-15T10:00:02Z",
        )
        self.assertEqual(bundle["completeness"]["state"], "complete")
        self.assertFalse(any(item["type"] == "adapter_action" for item in bundle["entities"]))

    def test_allow_without_adapter_is_explicitly_partial(self):
        record = create_decision_record(
            Candidate(
                candidate_id="candidate-pending-1",
                predictor_name="ranker",
                predictor_version="1",
                resource_category="public_catalog",
            ),
            PolicyContext("policy-pending-1", "1", "c" * 64),
            Decision("allow", "safe_prefetch"),
            occurred_at="2026-01-15T10:00:01Z",
            id_provider=lambda: "decision-pending-1",
        )
        bundle = create_decision_bundle(
            record,
            evaluation_started_at="2026-01-15T10:00:00Z",
            evaluation_ended_at="2026-01-15T10:00:01Z",
            generated_at="2026-01-15T10:00:02Z",
        )
        self.assertEqual(bundle["completeness"]["state"], "partial")
        self.assertEqual(
            bundle["completeness"]["missingElements"],
            ["adapter_action", "outcome"],
        )

    def test_adapter_timestamps_are_required_for_core_adapter_actions(self):
        record = create_decision_record(
            Candidate(
                candidate_id="candidate-adapter-1",
                predictor_name="ranker",
                predictor_version="1",
                resource_category="public_catalog",
            ),
            PolicyContext("policy-adapter-1", "1", "d" * 64),
            Decision("allow", "safe_prefetch"),
            adapter=AdapterAction("cache_lookup", "1", "action-adapter-1"),
            occurred_at="2026-01-15T10:00:01Z",
            id_provider=lambda: "decision-adapter-1",
        )
        with self.assertRaises(ProvenanceValidationError):
            create_decision_bundle(
                record,
                evaluation_started_at="2026-01-15T10:00:00Z",
                evaluation_ended_at="2026-01-15T10:00:01Z",
                generated_at="2026-01-15T10:00:02Z",
            )

    def test_invalid_json_and_schema_version_are_rejected(self):
        with self.assertRaises(ProvenanceValidationError):
            parse_bundle("{not-json")
        bundle = denied_bundle()
        bundle["schemaVersion"] = "2.0.0"
        with self.assertRaises(ProvenanceValidationError):
            validate_bundle(bundle)


if __name__ == "__main__":
    unittest.main()
