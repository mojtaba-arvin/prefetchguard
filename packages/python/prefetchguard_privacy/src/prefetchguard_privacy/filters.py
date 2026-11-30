"""Privacy-first projections for PrefetchGuard decision and provenance records."""

from __future__ import annotations

import hashlib
import hmac
import json
import math
import re
import unicodedata
from dataclasses import dataclass, field
from typing import Any

_DENIED_FIELDS = {
    "prompt",
    "prompttext",
    "completion",
    "document",
    "documenttext",
    "content",
    "embedding",
    "embeddings",
    "toolarguments",
    "toolresults",
    "arguments",
    "results",
    "headers",
    "authorization",
    "cookie",
    "setcookie",
    "password",
    "secret",
    "apikey",
    "token",
    "query",
    "rawquery",
    "requestbody",
    "responsebody",
    "exception",
    "errormessage",
    "stacktrace",
}
_REASON = re.compile(r"^[a-z][a-z0-9_]{0,63}$")
_IDENTIFIER = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._:-]*$")


class PrivacyError(ValueError):
    """Raised when a safe privacy projection cannot be guaranteed."""


@dataclass(frozen=True)
class PrivacyConfig:
    """Bounds and explicit opt-ins for privacy-safe serialization."""

    pseudonym_key: bytes | None = None
    include_high_cardinality: bool = False
    extra_allowed_fields: frozenset[str] = field(default_factory=frozenset)
    denied_fields: frozenset[str] = field(default_factory=lambda: frozenset(_DENIED_FIELDS))
    max_depth: int = 8
    max_attributes: int = 64
    max_items: int = 128
    max_string_length: int = 256
    max_payload_bytes: int = 16_384

    def __post_init__(self) -> None:
        if self.pseudonym_key is not None:
            if not isinstance(self.pseudonym_key, bytes) or len(self.pseudonym_key) < 16:
                raise ValueError("pseudonym_key must contain at least 16 bytes")
        if not all(isinstance(item, str) for item in self.denied_fields):
            raise ValueError("denied_fields must contain strings")
        if not all(isinstance(item, str) for item in self.extra_allowed_fields):
            raise ValueError("extra_allowed_fields must contain strings")
        for name in (
            "max_depth",
            "max_attributes",
            "max_items",
            "max_string_length",
            "max_payload_bytes",
        ):
            if getattr(self, name) < 1:
                raise ValueError(f"{name} must be positive")


def normalize_key(key: str) -> str:
    """Normalize key spelling before deny-list checks."""
    normalized = unicodedata.normalize("NFKC", key).casefold()
    return "".join(char for char in normalized if char.isalnum())


def pseudonymize(value: str, key: bytes) -> str:
    """Return a deterministic, keyed, non-reversible correlation token."""
    if len(key) < 16:
        raise ValueError("pseudonym key must contain at least 16 bytes")
    digest = hmac.new(key, value.encode("utf-8"), hashlib.sha256).hexdigest()
    return f"pg_{digest[:32]}"


def sanitize_free_text(value: str, *, max_length: int = 256) -> str:
    """Do not forward arbitrary text; return only a bounded redaction marker."""
    if not isinstance(value, str):
        raise PrivacyError("free-text value must be a string")
    if not value:
        return ""
    return "[redacted]"[:max_length]


def _json_size(value: Any) -> int:
    try:
        encoded = json.dumps(
            value,
            ensure_ascii=False,
            allow_nan=False,
            separators=(",", ":"),
        ).encode("utf-8")
    except (TypeError, ValueError, RecursionError) as exc:
        raise PrivacyError("input is not safe JSON data") from exc
    return len(encoded)


def _validate_bounds(value: Any, config: PrivacyConfig, depth: int = 0) -> None:
    if depth > config.max_depth:
        raise PrivacyError("input nesting exceeds configured depth")
    if isinstance(value, dict):
        if len(value) > config.max_attributes:
            raise PrivacyError("input object exceeds configured attribute count")
        for key, nested in value.items():
            if not isinstance(key, str):
                raise PrivacyError("object keys must be strings")
            _validate_bounds(nested, config, depth + 1)
    elif isinstance(value, list):
        if len(value) > config.max_items:
            raise PrivacyError("input list exceeds configured item count")
        for nested in value:
            _validate_bounds(nested, config, depth + 1)


def _check_input(value: Any, config: PrivacyConfig) -> None:
    if _json_size(value) > config.max_payload_bytes:
        raise PrivacyError("input payload exceeds configured size limit")
    _validate_bounds(value, config)


def _safe_string(value: str, config: PrivacyConfig) -> str:
    normalized = unicodedata.normalize("NFKC", value)
    cleaned = "".join(
        char for char in normalized if char in "\t\n" or unicodedata.category(char)[0] != "C"
    )
    return cleaned[: config.max_string_length]


def _safe_scalar(value: Any, config: PrivacyConfig) -> str | int | float | bool | None:
    if value is None or isinstance(value, bool):
        return value
    if isinstance(value, int):
        return value
    if isinstance(value, float):
        if not math.isfinite(value):
            raise PrivacyError("non-finite numeric values are not permitted")
        return value
    if isinstance(value, str):
        return _safe_string(value, config)
    raise PrivacyError("nested or non-scalar extension values are not permitted")


def _identifier(
    value: Any,
    field_name: str,
    config: PrivacyConfig,
) -> str | None:
    if not isinstance(value, str) or not _IDENTIFIER.fullmatch(value):
        raise PrivacyError(f"invalid identifier in {field_name}")
    if len(value) > config.max_string_length:
        raise PrivacyError(f"identifier in {field_name} exceeds configured length")
    if config.include_high_cardinality:
        return value
    if config.pseudonym_key is None:
        return None
    return pseudonymize(value, config.pseudonym_key)


def _put(
    target: dict[str, Any],
    source: dict[str, Any],
    field_name: str,
    config: PrivacyConfig,
    *,
    high_cardinality: bool = False,
) -> None:
    normalized = normalize_key(field_name)
    denied = {normalize_key(item) for item in config.denied_fields}
    if normalized in denied or field_name not in source:
        return
    value = source[field_name]
    if high_cardinality:
        result = _identifier(value, field_name, config)
        if result is not None:
            target[field_name] = result
    else:
        target[field_name] = _safe_scalar(value, config)


def _object(value: Any, label: str, config: PrivacyConfig) -> dict[str, Any]:
    if not isinstance(value, dict):
        raise PrivacyError(f"{label} must be an object")
    if len(value) > config.max_attributes:
        raise PrivacyError(f"{label} exceeds configured attribute count")
    return value


def _costs(value: Any, config: PrivacyConfig) -> list[dict[str, Any]]:
    if not isinstance(value, list) or len(value) > config.max_items:
        raise PrivacyError("estimatedCosts must be a bounded list")
    result = []
    allowed = ("resource", "amount", "unit")
    for item in value:
        source = _object(item, "estimated cost", config)
        cost = {}
        for key in allowed:
            if key in source:
                cost[key] = _safe_scalar(source[key], config)
        if set(cost) != allowed:
            raise PrivacyError("estimated cost is incomplete")
        result.append(cost)
    return result


def _sanitize_candidate(value: Any, config: PrivacyConfig) -> dict[str, Any]:
    source = _object(value, "candidate", config)
    result: dict[str, Any] = {}
    _put(result, source, "candidateId", config, high_cardinality=True)
    _put(result, source, "resourceCategory", config)
    _put(result, source, "confidence", config)
    if "predictor" in source:
        predictor = _object(source["predictor"], "predictor", config)
        safe_predictor = {}
        _put(safe_predictor, predictor, "name", config)
        _put(safe_predictor, predictor, "version", config)
        if safe_predictor:
            result["predictor"] = safe_predictor
    if "estimatedCosts" in source:
        result["estimatedCosts"] = _costs(source["estimatedCosts"], config)
    return result


def _sanitize_policy(value: Any, config: PrivacyConfig) -> dict[str, Any]:
    source = _object(value, "policyContext", config)
    result = {}
    _put(result, source, "policyId", config, high_cardinality=True)
    _put(result, source, "version", config)
    _put(result, source, "sha256", config)
    return result


def _sanitize_decision(value: Any, config: PrivacyConfig) -> dict[str, Any]:
    source = _object(value, "decision", config)
    result = {}
    _put(result, source, "result", config)
    _put(result, source, "reasonCode", config)
    if "matchedRuleIds" in source:
        ids = source["matchedRuleIds"]
        if not isinstance(ids, list) or len(ids) > config.max_items:
            raise PrivacyError("matchedRuleIds must be a bounded list")
        if not all(isinstance(item, str) and _IDENTIFIER.fullmatch(item) for item in ids):
            raise PrivacyError("matchedRuleIds contains an invalid identifier")
        result["matchedRuleIds"] = [_safe_string(item, config) for item in ids]
    return result


def _sanitize_adapter(value: Any, config: PrivacyConfig) -> dict[str, Any]:
    source = _object(value, "adapter", config)
    result = {}
    _put(result, source, "name", config)
    _put(result, source, "version", config)
    _put(result, source, "actionId", config, high_cardinality=True)
    return result


def _sanitize_outcome(value: Any, config: PrivacyConfig) -> dict[str, Any]:
    source = _object(value, "outcome", config)
    result = {}
    _put(result, source, "status", config)
    _put(result, source, "observedAt", config)
    _put(result, source, "latencyMs", config)
    _put(result, source, "errorCode", config)
    return result


def sanitize_decision_record(
    record: dict[str, Any],
    config: PrivacyConfig | None = None,
) -> dict[str, Any]:
    """Return a bounded allow-listed decision projection.

    High-cardinality IDs are omitted by default. Supply a pseudonym key to keep
    deterministic, keyed correlation, or explicitly opt in to raw identifiers.
    """
    config = config or PrivacyConfig()
    _check_input(record, config)
    source = _object(record, "decision record", config)
    result: dict[str, Any] = {}
    _put(result, source, "schemaVersion", config)
    _put(result, source, "decisionId", config, high_cardinality=True)
    _put(result, source, "traceId", config, high_cardinality=True)
    _put(result, source, "parentDecisionId", config, high_cardinality=True)
    _put(result, source, "occurredAt", config)
    if "candidate" in source:
        result["candidate"] = _sanitize_candidate(source["candidate"], config)
    if "policyContext" in source:
        result["policyContext"] = _sanitize_policy(source["policyContext"], config)
    if "decision" in source:
        result["decision"] = _sanitize_decision(source["decision"], config)
    if "adapter" in source:
        result["adapter"] = _sanitize_adapter(source["adapter"], config)
    if "outcome" in source:
        result["outcome"] = _sanitize_outcome(source["outcome"], config)
    for field_name in sorted(config.extra_allowed_fields):
        if field_name in source and normalize_key(field_name) not in {
            normalize_key(item) for item in config.denied_fields
        }:
            result[field_name] = _safe_scalar(source[field_name], config)
    if _json_size(result) > config.max_payload_bytes:
        raise PrivacyError("sanitized output exceeds configured size limit")
    return result


def sanitize_provenance_bundle(
    bundle: dict[str, Any],
    config: PrivacyConfig | None = None,
) -> dict[str, Any]:
    """Sanitize a provenance graph while preserving its references.

    Graph identifiers require either a pseudonym key or an explicit raw-ID opt-in.
    Without either, the graph is blocked rather than emitted with broken links.
    """
    config = config or PrivacyConfig()
    if not config.include_high_cardinality and config.pseudonym_key is None:
        raise PrivacyError("provenance export requires pseudonymization or explicit ID opt-in")
    _check_input(bundle, config)
    source = _object(bundle, "provenance bundle", config)
    required = {
        "schemaVersion",
        "bundleId",
        "generatedAt",
        "completeness",
        "entities",
        "activities",
        "agents",
        "relations",
    }
    if not required.issubset(source):
        raise PrivacyError("provenance bundle is missing required fields")
    result = {}
    for key in ("schemaVersion", "generatedAt"):
        _put(result, source, key, config)
    _put(result, source, "bundleId", config, high_cardinality=True)
    if "completeness" in source:
        completeness = _object(source["completeness"], "completeness", config)
        safe_completeness = {}
        _put(safe_completeness, completeness, "state", config)
        if "missingElements" in completeness:
            missing = completeness["missingElements"]
            if not isinstance(missing, list) or len(missing) > config.max_items:
                raise PrivacyError("missingElements must be a bounded list")
            safe_completeness["missingElements"] = [
                _safe_string(_safe_scalar(item, config), config) for item in missing
            ]
        result["completeness"] = safe_completeness
    for collection, allowed_fields in (
        ("entities", ("id", "type", "createdAt")),
        ("activities", ("id", "type", "startedAt", "endedAt")),
        ("agents", ("id", "type", "name", "version")),
    ):
        items = source.get(collection, [])
        if not isinstance(items, list) or len(items) > config.max_items:
            raise PrivacyError(f"{collection} must be a bounded list")
        safe_items = []
        for item in items:
            node = _object(item, collection[:-1], config)
            if not set(allowed_fields).issubset(node):
                raise PrivacyError(f"{collection[:-1]} is missing required fields")
            safe_node = {}
            for field_name in allowed_fields:
                _put(
                    safe_node,
                    node,
                    field_name,
                    config,
                    high_cardinality=field_name == "id",
                )
            if collection == "entities" and "attributes" in node:
                attrs = _object(node["attributes"], "entity attributes", config)
                safe_attrs = {}
                for field_name in (
                    "resourceCategory",
                    "policyVersion",
                    "decisionResult",
                    "reasonCode",
                    "outcomeStatus",
                    "redacted",
                    "referenceKind",
                ):
                    _put(safe_attrs, attrs, field_name, config)
                if safe_attrs:
                    safe_node["attributes"] = safe_attrs
            safe_items.append(safe_node)
        result[collection] = safe_items
    relations = source.get("relations", [])
    if not isinstance(relations, list) or len(relations) > config.max_items:
        raise PrivacyError("relations must be a bounded list")
    safe_relations = []
    for relation in relations:
        rel = _object(relation, "relation", config)
        if not {"type", "from", "to"}.issubset(rel):
            raise PrivacyError("relation is missing required fields")
        safe_relation = {}
        _put(safe_relation, rel, "type", config)
        _put(safe_relation, rel, "from", config, high_cardinality=True)
        _put(safe_relation, rel, "to", config, high_cardinality=True)
        safe_relations.append(safe_relation)
    result["relations"] = safe_relations
    if _json_size(result) > config.max_payload_bytes:
        raise PrivacyError("sanitized output exceeds configured size limit")
    return result
