"""Deterministic policy validation and evaluation without I/O or code execution."""

from __future__ import annotations

import hashlib
import json
import math
import re
from dataclasses import dataclass
from typing import Any, Mapping

import yaml
from jsonschema import Draft202012Validator

from .schema import POLICY_SCHEMA

_SCHEMA_VERSION = "1.0.0"
_ID = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._:-]{0,127}$")
_CATEGORY = re.compile(r"^[a-z][a-z0-9._-]{0,63}$")
_REASON = re.compile(r"^[a-z][a-z0-9_]{0,63}$")
_UNITS = {
    "tokens": "token",
    "cpu": "cpu_millisecond",
    "memory": "byte",
    "network": "byte",
    "money": "microdollar",
}
_ALLOWED_WHEN = {
    "minConfidence",
    "resourceCategories",
    "maxEstimatedCosts",
    "dataSaverMode",
    "maxCandidateAgeMs",
    "minRemainingTtlMs",
}


class PolicyValidationError(ValueError):
    """Raised when a policy document or evaluation context is invalid."""


@dataclass(frozen=True)
class EvaluationContext:
    """Known runtime facts; omitted values remain unknown, never default to zero/false."""

    confidence: float | None = None
    resource_category: str | None = None
    estimated_costs: Mapping[str, tuple[float, str]] | None = None
    data_saver_mode: bool | None = None
    candidate_age_ms: float | None = None
    remaining_ttl_ms: float | None = None

    def __post_init__(self) -> None:
        if self.confidence is not None and (
            isinstance(self.confidence, bool)
            or not isinstance(self.confidence, (int, float))
            or not math.isfinite(self.confidence)
            or not 0 <= self.confidence <= 1
        ):
            raise PolicyValidationError("confidence must be between 0 and 1")
        if self.resource_category is not None and (
            not isinstance(self.resource_category, str)
            or not _CATEGORY.fullmatch(self.resource_category)
        ):
            raise PolicyValidationError("resource_category must be a category slug")
        if self.data_saver_mode is not None and not isinstance(self.data_saver_mode, bool):
            raise PolicyValidationError("data_saver_mode must be boolean or unknown")
        for field, value in (
            ("candidate_age_ms", self.candidate_age_ms),
            ("remaining_ttl_ms", self.remaining_ttl_ms),
        ):
            _nonnegative(value, field, optional=True)
        if self.estimated_costs is not None:
            if not isinstance(self.estimated_costs, Mapping):
                raise PolicyValidationError("estimated_costs must be a mapping")
            for resource, estimate in self.estimated_costs.items():
                if resource not in _UNITS or not isinstance(estimate, tuple) or len(estimate) != 2:
                    raise PolicyValidationError("estimated cost must be (amount, unit) by resource")
                amount, unit = estimate
                _nonnegative(amount, "estimated cost")
                if unit != _UNITS[resource]:
                    raise PolicyValidationError("estimated cost resource and unit do not match")


@dataclass(frozen=True)
class PolicyDecision:
    result: str
    reason_code: str
    matched_rule_ids: tuple[str, ...]
    policy_id: str
    policy_version: str
    policy_sha256: str

    def to_dict(self) -> dict[str, Any]:
        return {
            "result": self.result,
            "reasonCode": self.reason_code,
            "matchedRuleIds": list(self.matched_rule_ids),
            "policyContext": {
                "policyId": self.policy_id,
                "version": self.policy_version,
                "sha256": self.policy_sha256,
            },
        }

    def to_core_types(self):
        """Adapt the result to the shared Python core Decision and PolicyContext."""
        try:
            from prefetchguard_core.decision import Decision, PolicyContext
        except ImportError as exc:
            raise RuntimeError(
                "install the prefetchguard-core package to adapt policy results"
            ) from exc
        return (
            Decision(
                result=self.result,
                reason_code=self.reason_code,
                matched_rule_ids=self.matched_rule_ids,
            ),
            PolicyContext(
                policy_id=self.policy_id,
                version=self.policy_version,
                sha256=self.policy_sha256,
            ),
        )


def _nonnegative(value: Any, field: str, *, optional: bool = False) -> None:
    if optional and value is None:
        return
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise PolicyValidationError(f"{field} must be numeric")
    if not math.isfinite(value) or value < 0:
        raise PolicyValidationError(f"{field} must be finite and non-negative")


def _identifier(value: Any, field: str) -> None:
    if not isinstance(value, str) or not _ID.fullmatch(value):
        raise PolicyValidationError(f"{field} must be a bounded identifier")


def _category(value: Any, field: str) -> None:
    if not isinstance(value, str) or not _CATEGORY.fullmatch(value):
        raise PolicyValidationError(f"{field} must be a category slug")


def _validate_cost_limit(limit: Any) -> None:
    if not isinstance(limit, dict) or set(limit) != {"resource", "amount", "unit"}:
        raise PolicyValidationError("cost limit must contain resource, amount and unit only")
    resource = limit["resource"]
    if resource not in _UNITS or limit["unit"] != _UNITS[resource]:
        raise PolicyValidationError("cost limit resource and unit do not match")
    _nonnegative(limit["amount"], "cost limit amount")


def validate_policy(document: Any) -> dict[str, Any]:
    """Validate the canonical 1.0.0 policy contract and return a normalized copy."""
    if not isinstance(document, dict):
        raise PolicyValidationError("policy document must be an object")
    schema_errors = list(Draft202012Validator(POLICY_SCHEMA).iter_errors(document))
    if schema_errors:
        location = ".".join(str(part) for part in schema_errors[0].absolute_path)
        raise PolicyValidationError(
            f"policy document does not match canonical schema at {location or '<root>'}"
        )
    allowed = {"schemaVersion", "policyId", "version", "defaultAction", "denyList", "rules"}
    required = {"schemaVersion", "policyId", "version", "defaultAction", "rules"}
    if set(document) - allowed or required - set(document):
        raise PolicyValidationError("policy document has missing or unsupported fields")
    if document["schemaVersion"] != _SCHEMA_VERSION:
        raise PolicyValidationError("unsupported policy schema version")
    _identifier(document["policyId"], "policyId")
    version = document["version"]
    if not isinstance(version, str) or not 1 <= len(version) <= 64:
        raise PolicyValidationError("version must contain 1..64 characters")
    if document["defaultAction"] not in {"deny", "defer"}:
        raise PolicyValidationError("defaultAction must be deny or defer")
    deny_list = document.get("denyList", [])
    if not isinstance(deny_list, list) or len(deny_list) > 1024:
        raise PolicyValidationError("denyList must contain at most 1024 categories")
    for item in deny_list:
        _category(item, "denyList item")
    if len(deny_list) != len(set(deny_list)):
        raise PolicyValidationError("denyList entries must be unique")
    rules = document["rules"]
    if not isinstance(rules, list) or len(rules) > 256:
        raise PolicyValidationError("rules must contain at most 256 entries")
    ids: set[str] = set()
    priorities: set[int] = set()
    for rule in rules:
        if not isinstance(rule, dict) or set(rule) != {"id", "priority", "enabled", "when", "then"}:
            raise PolicyValidationError(
                "each rule must contain id, priority, enabled, when and then only"
            )
        _identifier(rule["id"], "rule id")
        if rule["id"] in ids:
            raise PolicyValidationError("rule IDs must be unique")
        ids.add(rule["id"])
        priority = rule["priority"]
        if (
            isinstance(priority, bool)
            or not isinstance(priority, int)
            or not 0 <= priority <= 65535
        ):
            raise PolicyValidationError("rule priority must be an integer from 0 to 65535")
        if priority in priorities:
            raise PolicyValidationError("rule priorities must be unique")
        priorities.add(priority)
        if not isinstance(rule["enabled"], bool):
            raise PolicyValidationError("rule enabled must be boolean")
        conditions = rule["when"]
        if not isinstance(conditions, dict) or not conditions or set(conditions) - _ALLOWED_WHEN:
            raise PolicyValidationError("rule when must contain supported predicates")
        if "minConfidence" in conditions:
            value = conditions["minConfidence"]
            if (
                isinstance(value, bool)
                or not isinstance(value, (int, float))
                or not math.isfinite(value)
                or not 0 <= value <= 1
            ):
                raise PolicyValidationError("minConfidence must be between 0 and 1")
        if "resourceCategories" in conditions:
            values = conditions["resourceCategories"]
            if not isinstance(values, list) or not 1 <= len(values) <= 256:
                raise PolicyValidationError("resourceCategories must be a non-empty bounded list")
            for value in values:
                _category(value, "resourceCategories item")
            if len(values) != len(set(values)):
                raise PolicyValidationError("resourceCategories entries must be unique")
        if "maxEstimatedCosts" in conditions:
            values = conditions["maxEstimatedCosts"]
            if not isinstance(values, list) or not 1 <= len(values) <= 16:
                raise PolicyValidationError("maxEstimatedCosts must be a non-empty bounded list")
            for value in values:
                _validate_cost_limit(value)
        for key in ("maxCandidateAgeMs", "minRemainingTtlMs"):
            if key in conditions:
                _nonnegative(conditions[key], key)
                if conditions[key] > 31_536_000_000:
                    raise PolicyValidationError(f"{key} exceeds one year")
        if "dataSaverMode" in conditions and not isinstance(conditions["dataSaverMode"], bool):
            raise PolicyValidationError("dataSaverMode must be boolean")
        action = rule["then"]
        if not isinstance(action, dict) or set(action) != {"result", "reasonCode"}:
            raise PolicyValidationError("rule then must contain result and reasonCode only")
        if action["result"] not in {"allow", "deny", "defer"}:
            raise PolicyValidationError("rule result must be allow, deny or defer")
        if not isinstance(action["reasonCode"], str) or not _REASON.fullmatch(action["reasonCode"]):
            raise PolicyValidationError("reasonCode must be a stable lowercase code")
    return json.loads(json.dumps(document, allow_nan=False))


def parse_policy(source: str, *, format: str = "auto") -> dict[str, Any]:
    """Parse JSON or safe YAML text; never resolves tags, includes or expressions."""
    if not isinstance(source, str):
        raise PolicyValidationError("policy source must be text")
    if len(source.encode("utf-8")) > 1_048_576:
        raise PolicyValidationError("policy source exceeds 1 MiB")
    try:
        if format == "json" or (format == "auto" and source.lstrip().startswith(("{", "["))):
            parsed = json.loads(source)
        elif format in {"auto", "yaml"}:
            parsed = yaml.safe_load(source)
        else:
            raise PolicyValidationError("format must be auto, json or yaml")
    except (json.JSONDecodeError, yaml.YAMLError) as exc:
        raise PolicyValidationError("policy document could not be parsed") from exc
    return validate_policy(parsed)


def canonical_policy_sha256(policy: Mapping[str, Any]) -> str:
    """Hash normalized JSON, independent of YAML formatting or object key order."""
    normalized = validate_policy(dict(policy))
    encoded = json.dumps(
        normalized,
        sort_keys=True,
        separators=(",", ":"),
        ensure_ascii=False,
        allow_nan=False,
    )
    return hashlib.sha256(encoded.encode("utf-8")).hexdigest()


def _matches(when: Mapping[str, Any], context: EvaluationContext) -> bool:
    if "minConfidence" in when and (
        context.confidence is None or context.confidence < when["minConfidence"]
    ):
        return False
    if "resourceCategories" in when and context.resource_category not in when["resourceCategories"]:
        return False
    if "maxEstimatedCosts" in when:
        estimates = context.estimated_costs or {}
        for limit in when["maxEstimatedCosts"]:
            estimate = estimates.get(limit["resource"])
            if estimate is None or estimate[1] != limit["unit"] or estimate[0] > limit["amount"]:
                return False
    if "dataSaverMode" in when and context.data_saver_mode is not when["dataSaverMode"]:
        return False
    if "maxCandidateAgeMs" in when and (
        context.candidate_age_ms is None or context.candidate_age_ms > when["maxCandidateAgeMs"]
    ):
        return False
    if "minRemainingTtlMs" in when and (
        context.remaining_ttl_ms is None or context.remaining_ttl_ms < when["minRemainingTtlMs"]
    ):
        return False
    return True


def evaluate_policy(policy: Mapping[str, Any] | str, context: EvaluationContext) -> PolicyDecision:
    """Evaluate one candidate context; global deny list precedes first-match rules."""
    normalized = parse_policy(policy) if isinstance(policy, str) else validate_policy(dict(policy))
    if not isinstance(context, EvaluationContext):
        raise PolicyValidationError("context must be an EvaluationContext")
    digest = canonical_policy_sha256(normalized)
    common = (normalized["policyId"], normalized["version"], digest)
    if context.resource_category is not None and context.resource_category in normalized.get(
        "denyList", []
    ):
        return PolicyDecision("deny", "resource_category_denied", (), *common)
    for rule in sorted(normalized["rules"], key=lambda item: item["priority"]):
        if rule["enabled"] and _matches(rule["when"], context):
            return PolicyDecision(
                rule["then"]["result"], rule["then"]["reasonCode"], (rule["id"],), *common
            )
    return PolicyDecision(normalized["defaultAction"], "default_action", (), *common)



def evaluate_policy_core(policy: Mapping[str, Any] | str, context: EvaluationContext):
    """Evaluate a policy and return the shared core Decision and PolicyContext."""
    return evaluate_policy(policy, context).to_core_types()
