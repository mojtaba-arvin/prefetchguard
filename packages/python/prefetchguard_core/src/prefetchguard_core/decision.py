"""Framework-neutral, contract-validating decision record API.

This module accepts candidate metadata and a decision supplied by a policy
component. It never predicts, evaluates policy, executes adapters, or exports
telemetry.
"""

from __future__ import annotations

import math
import re
import uuid
from dataclasses import dataclass, replace
from datetime import datetime, timezone
from enum import Enum
from typing import Callable

SCHEMA_VERSION = "1.0.0"
_IDENTIFIER = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._:-]{0,127}$")
_REASON_CODE = re.compile(r"^[a-z][a-z0-9_]{0,63}$")
_SHA256 = re.compile(r"^[a-f0-9]{64}$")
_TIMESTAMP = re.compile(
    r"^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}(?:\.\d+)?(?:Z|[+-]\d{2}:\d{2})$"
)

Clock = Callable[[], datetime]
IdProvider = Callable[[], str | uuid.UUID]


class DecisionValidationError(ValueError):
    """Raised when input cannot be represented by the public decision schema."""


class DecisionResult(str, Enum):
    ALLOW = "allow"
    DENY = "deny"
    DEFER = "defer"


class OutcomeStatus(str, Enum):
    HIT = "hit"
    MISS = "miss"
    UNUSED = "unused"
    FAILED = "failed"
    CANCELLED = "cancelled"
    UNKNOWN = "unknown"


class CostResource(str, Enum):
    TOKENS = "tokens"
    CPU = "cpu"
    MEMORY = "memory"
    NETWORK = "network"
    MONEY = "money"


_COST_UNITS = {
    CostResource.TOKENS: "token",
    CostResource.CPU: "cpu_millisecond",
    CostResource.MEMORY: "byte",
    CostResource.NETWORK: "byte",
    CostResource.MONEY: "microdollar",
}


def _identifier(value: str, field_name: str) -> str:
    if not isinstance(value, str) or not _IDENTIFIER.fullmatch(value):
        raise DecisionValidationError(
            f"{field_name} must be a bounded opaque identifier"
        )
    return value


def _bounded_string(value: str, field_name: str, limit: int = 128) -> str:
    if not isinstance(value, str) or not value or len(value) > limit:
        raise DecisionValidationError(
            f"{field_name} must contain 1..{limit} characters"
        )
    return value


def _timestamp(value: str, field_name: str) -> str:
    if not isinstance(value, str) or not _TIMESTAMP.fullmatch(value):
        raise DecisionValidationError(
            f"{field_name} must be RFC 3339 with an explicit timezone"
        )
    try:
        datetime.fromisoformat(value.replace("Z", "+00:00"))
    except ValueError as exc:
        raise DecisionValidationError(f"{field_name} is not a valid timestamp") from exc
    return value


def _format_datetime(value: datetime) -> str:
    if (
        not isinstance(value, datetime)
        or value.tzinfo is None
        or value.utcoffset() is None
    ):
        raise DecisionValidationError("clock must return a timezone-aware datetime")
    rendered = value.isoformat(
        timespec="microseconds" if value.microsecond else "seconds"
    )
    if value.utcoffset().total_seconds() == 0:
        return rendered.replace("+00:00", "Z")
    return rendered


def _finite_nonnegative(value: int | float, field_name: str) -> int | float:
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise DecisionValidationError(f"{field_name} must be numeric")
    if not math.isfinite(value) or value < 0:
        raise DecisionValidationError(f"{field_name} must be finite and non-negative")
    return value


@dataclass(frozen=True)
class CostEstimate:
    resource: CostResource | str
    amount: int | float
    unit: str

    def __post_init__(self) -> None:
        try:
            resource = CostResource(self.resource)
        except ValueError as exc:
            raise DecisionValidationError("unsupported cost resource") from exc
        _finite_nonnegative(self.amount, "estimated cost amount")
        if self.unit != _COST_UNITS[resource]:
            raise DecisionValidationError("cost resource and unit do not match")
        object.__setattr__(self, "resource", resource)

    def to_dict(self) -> dict[str, str | int | float]:
        return {
            "resource": self.resource.value,
            "amount": self.amount,
            "unit": self.unit,
        }


@dataclass(frozen=True)
class Candidate:
    candidate_id: str
    predictor_name: str
    predictor_version: str
    resource_category: str
    confidence: float | None = None
    estimated_costs: tuple[CostEstimate, ...] = ()

    def __post_init__(self) -> None:
        _identifier(self.candidate_id, "candidate_id")
        _bounded_string(self.predictor_name, "predictor_name")
        _bounded_string(self.predictor_version, "predictor_version", 64)
        if not isinstance(self.resource_category, str) or not re.fullmatch(
            r"[a-z][a-z0-9._-]{0,63}", self.resource_category
        ):
            raise DecisionValidationError(
                "resource_category must be a lowercase category slug"
            )
        if self.confidence is not None:
            if (
                isinstance(self.confidence, bool)
                or not isinstance(self.confidence, (int, float))
                or not math.isfinite(self.confidence)
                or not 0 <= self.confidence <= 1
            ):
                raise DecisionValidationError("confidence must be between 0 and 1")
        if len(self.estimated_costs) > 16:
            raise DecisionValidationError(
                "estimated_costs cannot contain more than 16 items"
            )
        if not all(isinstance(item, CostEstimate) for item in self.estimated_costs):
            raise DecisionValidationError(
                "estimated_costs must contain CostEstimate values"
            )

    def to_dict(self) -> dict:
        result = {
            "candidateId": self.candidate_id,
            "predictor": {
                "name": self.predictor_name,
                "version": self.predictor_version,
            },
            "resourceCategory": self.resource_category,
        }
        if self.confidence is not None:
            result["confidence"] = self.confidence
        if self.estimated_costs:
            result["estimatedCosts"] = [item.to_dict() for item in self.estimated_costs]
        return result


@dataclass(frozen=True)
class PolicyContext:
    policy_id: str
    version: str
    sha256: str

    def __post_init__(self) -> None:
        _identifier(self.policy_id, "policy_id")
        _bounded_string(self.version, "policy version", 64)
        if not isinstance(self.sha256, str) or not _SHA256.fullmatch(self.sha256):
            raise DecisionValidationError(
                "policy sha256 must be 64 lowercase hexadecimal characters"
            )

    def to_dict(self) -> dict[str, str]:
        return {
            "policyId": self.policy_id,
            "version": self.version,
            "sha256": self.sha256,
        }


@dataclass(frozen=True)
class Decision:
    result: DecisionResult | str
    reason_code: str
    matched_rule_ids: tuple[str, ...] = ()

    def __post_init__(self) -> None:
        try:
            result = DecisionResult(self.result)
        except ValueError as exc:
            raise DecisionValidationError(
                "decision result must be allow, deny, or defer"
            ) from exc
        if not isinstance(self.reason_code, str) or not _REASON_CODE.fullmatch(
            self.reason_code
        ):
            raise DecisionValidationError("reason_code must be a stable lowercase code")
        if len(self.matched_rule_ids) > 128:
            raise DecisionValidationError(
                "matched_rule_ids cannot contain more than 128 items"
            )
        for rule_id in self.matched_rule_ids:
            _identifier(rule_id, "matched_rule_id")
        if len(self.matched_rule_ids) != len(set(self.matched_rule_ids)):
            raise DecisionValidationError("matched_rule_ids must be unique")
        object.__setattr__(self, "result", result)

    def to_dict(self) -> dict:
        return {
            "result": self.result.value,
            "reasonCode": self.reason_code,
            "matchedRuleIds": list(self.matched_rule_ids),
        }


@dataclass(frozen=True)
class AdapterAction:
    name: str
    version: str
    action_id: str

    def __post_init__(self) -> None:
        _bounded_string(self.name, "adapter name")
        _bounded_string(self.version, "adapter version", 64)
        _identifier(self.action_id, "action_id")

    def to_dict(self) -> dict[str, str]:
        return {"name": self.name, "version": self.version, "actionId": self.action_id}


@dataclass(frozen=True)
class Outcome:
    status: OutcomeStatus | str
    observed_at: str
    latency_ms: int | float | None = None
    error_code: str | None = None

    def __post_init__(self) -> None:
        try:
            status = OutcomeStatus(self.status)
        except ValueError as exc:
            raise DecisionValidationError("unsupported outcome status") from exc
        _timestamp(self.observed_at, "observed_at")
        if self.latency_ms is not None:
            _finite_nonnegative(self.latency_ms, "latency_ms")
            if self.latency_ms > 3_600_000:
                raise DecisionValidationError("latency_ms exceeds one hour")
        if self.error_code is not None and not _REASON_CODE.fullmatch(self.error_code):
            raise DecisionValidationError("error_code must be a stable lowercase code")
        object.__setattr__(self, "status", status)

    def to_dict(self) -> dict:
        result = {"status": self.status.value, "observedAt": self.observed_at}
        if self.latency_ms is not None:
            result["latencyMs"] = self.latency_ms
        if self.error_code is not None:
            result["errorCode"] = self.error_code
        return result


@dataclass(frozen=True)
class DecisionRecord:
    decision_id: str
    occurred_at: str
    candidate: Candidate
    policy_context: PolicyContext
    decision: Decision
    trace_id: str | None = None
    parent_decision_id: str | None = None
    adapter: AdapterAction | None = None
    outcome: Outcome | None = None
    schema_version: str = SCHEMA_VERSION

    def __post_init__(self) -> None:
        _identifier(self.decision_id, "decision_id")
        _timestamp(self.occurred_at, "occurred_at")
        if self.trace_id is not None:
            _identifier(self.trace_id, "trace_id")
        if self.parent_decision_id is not None:
            _identifier(self.parent_decision_id, "parent_decision_id")
        if self.schema_version != SCHEMA_VERSION:
            raise DecisionValidationError("unsupported decision schema version")
        if not isinstance(self.candidate, Candidate):
            raise DecisionValidationError("candidate must be a Candidate")
        if not isinstance(self.policy_context, PolicyContext):
            raise DecisionValidationError("policy_context must be a PolicyContext")
        if not isinstance(self.decision, Decision):
            raise DecisionValidationError("decision must be a Decision")
        if self.adapter is not None and not isinstance(self.adapter, AdapterAction):
            raise DecisionValidationError("adapter must be an AdapterAction")
        if self.outcome is not None and not isinstance(self.outcome, Outcome):
            raise DecisionValidationError("outcome must be an Outcome")

    def to_dict(self) -> dict:
        result = {
            "schemaVersion": self.schema_version,
            "decisionId": self.decision_id,
            "occurredAt": self.occurred_at,
            "candidate": self.candidate.to_dict(),
            "policyContext": self.policy_context.to_dict(),
            "decision": self.decision.to_dict(),
        }
        if self.trace_id is not None:
            result["traceId"] = self.trace_id
        if self.parent_decision_id is not None:
            result["parentDecisionId"] = self.parent_decision_id
        if self.adapter is not None:
            result["adapter"] = self.adapter.to_dict()
        if self.outcome is not None:
            result["outcome"] = self.outcome.to_dict()
        return result


def create_decision_record(
    candidate: Candidate,
    policy_context: PolicyContext,
    decision: Decision,
    *,
    adapter: AdapterAction | None = None,
    outcome: Outcome | None = None,
    trace_id: str | None = None,
    parent_decision_id: str | None = None,
    clock: Clock | None = None,
    id_provider: IdProvider | None = None,
    occurred_at: str | None = None,
) -> DecisionRecord:
    """Create a validated record from caller/policy supplied data.

    The default clock is UTC and the default ID provider is UUID4. Both are
    injectable so tests and distributed callers can supply deterministic IDs.
    """
    now = (clock or (lambda: datetime.now(timezone.utc)))()
    timestamp = occurred_at or _format_datetime(now)
    generated_id = (id_provider or uuid.uuid4)()
    if isinstance(generated_id, uuid.UUID):
        generated_id = str(generated_id)
    if not isinstance(generated_id, str):
        raise DecisionValidationError("id_provider must return a string or UUID")
    return DecisionRecord(
        decision_id=generated_id,
        occurred_at=timestamp,
        candidate=candidate,
        policy_context=policy_context,
        decision=decision,
        adapter=adapter,
        outcome=outcome,
        trace_id=trace_id,
        parent_decision_id=parent_decision_id,
    )


def record_outcome(record: DecisionRecord, outcome: Outcome) -> DecisionRecord:
    """Attach the first observed outcome without mutating the original record."""
    if not isinstance(record, DecisionRecord):
        raise DecisionValidationError("record must be a DecisionRecord")
    if record.outcome is not None:
        raise DecisionValidationError("an outcome is already attached to this decision")
    if not isinstance(outcome, Outcome):
        raise DecisionValidationError("outcome must be an Outcome")
    return replace(record, outcome=outcome)


async def create_decision_record_async(*args, **kwargs) -> DecisionRecord:
    """Async-compatible entry point with the same pure semantics as the sync API."""
    return create_decision_record(*args, **kwargs)


async def record_outcome_async(
    record: DecisionRecord,
    outcome: Outcome,
) -> DecisionRecord:
    """Async-compatible outcome attachment; does not create tasks or I/O."""
    return record_outcome(record, outcome)
