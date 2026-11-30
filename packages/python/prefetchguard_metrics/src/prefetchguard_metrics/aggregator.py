"""Bounded, provenance-aware aggregation of PrefetchGuard lifecycle events."""

from __future__ import annotations

import copy
import math
import re
from collections.abc import Iterable, Mapping, Sequence
from datetime import datetime
from typing import Any

from .schema import DECISION_RECORD_VALIDATOR

_COST_UNITS = {
    "tokens": "token",
    "cpu": "cpu_millisecond",
    "memory": "byte",
    "network": "byte",
    "money": "microdollar",
}
_GROUP_FIELDS = {
    "decision_result": lambda record: record["decision"]["result"],
    "reason_code": lambda record: record["decision"]["reasonCode"],
    "resource_category": lambda record: record["candidate"]["resourceCategory"],
    "policy_version": lambda record: record["policyContext"]["version"],
    "adapter_name": lambda record: record.get("adapter", {}).get("name", "none"),
}
_IDENTIFIER = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._:-]{0,127}$")
_REASON = re.compile(r"^[a-z][a-z0-9_]{0,63}$")


class MetricValidationError(ValueError):
    """Raised when an input event or aggregation bound is invalid."""


def _parse_time(value: Any, field: str) -> datetime:
    if not isinstance(value, str):
        raise MetricValidationError(f"{field} must be an RFC 3339 timestamp")
    try:
        parsed = datetime.fromisoformat(value.replace("Z", "+00:00"))
    except ValueError as exc:
        raise MetricValidationError(f"{field} must be an RFC 3339 timestamp") from exc
    if parsed.tzinfo is None or parsed.utcoffset() is None:
        raise MetricValidationError(f"{field} must include a timezone")
    return parsed


def _validate_actual_costs(costs: Any) -> list[dict[str, Any]]:
    if not isinstance(costs, list) or len(costs) > 16:
        raise MetricValidationError("actualCosts must be a list of at most 16 measurements")
    normalized = []
    measurement_ids = set()
    for item in costs:
        if not isinstance(item, dict) or set(item) != {
            "measurementId",
            "resource",
            "amount",
            "unit",
            "source",
            "observedAt",
        }:
            raise MetricValidationError("actual cost measurement has unsupported fields")
        measurement_id = item["measurementId"]
        source = item["source"]
        resource = item["resource"]
        if not isinstance(measurement_id, str) or not _IDENTIFIER.fullmatch(measurement_id):
            raise MetricValidationError("measurementId must be a bounded identifier")
        if measurement_id in measurement_ids:
            raise MetricValidationError("measurement IDs must be unique within an event")
        measurement_ids.add(measurement_id)
        if not isinstance(source, str) or not 1 <= len(source) <= 128:
            raise MetricValidationError("cost source must contain 1..128 characters")
        if resource not in _COST_UNITS or item["unit"] != _COST_UNITS[resource]:
            raise MetricValidationError("actual cost resource and unit do not match")
        amount = item["amount"]
        if (
            isinstance(amount, bool)
            or not isinstance(amount, (int, float))
            or not math.isfinite(amount)
            or amount < 0
        ):
            raise MetricValidationError("actual cost amount must be finite and non-negative")
        _parse_time(item["observedAt"], "actual cost observedAt")
        normalized.append(copy.deepcopy(item))
    return normalized


def _validate_event(event: Any) -> dict[str, Any]:
    if (
        not isinstance(event, Mapping)
        or set(event) - {"decisionRecord", "groundTruthPrefetchUseful", "actualCosts"}
        or "decisionRecord" not in event
    ):
        raise MetricValidationError("metric event has missing or unsupported fields")
    record = event["decisionRecord"]
    if not isinstance(record, dict):
        raise MetricValidationError("decisionRecord must be an object")
    errors = list(DECISION_RECORD_VALIDATOR.iter_errors(record))
    if errors:
        path = ".".join(str(part) for part in errors[0].absolute_path)
        raise MetricValidationError(
            f"decisionRecord does not match canonical schema at {path or '<root>'}"
        )
    ground_truth = event.get("groundTruthPrefetchUseful")
    if ground_truth is not None and not isinstance(ground_truth, bool):
        raise MetricValidationError("groundTruthPrefetchUseful must be boolean or null")
    return {
        "decisionRecord": copy.deepcopy(record),
        "groundTruthPrefetchUseful": ground_truth,
        "actualCosts": _validate_actual_costs(event.get("actualCosts", [])),
    }


def _merge_duplicate(existing: dict[str, Any], incoming: dict[str, Any]) -> tuple[int, int]:
    old_record = copy.deepcopy(existing["decisionRecord"])
    new_record = copy.deepcopy(incoming["decisionRecord"])
    old_record.pop("outcome", None)
    new_outcome = new_record.pop("outcome", None)
    if old_record != new_record:
        raise MetricValidationError("duplicate decisionId contains conflicting decision metadata")
    late_outcomes = 0
    outcome_updates = 0
    current = existing["decisionRecord"].get("outcome")
    if current is None and new_outcome is not None:
        existing["decisionRecord"]["outcome"] = new_outcome
        late_outcomes = 1
    elif current is not None and new_outcome is not None:
        current_time = _parse_time(current["observedAt"], "outcome observedAt")
        new_time = _parse_time(new_outcome["observedAt"], "outcome observedAt")
        if new_time > current_time:
            existing["decisionRecord"]["outcome"] = new_outcome
            outcome_updates = 1
        elif new_time == current_time and new_outcome != current:
            raise MetricValidationError("conflicting outcomes share the same observedAt timestamp")
    old_truth = existing["groundTruthPrefetchUseful"]
    new_truth = incoming["groundTruthPrefetchUseful"]
    if old_truth is not None and new_truth is not None and old_truth != new_truth:
        raise MetricValidationError("duplicate decisionId contains conflicting ground truth")
    if old_truth is None:
        existing["groundTruthPrefetchUseful"] = new_truth
    costs = {item["measurementId"]: item for item in existing["actualCosts"]}
    for item in incoming["actualCosts"]:
        previous = costs.get(item["measurementId"])
        if previous is not None and previous != item:
            raise MetricValidationError("measurementId was reused with conflicting cost data")
        if previous is None:
            existing["actualCosts"].append(item)
            costs[item["measurementId"]] = item
    return late_outcomes, outcome_updates


def _percentile(values: Sequence[float], percentile: float) -> float | None:
    if not values:
        return None
    ordered = sorted(values)
    index = max(0, math.ceil(percentile * len(ordered)) - 1)
    return ordered[index]


def aggregate_metrics(
    events: Iterable[Mapping[str, Any]],
    *,
    window_start: str | None = None,
    window_end: str | None = None,
    group_by: Sequence[str] = (),
    max_events: int = 100_000,
    max_groups: int = 100,
) -> dict[str, Any]:
    """Aggregate a stream with bounded deduplication and low-cardinality grouping.

    Windows select decisions by occurredAt (start inclusive, end exclusive).
    Late outcomes and cost measurements still enrich an in-window decision.
    """
    if isinstance(max_events, bool) or not isinstance(max_events, int) or max_events < 1:
        raise MetricValidationError("max_events must be a positive integer")
    if isinstance(max_groups, bool) or not isinstance(max_groups, int) or max_groups < 1:
        raise MetricValidationError("max_groups must be a positive integer")
    if len(set(group_by)) != len(group_by) or set(group_by) - set(_GROUP_FIELDS):
        raise MetricValidationError("group_by contains unsupported or duplicate dimensions")
    start = _parse_time(window_start, "window_start") if window_start else None
    end = _parse_time(window_end, "window_end") if window_end else None
    if start and end and end <= start:
        raise MetricValidationError("window_end must be later than window_start")

    records: dict[str, dict[str, Any]] = {}
    duplicates = 0
    late_outcomes_merged = 0
    outcome_updates = 0
    for raw_event in events:
        event = _validate_event(raw_event)
        record = event["decisionRecord"]
        occurred = _parse_time(record["occurredAt"], "decision occurredAt")
        if start and occurred < start or end and occurred >= end:
            continue
        decision_id = record["decisionId"]
        if decision_id in records:
            duplicates += 1
            late, updated = _merge_duplicate(records[decision_id], event)
            late_outcomes_merged += late
            outcome_updates += updated
            continue
        if len(records) >= max_events:
            raise MetricValidationError("max_events bound exceeded")
        records[decision_id] = event

    total = len(records)
    result_counts = {"allow": 0, "deny": 0, "defer": 0}
    reason_counts: dict[str, int] = {}
    outcomes = {
        "hit": 0,
        "miss": 0,
        "unused": 0,
        "failed": 0,
        "cancelled": 0,
        "unknown": 0,
        "missing": 0,
    }
    latencies: list[float] = []
    tp = fp = fn = tn = 0
    attempted_violations = 0
    estimated_totals: dict[tuple[str, str], float] = {}
    measured_totals: dict[tuple[str, str], float] = {}
    estimated_counts: dict[tuple[str, str], int] = {}
    measured_counts: dict[tuple[str, str], int] = {}
    cost_records = []
    group_counts: dict[tuple[str, ...], int] = {}
    dropped_group_records = 0

    for decision_id, event in records.items():
        record = event["decisionRecord"]
        decision = record["decision"]
        result_counts[decision["result"]] += 1
        reason = decision["reasonCode"]
        reason_counts[reason] = reason_counts.get(reason, 0) + 1
        if decision["result"] == "deny" and decision["matchedRuleIds"]:
            attempted_violations += 1

        truth = event["groundTruthPrefetchUseful"]
        predicted = decision["result"] == "allow"
        if truth is not None:
            if predicted and truth:
                tp += 1
            elif predicted and not truth:
                fp += 1
            elif not predicted and truth:
                fn += 1
            else:
                tn += 1

        outcome = record.get("outcome")
        if outcome is None:
            outcomes["missing"] += 1
        else:
            status = outcome["status"]
            outcomes[status] += 1
            if "latencyMs" in outcome:
                latencies.append(outcome["latencyMs"])

        for estimate in record["candidate"].get("estimatedCosts", []):
            key = (estimate["resource"], estimate["unit"])
            estimated_totals[key] = estimated_totals.get(key, 0.0) + estimate["amount"]
            estimated_counts[key] = estimated_counts.get(key, 0) + 1
            cost_records.append(
                {
                    "kind": "estimated",
                    "decisionId": decision_id,
                    "resource": estimate["resource"],
                    "amount": estimate["amount"],
                    "unit": estimate["unit"],
                    "source": (
                        record["candidate"]["predictor"]["name"]
                        + "@"
                        + record["candidate"]["predictor"]["version"]
                    ),
                    "observedAt": record["occurredAt"],
                }
            )
        for measured in event["actualCosts"]:
            key = (measured["resource"], measured["unit"])
            measured_totals[key] = measured_totals.get(key, 0.0) + measured["amount"]
            measured_counts[key] = measured_counts.get(key, 0) + 1
            cost_records.append(
                {
                    "kind": "measured",
                    "decisionId": decision_id,
                    **measured,
                }
            )

        if group_by:
            key = tuple(_GROUP_FIELDS[field](record) for field in group_by)
            if key in group_counts:
                group_counts[key] += 1
            elif len(group_counts) < max_groups:
                group_counts[key] = 1
            else:
                dropped_group_records += 1

    denominator_hits = outcomes["hit"] + outcomes["miss"]
    denominator_unused = denominator_hits + outcomes["unused"]
    ground_truth_count = tp + fp + fn + tn
    cost_keys = sorted(set(estimated_totals) | set(measured_totals))
    cost_comparison = []
    for resource, unit in cost_keys:
        estimated = estimated_totals.get((resource, unit))
        measured = measured_totals.get((resource, unit))
        delta = measured - estimated if measured is not None and estimated is not None else None
        relative_error = (
            delta / estimated
            if delta is not None and estimated is not None and estimated > 0
            else None
        )
        cost_comparison.append(
            {
                "resource": resource,
                "unit": unit,
                "estimatedAmount": estimated,
                "measuredAmount": measured,
                "delta": delta,
                "relativeError": relative_error,
                "estimatedSamples": estimated_counts.get((resource, unit), 0),
                "measuredSamples": measured_counts.get((resource, unit), 0),
            }
        )

    groups = [
        {"dimensions": dict(zip(group_by, key)), "decisionCount": count}
        for key, count in sorted(group_counts.items())
    ]
    return {
        "window": {"start": window_start, "end": window_end, "basis": "decision.occurredAt"},
        "decisionCount": total,
        "decisionCounts": result_counts,
        "denialRate": result_counts["deny"] / total if total else None,
        "attemptedViolations": attempted_violations,
        "reasonCounts": dict(sorted(reason_counts.items())),
        "outcomeCounts": outcomes,
        "cacheHitRate": outcomes["hit"] / denominator_hits if denominator_hits else None,
        "unusedPrefetchRate": (
            outcomes["unused"] / denominator_unused if denominator_unused else None
        ),
        "outcomeObservedRate": ((total - outcomes["missing"]) / total if total else None),
        "groundTruth": {
            "sampleCount": ground_truth_count,
            "truePositive": tp,
            "falsePositive": fp,
            "falseNegative": fn,
            "trueNegative": tn,
            "precision": tp / (tp + fp) if tp + fp else None,
            "recall": tp / (tp + fn) if tp + fn else None,
        },
        "latencyMs": {
            "sampleCount": len(latencies),
            "p50": _percentile(latencies, 0.50),
            "p95": _percentile(latencies, 0.95),
        },
        "costComparison": cost_comparison,
        "costRecords": cost_records,
        "groups": groups,
        "droppedGroupRecords": dropped_group_records,
        "deduplication": {
            "duplicateEvents": duplicates,
            "lateOutcomesMerged": late_outcomes_merged,
            "outcomeUpdates": outcome_updates,
            "uniqueDecisions": total,
        },
        "bounds": {"maxEvents": max_events, "maxGroups": max_groups},
    }
