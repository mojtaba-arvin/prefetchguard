"""Deterministic synthetic ERP workload generator for PrefetchGuard demos.

No real enterprise/customer records are used. JSONL is written to stdout by default.
"""
from __future__ import annotations

import argparse
import json
import random
import sys
from datetime import datetime, timedelta, timezone
from typing import Any, Iterator

SCHEMA_VERSION = "1.0.0"
BASE_TIME = datetime(2026, 1, 1, tzinfo=timezone.utc)
SCENARIOS = (
    "allow_hit",
    "low_confidence_deny",
    "sensitive_resource_deny",
    "data_saver_budget_deny",
    "cache_miss",
    "unused_prefetch",
    "stale_candidate",
    "cancelled",
    "adapter_failure",
)
ENTITY_TYPES = ("purchase_order", "stock_item", "shipment", "support_case")


def policy_document() -> dict[str, Any]:
    return {
        "schemaVersion": "1.0.0",
        "policyId": "synthetic-erp-policy",
        "version": "1",
        "defaultAction": "deny",
        "denyList": ["restricted_record"],
        "rules": [
            {
                "id": "allow-safe-prefetch",
                "priority": 10,
                "enabled": True,
                "when": {
                    "minConfidence": 0.8,
                    "resourceCategories": ["public_catalog"],
                    "maxEstimatedCosts": [
                        {"resource": "tokens", "amount": 1000, "unit": "token"}
                    ],
                    "dataSaverMode": False,
                    "maxCandidateAgeMs": 60000,
                },
                "then": {"result": "allow", "reasonCode": "prefetch_within_policy"},
            }
        ],
    }


def _scenario_values(scenario: str) -> dict[str, Any]:
    base = {
        "confidence": 0.94,
        "resourceCategory": "public_catalog",
        "estimatedCosts": [{"resource": "tokens", "amount": 120, "unit": "token"}],
        "dataSaverMode": False,
        "candidateAgeMs": 1200,
        "expectedDecision": "allow",
        "expectedReasonCode": "prefetch_within_policy",
        "expectedOutcome": "hit",
    }
    overrides = {
        "low_confidence_deny": {
            "confidence": 0.35,
            "expectedDecision": "deny",
            "expectedReasonCode": "default_action",
            "expectedOutcome": None,
        },
        "sensitive_resource_deny": {
            "resourceCategory": "restricted_record",
            "expectedDecision": "deny",
            "expectedReasonCode": "resource_category_denied",
            "expectedOutcome": None,
        },
        "data_saver_budget_deny": {
            "estimatedCosts": [{"resource": "tokens", "amount": 1400, "unit": "token"}],
            "dataSaverMode": True,
            "expectedDecision": "deny",
            "expectedReasonCode": "default_action",
            "expectedOutcome": None,
        },
        "cache_miss": {"expectedOutcome": "miss"},
        "unused_prefetch": {"expectedOutcome": "unused"},
        "stale_candidate": {
            "candidateAgeMs": 300000,
            "expectedDecision": "deny",
            "expectedReasonCode": "default_action",
            "expectedOutcome": None,
        },
        "cancelled": {"expectedOutcome": "cancelled"},
        "adapter_failure": {"expectedOutcome": "failed"},
    }
    base.update(overrides.get(scenario, {}))
    return base


def generate_records(count: int, seed: int) -> Iterator[dict[str, Any]]:
    if isinstance(count, bool) or not isinstance(count, int) or count < 1:
        raise ValueError("count must be a positive integer")
    if isinstance(seed, bool) or not isinstance(seed, int):
        raise ValueError("seed must be an integer")
    rng = random.Random(seed)
    policy = policy_document()
    for index in range(count):
        scenario = SCENARIOS[index % len(SCENARIOS)]
        values = _scenario_values(scenario)
        entity_type = ENTITY_TYPES[rng.randrange(len(ENTITY_TYPES))]
        entity_id = f"{entity_type}-{index + 1:06d}"
        decision_id = f"decision-{index + 1:06d}"
        occurred_at = (BASE_TIME + timedelta(seconds=index)).isoformat().replace("+00:00", "Z")
        outcome = values["expectedOutcome"]
        record = {
            "fixtureSchemaVersion": SCHEMA_VERSION,
            "seed": seed,
            "scenario": scenario,
            "occurredAt": occurred_at,
            "entity": {
                "id": entity_id,
                "type": entity_type,
                "synthetic": True,
                "attributes": {
                    "businessUnit": ("procurement", "inventory", "fulfilment", "support")[
                        ENTITY_TYPES.index(entity_type)
                    ],
                    "regionCode": f"region-{rng.randrange(1, 5):02d}",
                    "status": ("open", "queued", "in_progress", "closed")[rng.randrange(4)],
                },
            },
            "candidate": {
                "candidateId": f"candidate-{index + 1:06d}",
                "predictor": {"name": "synthetic-ranker", "version": "1.0.0"},
                "resourceCategory": values["resourceCategory"],
                "confidence": values["confidence"],
                "estimatedCosts": values["estimatedCosts"],
            },
            "evaluationContext": {
                "dataSaverMode": values["dataSaverMode"],
                "candidateAgeMs": values["candidateAgeMs"],
            },
            "policy": policy,
            "expected": {
                "decisionId": decision_id,
                "result": values["expectedDecision"],
                "reasonCode": values["expectedReasonCode"],
                "outcomeStatus": outcome,
                "groundTruthPrefetchUseful": outcome == "hit",
            },
        }
        yield record


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--count", type=int, default=9, help="number of synthetic records")
    parser.add_argument("--seed", type=int, default=42, help="deterministic random seed")
    parser.add_argument("--output", help="optional JSONL output path; stdout is the default")
    args = parser.parse_args(argv)
    try:
        stream = (
            open(args.output, "w", encoding="utf-8", newline="\n")
            if args.output
            else sys.stdout
        )
        try:
            for item in generate_records(args.count, args.seed):
                rendered = json.dumps(
                    item, sort_keys=True, separators=(",", ":"), ensure_ascii=False
                )
                stream.write(rendered + "\n")
        finally:
            if args.output:
                stream.close()
    except (OSError, ValueError) as exc:
        parser.error(str(exc))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
