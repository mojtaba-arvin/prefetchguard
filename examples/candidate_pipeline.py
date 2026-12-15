"""Runnable candidate-producer to usefulness example.

The transition-table producer is an application-owned candidate producer.
PrefetchGuard evaluates its proposal before speculative retrieval. Primary
retrieval always runs independently of the speculative decision.
"""

from __future__ import annotations

import json
from collections import Counter, defaultdict
from datetime import datetime, timezone
from typing import Mapping, Sequence

from prefetchguard_core.decision import (
    AdapterAction,
    Candidate,
    Outcome,
    create_decision_record,
    record_outcome,
)
from prefetchguard_policy import EvaluationContext, evaluate_policy, parse_policy


POLICY = """
schemaVersion: "1.0.0"
policyId: example-prefetch-policy
version: "1"
defaultAction: deny
rules:
  - id: allow-confident-help-prefetch
    priority: 10
    enabled: true
    when:
      minConfidence: 0.6
      resourceCategories: [help_article]
      dataSaverMode: false
    then:
      result: allow
      reasonCode: policy_allow
"""

RESOURCES = {
    "invoice_help": "How to find and download an invoice",
    "refund_help": "How to request a refund",
    "tracking_help": "How to track an order",
}


from dataclasses import dataclass


@dataclass(frozen=True)
class CandidateProposal:
    """Application-side envelope that explicitly marks optional speculative work."""

    candidate: Candidate
    resource_id: str
    speculative: bool = True


class TransitionTableProducer:
    """Small, deterministic producer trained from application-owned transitions."""

    name = "transition-table-producer"
    version = "1.0.0"

    def __init__(self, observations: Sequence[tuple[str, str]]) -> None:
        counts: dict[str, Counter[str]] = defaultdict(Counter)
        for current_intent, next_resource in observations:
            counts[current_intent][next_resource] += 1
        self._counts = counts

    def propose(self, current_intent: str) -> CandidateProposal | None:
        choices = self._counts.get(current_intent)
        if not choices:
            return None
        resource_id, count = sorted(
            choices.items(), key=lambda item: (-item[1], item[0])
        )[0]
        confidence = count / sum(choices.values())
        candidate = Candidate(
            candidate_id=f"next-{resource_id}",
            predictor_name=self.name,
            predictor_version=self.version,
            resource_category="help_article",
            confidence=confidence,
        )
        return CandidateProposal(candidate=candidate, resource_id=resource_id)


class InMemoryRetriever:
    """A stand-in for an application's real retriever with observable call counts."""

    def __init__(self, resources: Mapping[str, str]) -> None:
        self.resources = resources
        self.speculative_calls = 0
        self.primary_calls = 0

    def speculative_fetch(self, resource_id: str) -> str:
        self.speculative_calls += 1
        return self.resources[resource_id]

    def primary_retrieve(self, intent: str) -> str:
        self.primary_calls += 1
        return self.resources[intent]


def run_scenario(
    *,
    current_intent: str = "billing",
    next_intent: str = "invoice_help",
    minimum_confidence: float = 0.6,
) -> dict:
    """Run one complete, privacy-safe pipeline and return its evidence."""

    observations = [
        ("billing", "invoice_help"),
        ("billing", "invoice_help"),
        ("billing", "invoice_help"),
        ("billing", "invoice_help"),
        ("billing", "invoice_help"),
        ("billing", "invoice_help"),
        ("billing", "invoice_help"),
        ("billing", "invoice_help"),
        ("billing", "refund_help"),
        ("billing", "refund_help"),
        ("shipping", "tracking_help"),
    ]
    producer = TransitionTableProducer(observations)
    proposal = producer.propose(current_intent)
    retriever = InMemoryRetriever(RESOURCES)
    if proposal is None:
        primary_result = retriever.primary_retrieve(next_intent)
        return {
            "candidate_generated": False,
            "speculative_fetches": retriever.speculative_calls,
            "primary_retrievals": retriever.primary_calls,
            "primary_result": primary_result,
            "usefulness": {"status": "not_applicable"},
        }

    if not proposal.speculative:
        raise ValueError("only explicitly speculative proposals enter this pipeline")
    candidate = proposal.candidate
    resource_id = proposal.resource_id
    policy_text = POLICY.replace(
        "minConfidence: 0.6", f"minConfidence: {minimum_confidence}"
    )
    evaluation = evaluate_policy(
        parse_policy(policy_text),
        EvaluationContext(
            confidence=candidate.confidence,
            resource_category=candidate.resource_category,
            data_saver_mode=False,
        ),
    )
    decision, policy_context = evaluation.to_core_types()
    record = create_decision_record(
        candidate,
        policy_context,
        decision,
        adapter=AdapterAction(
            name="example-retriever",
            version="1.0.0",
            action_id="speculative-retrieval",
        ),
        trace_id="example-trace-001",
    )

    prefetched = None
    if decision.result.value == "allow":
        prefetched = retriever.speculative_fetch(resource_id)

    # Mandatory retrieval is never gated by the speculative decision.
    primary_result = retriever.primary_retrieve(next_intent)

    usefulness_status = "not_executed"
    if prefetched is not None:
        usefulness_status = "hit" if resource_id == next_intent else "unused"
        record = record_outcome(
            record,
            Outcome(
                status=usefulness_status,
                observed_at=datetime.now(timezone.utc).isoformat(),
                latency_ms=2.0,
            ),
        )

    executed = retriever.speculative_calls
    useful = int(usefulness_status == "hit")
    return {
        "candidate_generated": True,
        "candidate": candidate.to_dict(),
        "decision": decision.to_dict(),
        "policy_context": policy_context.to_dict(),
        "speculative_fetches": retriever.speculative_calls,
        "primary_retrievals": retriever.primary_calls,
        "primary_result": primary_result,
        "outcome": record.outcome.to_dict() if record.outcome else None,
        "decision_record": record.to_dict(),
        "usefulness": {
            "status": usefulness_status,
            "executed_prefetches": executed,
            "useful_prefetches": useful,
            "usefulness_rate": useful / executed if executed else None,
        },
    }


def main() -> None:
    import argparse

    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--next-intent", default="invoice_help")
    parser.add_argument("--minimum-confidence", type=float, default=0.6)
    args = parser.parse_args()
    print(
        json.dumps(
            run_scenario(
                next_intent=args.next_intent,
                minimum_confidence=args.minimum_confidence,
            ),
            indent=2,
            sort_keys=True,
        )
    )


if __name__ == "__main__":
    main()
