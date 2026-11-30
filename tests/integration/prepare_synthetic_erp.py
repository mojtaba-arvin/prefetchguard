"""Evaluate synthetic ERP fixtures and exercise the Python LangChain adapter."""

from __future__ import annotations

import argparse
import asyncio
import hashlib
import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from prefetchguard_core.decision import Candidate, CostEstimate, OutcomeStatus
from prefetchguard_langchain import LangChainPrefetchAdapter, PolicyBlockedError
from prefetchguard_policy import EvaluationContext, evaluate_policy, parse_policy
from prefetchguard_provenance import create_decision_bundle, validate_bundle

ROOT = Path(__file__).resolve().parents[2]
FIXTURE = ROOT / "benchmarks/fixtures/erp/ci.jsonl"
OUTCOMES = {
    "hit": OutcomeStatus.HIT,
    "miss": OutcomeStatus.MISS,
    "unused": OutcomeStatus.UNUSED,
    "cancelled": OutcomeStatus.CANCELLED,
    "failed": OutcomeStatus.FAILED,
}


class SyntheticRetriever:
    def __init__(self, outcome: str | None, decision_id: str):
        self.outcome = outcome
        self.decision_id = decision_id
        self.calls = 0

    def invoke(self):
        self.calls += 1
        if self.outcome == "miss":
            return []
        return [{"opaqueResultId": f"synthetic-result-{self.decision_id}"}]


def load_fixture() -> list[dict[str, Any]]:
    records = []
    for line_number, line in enumerate(FIXTURE.read_text(encoding="utf-8").splitlines(), 1):
        try:
            record = json.loads(line)
        except json.JSONDecodeError as exc:
            raise ValueError(f"invalid ERP fixture JSON on line {line_number}") from exc
        if not isinstance(record, dict) or record.get("entity", {}).get("synthetic") is not True:
            raise ValueError(f"ERP fixture line {line_number} is not a synthetic record")
        records.append(record)
    if not records:
        raise ValueError("synthetic ERP fixture is empty")
    return records


def evaluate_record(record: dict[str, Any]) -> dict[str, Any]:
    candidate_data = record["candidate"]
    expected = record["expected"]
    decision_id = expected["decisionId"]
    policy_text = json.dumps(record["policy"], sort_keys=True, separators=(",", ":"))
    policy = parse_policy(policy_text)
    context_data = record["evaluationContext"]
    estimated_costs = {
        item["resource"]: (item["amount"], item["unit"])
        for item in candidate_data.get("estimatedCosts", [])
    }
    evaluation_context = EvaluationContext(
        confidence=candidate_data.get("confidence"),
        resource_category=candidate_data.get("resourceCategory"),
        estimated_costs=estimated_costs,
        data_saver_mode=context_data.get("dataSaverMode"),
        candidate_age_ms=context_data.get("candidateAgeMs"),
    )
    evaluation_started_at = datetime.now(timezone.utc).isoformat().replace("+00:00", "Z")
    evaluated = evaluate_policy(policy, evaluation_context)
    evaluation_ended_at = datetime.now(timezone.utc).isoformat().replace("+00:00", "Z")
    decision, policy_context = evaluated.to_core_types()
    candidate = Candidate(
        candidate_id=candidate_data["candidateId"],
        predictor_name=candidate_data["predictor"]["name"],
        predictor_version=candidate_data["predictor"]["version"],
        resource_category=candidate_data["resourceCategory"],
        confidence=candidate_data["confidence"],
        estimated_costs=tuple(
            CostEstimate(**item) for item in candidate_data.get("estimatedCosts", [])
        ),
    )
    retriever = SyntheticRetriever(expected.get("outcomeStatus"), decision_id)
    records = []
    generated_ids = iter(
        (f"{decision_id}-adapter", decision_id)
        if decision.result.value == "allow"
        else (decision_id,)
    )
    adapter = LangChainPrefetchAdapter(
        retriever,
        lambda _candidate, _policy: decision,
        id_provider=lambda: next(generated_ids),
        on_record=records.append,
        outcome_classifier=lambda _result: OUTCOMES.get(
            expected.get("outcomeStatus"), OutcomeStatus.UNKNOWN
        ),
    )

    blocked = False
    outcome = expected.get("outcomeStatus")
    adapter_started_at = datetime.now(timezone.utc).isoformat().replace("+00:00", "Z")
    if expected["result"] != "allow":
        try:
            adapter.invoke(candidate, policy_context, retriever.invoke)
        except PolicyBlockedError:
            blocked = True
    elif outcome == "cancelled":

        async def run_cancelled():
            async def callback():
                retriever.calls += 1
                await asyncio.Event().wait()

            task = asyncio.create_task(adapter.ainvoke(candidate, policy_context, callback))
            await asyncio.sleep(0)
            task.cancel()
            try:
                await task
            except asyncio.CancelledError:
                pass

        asyncio.run(run_cancelled())
    elif outcome == "failed":

        def fail_callback():
            retriever.calls += 1
            raise RuntimeError("synthetic retriever failure")

        try:
            adapter.invoke(candidate, policy_context, fail_callback)
        except RuntimeError:
            pass
    else:
        adapter.invoke(candidate, policy_context, retriever.invoke)

    expected_result = expected["result"]
    if decision.result != expected_result:
        raise AssertionError(f"{decision_id}: policy result differs from fixture expectation")
    if decision.reason_code != expected["reasonCode"]:
        raise AssertionError(f"{decision_id}: policy reason code differs from fixture expectation")
    should_execute = expected_result == "allow"
    if blocked == should_execute or retriever.calls != int(should_execute):
        raise AssertionError(f"{decision_id}: LangChain adapter execution gate was violated")
    if len(records) != 1 or records[0].decision.result != expected_result:
        raise AssertionError(f"{decision_id}: missing or inconsistent LangChain decision record")
    langchain_record = records[0]
    adapter_ended_at = (
        langchain_record.outcome.observed_at
        if langchain_record.adapter is not None and langchain_record.outcome is not None
        else datetime.now(timezone.utc).isoformat().replace("+00:00", "Z")
    )
    provenance_bundle = create_decision_bundle(
        langchain_record,
        evaluation_started_at=evaluation_started_at,
        evaluation_ended_at=evaluation_ended_at,
        adapter_started_at=adapter_started_at,
        adapter_ended_at=adapter_ended_at,
    )
    validate_bundle(provenance_bundle)
    if should_execute and records[0].outcome.status != OUTCOMES[expected["outcomeStatus"]]:
        raise AssertionError(f"{decision_id}: LangChain outcome classification differs")
    if not should_execute and records[0].outcome is not None:
        raise AssertionError(f"{decision_id}: denied prefetch unexpectedly has an outcome")

    serialized = json.dumps(langchain_record.to_dict(), sort_keys=True)
    provenance_serialized = json.dumps(provenance_bundle, sort_keys=True)
    entity = record["entity"]
    if (
        entity["id"] in serialized
        or entity["id"] in provenance_serialized
        or "businessUnit" in serialized
        or "regionCode" in serialized
        or "businessUnit" in provenance_serialized
        or "regionCode" in provenance_serialized
    ):
        raise AssertionError(
            f"{decision_id}: entity data escaped into decision/provenance metadata"
        )

    policy_digest = hashlib.sha256(policy_text.encode("utf-8")).hexdigest()
    if policy_context.sha256 != policy_digest:
        raise AssertionError(f"{decision_id}: policy context hash is not canonical")
    return {
        "decisionId": decision_id,
        "decisionResult": decision.result,
        "reasonCode": decision.reason_code,
        "candidate": {
            "candidateId": candidate.candidate_id,
            "predictorName": candidate.predictor_name,
            "predictorVersion": candidate.predictor_version,
            "resourceCategory": candidate.resource_category,
            "confidence": candidate.confidence,
            "estimatedCosts": candidate_data.get("estimatedCosts", []),
        },
        "policyContext": {
            "policyId": policy_context.policy_id,
            "version": policy_context.version,
            "sha256": policy_context.sha256,
        },
        "handlerInvoked": should_execute,
        "fixtureOutcome": expected.get("outcomeStatus"),
        "langchainRecord": langchain_record.to_dict(),
        "provenanceBundle": provenance_bundle,
    }


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--output",
        type=Path,
        default=Path("/tmp/prefetchguard-synthetic-erp-decisions.jsonl"),
    )
    parser.add_argument(
        "--records-output",
        type=Path,
        default=Path("/tmp/prefetchguard-synthetic-erp-langchain-records.jsonl"),
    )
    parser.add_argument(
        "--provenance-output",
        type=Path,
        default=Path("/tmp/prefetchguard-synthetic-erp-provenance.jsonl"),
    )
    args = parser.parse_args()
    results = [evaluate_record(record) for record in load_fixture()]
    for path in (args.output, args.records_output, args.provenance_output):
        path.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(
        "".join(json.dumps(item, sort_keys=True) + "\n" for item in results),
        encoding="utf-8",
    )
    args.records_output.write_text(
        "".join(json.dumps(item["langchainRecord"], sort_keys=True) + "\n" for item in results),
        encoding="utf-8",
    )
    args.provenance_output.write_text(
        "".join(json.dumps(item["provenanceBundle"], sort_keys=True) + "\n" for item in results),
        encoding="utf-8",
    )
    print(
        json.dumps(
            {
                "records": len(results),
                "decisions": str(args.output),
                "langchainRecords": str(args.records_output),
                "provenanceBundles": str(args.provenance_output),
            },
            sort_keys=True,
        )
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
