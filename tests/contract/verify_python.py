"""Generate the shared decision fixture with the Python SDK and compare exactly."""

import json
from pathlib import Path

from prefetchguard_core.decision import (
    AdapterAction,
    Candidate,
    CostEstimate,
    Decision,
    Outcome,
    PolicyContext,
    create_decision_record,
)

ROOT = Path(__file__).resolve().parents[2]
FIXTURE = ROOT / "tests/contract/decision-record-golden.json"


def main() -> int:
    candidate = Candidate(
        candidate_id="candidate-42",
        predictor_name="catalog-prefetcher",
        predictor_version="1.0.0",
        resource_category="public_catalog",
        confidence=0.93,
        estimated_costs=(
            CostEstimate("tokens", 3, "token"),
            CostEstimate("network", 512, "byte"),
        ),
    )
    policy_context = PolicyContext(
        policy_id="default",
        version="1.0.0",
        sha256="a" * 64,
    )
    decision = Decision(
        result="allow",
        reason_code="policy_allow",
        matched_rule_ids=("allow-public-catalog",),
    )
    record = create_decision_record(
        candidate,
        policy_context,
        decision,
        adapter=AdapterAction("langchain-retriever", "0.3.0", "adapter-action-42"),
        outcome=Outcome("hit", "2026-11-30T12:00:00Z", latency_ms=12.5),
        trace_id="trace-42",
        occurred_at="2026-11-30T12:00:00Z",
        id_provider=lambda: "decision-42",
    )
    actual = record.to_dict()
    expected = json.loads(FIXTURE.read_text(encoding="utf-8"))
    if actual != expected:
        raise SystemExit(
            "Python SDK output differs from shared golden fixture:\n"
            + json.dumps({"actual": actual, "expected": expected}, sort_keys=True, indent=2)
        )
    print("python decision record matches shared golden fixture")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
