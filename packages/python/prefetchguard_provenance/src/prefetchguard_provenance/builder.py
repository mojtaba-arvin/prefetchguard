"""Metadata-only W3C PROV-inspired bundle construction and graph validation."""

from __future__ import annotations

import hashlib
import json
import re
import uuid
from datetime import datetime, timezone
from typing import Any, Callable, Mapping

SCHEMA_VERSION = "1.0.0"
_ID = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._:-]{0,127}$")
_ENTITY_TYPES = {
    "candidate",
    "decision",
    "policy",
    "adapter_action",
    "outcome",
    "resource_reference",
}
_ACTIVITY_TYPES = {
    "policy_evaluation",
    "adapter_execution",
    "outcome_observation",
    "telemetry_export",
}
_AGENT_TYPES = {
    "predictor",
    "prefetchguard_sdk",
    "policy_engine",
    "adapter",
    "operator",
    "collector",
}
_RELATION_TYPES = {
    "used",
    "wasGeneratedBy",
    "wasAssociatedWith",
    "wasDerivedFrom",
    "wasInformedBy",
    "wasAttributedTo",
}
_RELATION_ENDPOINTS = {
    "used": ("activity", "entity"),
    "wasGeneratedBy": ("entity", "activity"),
    "wasAssociatedWith": ("activity", "agent"),
    "wasDerivedFrom": ("entity", "entity"),
    "wasInformedBy": ("activity", "activity"),
    "wasAttributedTo": ("entity", "agent"),
}
_ENTITY_ATTRIBUTES = {
    "resourceCategory",
    "policyVersion",
    "decisionResult",
    "reasonCode",
    "outcomeStatus",
    "redacted",
    "referenceKind",
}
_MISSING_ELEMENTS = {
    "candidate",
    "decision",
    "policy",
    "adapter_action",
    "outcome",
    "agent",
    "relation",
}


class ProvenanceValidationError(ValueError):
    """Raised when a provenance bundle violates its schema or graph invariants."""


def _identifier(value: Any, field: str) -> None:
    if not isinstance(value, str) or not _ID.fullmatch(value):
        raise ProvenanceValidationError(f"{field} must be a bounded opaque identifier")


def _timestamp(value: Any, field: str) -> datetime:
    if not isinstance(value, str) or not re.fullmatch(
        r"^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}(?:\.\d+)?(?:Z|[+-]\d{2}:\d{2})$", value
    ):
        raise ProvenanceValidationError(f"{field} must be RFC 3339 with an explicit timezone")
    try:
        parsed = datetime.fromisoformat(value.replace("Z", "+00:00"))
    except ValueError as exc:
        raise ProvenanceValidationError(f"{field} is not a valid timestamp") from exc
    if parsed.tzinfo is None or parsed.utcoffset() is None:
        raise ProvenanceValidationError(f"{field} must include a timezone")
    return parsed


def _keys(value: Any, required: set[str], optional: set[str], field: str) -> None:
    if not isinstance(value, dict) or required - set(value) or set(value) - required - optional:
        raise ProvenanceValidationError(f"{field} has missing or unsupported fields")


def _validate_nodes(
    bundle: Mapping[str, Any],
) -> tuple[dict[str, tuple[str, dict]], dict[str, datetime]]:
    nodes: dict[str, tuple[str, dict]] = {}
    entity_times: dict[str, datetime] = {}
    for entity in bundle["entities"]:
        _keys(entity, {"id", "type", "createdAt"}, {"attributes"}, "entity")
        _identifier(entity["id"], "entity id")
        if entity["type"] not in _ENTITY_TYPES:
            raise ProvenanceValidationError("unsupported entity type")
        entity_times[entity["id"]] = _timestamp(entity["createdAt"], "entity createdAt")
        attributes = entity.get("attributes", {})
        if not isinstance(attributes, dict) or set(attributes) - _ENTITY_ATTRIBUTES:
            raise ProvenanceValidationError("entity attributes contain unsupported fields")
        if "resourceCategory" in attributes and (
            not isinstance(attributes["resourceCategory"], str)
            or len(attributes["resourceCategory"]) > 64
        ):
            raise ProvenanceValidationError("resourceCategory must be a bounded string")
        if "policyVersion" in attributes and (
            not isinstance(attributes["policyVersion"], str)
            or len(attributes["policyVersion"]) > 64
        ):
            raise ProvenanceValidationError("policyVersion must be a bounded string")
        if "decisionResult" in attributes and attributes["decisionResult"] not in {
            "allow",
            "deny",
            "defer",
        }:
            raise ProvenanceValidationError("unsupported decisionResult")
        if "reasonCode" in attributes and (
            not isinstance(attributes["reasonCode"], str)
            or not re.fullmatch(r"^[a-z][a-z0-9_]{0,63}$", attributes["reasonCode"])
        ):
            raise ProvenanceValidationError("reasonCode must be a stable lowercase code")
        if "outcomeStatus" in attributes and attributes["outcomeStatus"] not in {
            "hit",
            "miss",
            "unused",
            "failed",
            "cancelled",
            "unknown",
        }:
            raise ProvenanceValidationError("unsupported outcomeStatus")
        if "redacted" in attributes and not isinstance(attributes["redacted"], bool):
            raise ProvenanceValidationError("redacted must be boolean")
        if "referenceKind" in attributes and attributes["referenceKind"] not in {
            "document",
            "record",
            "tool_resource",
            "other",
        }:
            raise ProvenanceValidationError("unsupported referenceKind")
        if entity["type"] == "resource_reference" and (
            attributes.get("redacted") is not True or "referenceKind" not in attributes
        ):
            raise ProvenanceValidationError("resource references must be redacted and typed")
        if entity["id"] in nodes:
            raise ProvenanceValidationError("node IDs must be unique across all node types")
        nodes[entity["id"]] = ("entity", entity)
    activity_times: dict[str, tuple[datetime, datetime]] = {}
    for activity in bundle["activities"]:
        _keys(activity, {"id", "type", "startedAt", "endedAt"}, set(), "activity")
        _identifier(activity["id"], "activity id")
        if activity["type"] not in _ACTIVITY_TYPES:
            raise ProvenanceValidationError("unsupported activity type")
        started = _timestamp(activity["startedAt"], "activity startedAt")
        ended = _timestamp(activity["endedAt"], "activity endedAt")
        if ended < started:
            raise ProvenanceValidationError("activity endedAt cannot precede startedAt")
        activity_times[activity["id"]] = (started, ended)
        if activity["id"] in nodes:
            raise ProvenanceValidationError("node IDs must be unique across all node types")
        nodes[activity["id"]] = ("activity", activity)
    for agent in bundle["agents"]:
        _keys(agent, {"id", "type", "name", "version"}, set(), "agent")
        _identifier(agent["id"], "agent id")
        if agent["type"] not in _AGENT_TYPES:
            raise ProvenanceValidationError("unsupported agent type")
        if not isinstance(agent["name"], str) or not 1 <= len(agent["name"]) <= 128:
            raise ProvenanceValidationError("agent name must contain 1..128 characters")
        if not isinstance(agent["version"], str) or not 1 <= len(agent["version"]) <= 64:
            raise ProvenanceValidationError("agent version must contain 1..64 characters")
        if agent["id"] in nodes:
            raise ProvenanceValidationError("node IDs must be unique across all node types")
        nodes[agent["id"]] = ("agent", agent)
    return nodes, entity_times | {key: value[1] for key, value in activity_times.items()}


def _validate_relations(
    bundle: Mapping[str, Any], nodes: Mapping[str, tuple[str, dict]]
) -> set[tuple[str, str, str]]:
    seen: set[tuple[str, str, str]] = set()
    for relation in bundle["relations"]:
        _keys(relation, {"type", "from", "to"}, set(), "relation")
        if relation["type"] not in _RELATION_TYPES:
            raise ProvenanceValidationError("unsupported relation type")
        _identifier(relation["from"], "relation from")
        _identifier(relation["to"], "relation to")
        source = nodes.get(relation["from"])
        target = nodes.get(relation["to"])
        if source is None or target is None:
            raise ProvenanceValidationError("relation contains a dangling reference")
        expected = _RELATION_ENDPOINTS[relation["type"]]
        if (source[0], target[0]) != expected:
            raise ProvenanceValidationError("relation endpoints have invalid node types")
        key = (relation["type"], relation["from"], relation["to"])
        if key in seen:
            raise ProvenanceValidationError("duplicate relations are not allowed")
        seen.add(key)
    return seen


def _has(relations: set[tuple[str, str, str]], kind: str, source: str, target: str) -> bool:
    return (kind, source, target) in relations


def _validate_semantics(
    bundle: Mapping[str, Any],
    nodes: Mapping[str, tuple[str, dict]],
    relations: set[tuple[str, str, str]],
    times: Mapping[str, datetime],
) -> None:
    entities = [node for node_type, node in nodes.values() if node_type == "entity"]
    activities = [node for node_type, node in nodes.values() if node_type == "activity"]
    agents = [node for node_type, node in nodes.values() if node_type == "agent"]
    by_type = {kind: [n for n in entities if n["type"] == kind] for kind in _ENTITY_TYPES}
    for decision in by_type["decision"]:
        generators = [
            activity
            for activity in activities
            if _has(relations, "wasGeneratedBy", decision["id"], activity["id"])
        ]
        if len(generators) != 1 or generators[0]["type"] != "policy_evaluation":
            raise ProvenanceValidationError(
                "each decision must be generated by one policy_evaluation"
            )
        evaluation = generators[0]
        used_entities = [
            entity for entity in entities if _has(relations, "used", evaluation["id"], entity["id"])
        ]
        if sum(item["type"] == "candidate" for item in used_entities) != 1:
            raise ProvenanceValidationError("policy evaluation must use exactly one candidate")
        if sum(item["type"] == "policy" for item in used_entities) != 1:
            raise ProvenanceValidationError("policy evaluation must use exactly one policy")
        associated = [
            agent
            for agent in agents
            if _has(relations, "wasAssociatedWith", evaluation["id"], agent["id"])
        ]
        if not any(agent["type"] in {"policy_engine", "prefetchguard_sdk"} for agent in associated):
            raise ProvenanceValidationError(
                "policy evaluation must be associated with a policy agent"
            )
    for action in by_type["adapter_action"]:
        generators = [
            activity
            for activity in activities
            if _has(relations, "wasGeneratedBy", action["id"], activity["id"])
        ]
        if len(generators) != 1 or generators[0]["type"] != "adapter_execution":
            raise ProvenanceValidationError("adapter action must be generated by adapter_execution")
        execution = generators[0]
        associated = [
            agent
            for agent in agents
            if _has(relations, "wasAssociatedWith", execution["id"], agent["id"])
        ]
        if not any(agent["type"] == "adapter" for agent in associated):
            raise ProvenanceValidationError(
                "adapter execution must be associated with an adapter agent"
            )
        if not any(
            entity["type"] == "decision" and _has(relations, "used", execution["id"], entity["id"])
            for entity in entities
        ):
            raise ProvenanceValidationError("adapter execution must use its decision entity")
    for outcome in by_type["outcome"]:
        generators = [
            activity
            for activity in activities
            if _has(relations, "wasGeneratedBy", outcome["id"], activity["id"])
        ]
        if len(generators) != 1 or generators[0]["type"] != "outcome_observation":
            raise ProvenanceValidationError("outcome must be generated by outcome_observation")
        observer = generators[0]
        if not any(
            entity["type"] in {"decision", "adapter_action"}
            and _has(relations, "used", observer["id"], entity["id"])
            for entity in entities
        ):
            raise ProvenanceValidationError(
                "outcome observation must use its decision or adapter action"
            )
    for relation in relations:
        kind, source, target = relation
        if kind == "wasGeneratedBy":
            if times[source] < times[target]:
                raise ProvenanceValidationError(
                    "generated entity cannot predate its generating activity"
                )
    completeness = bundle["completeness"]
    missing = set(completeness["missingElements"])
    if completeness["state"] == "complete" and missing:
        raise ProvenanceValidationError("complete bundle cannot list missing elements")
    if completeness["state"] == "awaiting_outcome":
        if "outcome" not in missing or not by_type["adapter_action"]:
            raise ProvenanceValidationError(
                "awaiting_outcome requires an action and missing outcome"
            )
        if by_type["outcome"]:
            raise ProvenanceValidationError("awaiting_outcome cannot already contain an outcome")
    if completeness["state"] == "partial" and not missing:
        raise ProvenanceValidationError("partial bundle must identify missing elements")
    if "candidate" not in missing and not by_type["candidate"]:
        raise ProvenanceValidationError("candidate completeness claim is inconsistent")
    if "decision" not in missing and not by_type["decision"]:
        raise ProvenanceValidationError("decision completeness claim is inconsistent")
    if "policy" not in missing and not by_type["policy"]:
        raise ProvenanceValidationError("policy completeness claim is inconsistent")
    if (
        "adapter_action" not in missing
        and not by_type["adapter_action"]
        and any(
            item.get("attributes", {}).get("decisionResult") == "allow"
            for item in by_type["decision"]
        )
    ):
        raise ProvenanceValidationError(
            "adapter action completeness claim is inconsistent for allow"
        )
    if "outcome" not in missing and by_type["adapter_action"] and not by_type["outcome"]:
        raise ProvenanceValidationError("outcome completeness claim is inconsistent")


def validate_bundle(bundle: Any) -> dict[str, Any]:
    """Validate bundle shape, references, PROV relation directions and lifecycle semantics."""
    _keys(
        bundle,
        {
            "schemaVersion",
            "bundleId",
            "generatedAt",
            "completeness",
            "entities",
            "activities",
            "agents",
            "relations",
        },
        set(),
        "bundle",
    )
    if bundle["schemaVersion"] != SCHEMA_VERSION:
        raise ProvenanceValidationError("unsupported provenance schema version")
    _identifier(bundle["bundleId"], "bundleId")
    _timestamp(bundle["generatedAt"], "generatedAt")
    completeness = bundle["completeness"]
    _keys(completeness, {"state", "missingElements"}, set(), "completeness")
    if completeness["state"] not in {"complete", "awaiting_outcome", "partial"}:
        raise ProvenanceValidationError("unsupported completeness state")
    missing = completeness["missingElements"]
    if (
        not isinstance(missing, list)
        or len(missing) != len(set(missing))
        or set(missing) - _MISSING_ELEMENTS
    ):
        raise ProvenanceValidationError("missingElements must be a unique list of known values")
    for name in ("entities", "activities", "agents", "relations"):
        if not isinstance(bundle[name], list) or not bundle[name]:
            raise ProvenanceValidationError(f"{name} must be a non-empty array")
    nodes, times = _validate_nodes(bundle)
    relations = _validate_relations(bundle, nodes)
    _validate_semantics(bundle, nodes, relations, times)
    return json.loads(json.dumps(bundle, sort_keys=True, separators=(",", ":"), allow_nan=False))


def create_bundle(
    *,
    completeness: Mapping[str, Any],
    entities: list[Mapping[str, Any]],
    activities: list[Mapping[str, Any]],
    agents: list[Mapping[str, Any]],
    relations: list[Mapping[str, Any]],
    bundle_id: str | None = None,
    generated_at: str | None = None,
    clock: Callable[[], datetime] | None = None,
    id_provider: Callable[[], str] | None = None,
) -> dict[str, Any]:
    """Build and validate a bundle using injectable clock and ID providers."""
    if generated_at is None:
        now = (clock or (lambda: datetime.now(timezone.utc)))()
        if now.tzinfo is None or now.utcoffset() is None:
            raise ProvenanceValidationError("clock must return a timezone-aware datetime")
        generated_at = now.isoformat().replace("+00:00", "Z")
    identifier = bundle_id or (id_provider or (lambda: str(uuid.uuid4())))()
    bundle = {
        "schemaVersion": SCHEMA_VERSION,
        "bundleId": identifier,
        "generatedAt": generated_at,
        "completeness": dict(completeness),
        "entities": [dict(item) for item in entities],
        "activities": [dict(item) for item in activities],
        "agents": [dict(item) for item in agents],
        "relations": [dict(item) for item in relations],
    }
    return validate_bundle(bundle)


def export_json(bundle: Mapping[str, Any]) -> str:
    """Return canonical compact JSON after validating the complete graph."""
    validated = validate_bundle(dict(bundle))
    return json.dumps(validated, sort_keys=True, separators=(",", ":"), ensure_ascii=False)


def parse_bundle(source: str) -> dict[str, Any]:
    """Parse JSON text and validate the graph before returning normalized data."""
    if not isinstance(source, str) or len(source.encode("utf-8")) > 2_097_152:
        raise ProvenanceValidationError("bundle source must be text no larger than 2 MiB")
    try:
        parsed = json.loads(source)
    except json.JSONDecodeError as exc:
        raise ProvenanceValidationError("bundle JSON could not be parsed") from exc
    return validate_bundle(parsed)


def create_decision_bundle(
    record: Any,
    *,
    evaluation_started_at: str,
    evaluation_ended_at: str,
    adapter_started_at: str | None = None,
    adapter_ended_at: str | None = None,
    policy_agent_version: str = "1.0.0-rc.1",
    generated_at: str | None = None,
    clock: Callable[[], datetime] | None = None,
) -> dict[str, Any]:
    """Build provenance directly from the shared Python core DecisionRecord.

    Activity timestamps are explicit inputs because the core decision record
    intentionally does not invent evaluation or adapter duration.
    """
    try:
        from prefetchguard_core.decision import DecisionRecord
    except ImportError as exc:
        raise ProvenanceValidationError(
            "install the prefetchguard-core package to adapt decision records"
        ) from exc
    if not isinstance(record, DecisionRecord):
        raise ProvenanceValidationError("record must be a core DecisionRecord")
    evaluation_start = _timestamp(evaluation_started_at, "evaluation_started_at")
    evaluation_end = _timestamp(evaluation_ended_at, "evaluation_ended_at")
    if evaluation_end < evaluation_start:
        raise ProvenanceValidationError("policy evaluation end cannot precede its start")
    decision_time = _timestamp(record.occurred_at, "decision occurredAt")
    if decision_time < evaluation_end:
        raise ProvenanceValidationError("decision cannot predate policy evaluation completion")

    digest = hashlib.sha256(record.decision_id.encode("utf-8")).hexdigest()[:20]
    policy_agent_id = f"policy-agent-{digest}"
    evaluation_id = f"policy-evaluation-{digest}"
    entities = [
        {
            "id": record.candidate.candidate_id,
            "type": "candidate",
            "createdAt": evaluation_started_at,
            "attributes": {"resourceCategory": record.candidate.resource_category},
        },
        {
            "id": record.policy_context.policy_id,
            "type": "policy",
            "createdAt": evaluation_started_at,
            "attributes": {"policyVersion": record.policy_context.version},
        },
        {
            "id": record.decision_id,
            "type": "decision",
            "createdAt": record.occurred_at,
            "attributes": {
                "decisionResult": record.decision.result.value,
                "reasonCode": record.decision.reason_code,
            },
        },
    ]
    activities = [
        {
            "id": evaluation_id,
            "type": "policy_evaluation",
            "startedAt": evaluation_started_at,
            "endedAt": evaluation_ended_at,
        }
    ]
    agents = [
        {
            "id": policy_agent_id,
            "type": "prefetchguard_sdk",
            "name": "prefetchguard-python-core",
            "version": policy_agent_version,
        }
    ]
    relations = [
        {"type": "used", "from": evaluation_id, "to": record.candidate.candidate_id},
        {"type": "used", "from": evaluation_id, "to": record.policy_context.policy_id},
        {"type": "wasGeneratedBy", "from": record.decision_id, "to": evaluation_id},
        {"type": "wasAssociatedWith", "from": evaluation_id, "to": policy_agent_id},
    ]

    action_id = None
    if record.adapter is not None:
        if adapter_started_at is None or adapter_ended_at is None:
            raise ProvenanceValidationError(
                "adapter_started_at and adapter_ended_at are required when an adapter action exists"
            )
        adapter_start = _timestamp(adapter_started_at, "adapter_started_at")
        adapter_end = _timestamp(adapter_ended_at, "adapter_ended_at")
        if adapter_end < adapter_start:
            raise ProvenanceValidationError("adapter execution end cannot precede its start")
        action_id = record.adapter.action_id
        execution_id = f"adapter-execution-{digest}"
        adapter_name_hash = hashlib.sha256(record.adapter.name.encode()).hexdigest()[:20]
        adapter_agent_id = f"adapter-agent-{adapter_name_hash}"
        entities.append(
            {
                "id": action_id,
                "type": "adapter_action",
                "createdAt": adapter_ended_at,
            }
        )
        activities.append(
            {
                "id": execution_id,
                "type": "adapter_execution",
                "startedAt": adapter_started_at,
                "endedAt": adapter_ended_at,
            }
        )
        agents.append(
            {
                "id": adapter_agent_id,
                "type": "adapter",
                "name": record.adapter.name,
                "version": record.adapter.version,
            }
        )
        relations.extend(
            [
                {"type": "used", "from": execution_id, "to": record.decision_id},
                {"type": "wasGeneratedBy", "from": action_id, "to": execution_id},
                {"type": "wasAssociatedWith", "from": execution_id, "to": adapter_agent_id},
            ]
        )

    if record.outcome is not None:
        outcome_id = f"outcome-{digest}"
        observation_id = f"outcome-observation-{digest}"
        observed_at = record.outcome.observed_at
        entities.append(
            {
                "id": outcome_id,
                "type": "outcome",
                "createdAt": observed_at,
                "attributes": {"outcomeStatus": record.outcome.status.value},
            }
        )
        activities.append(
            {
                "id": observation_id,
                "type": "outcome_observation",
                "startedAt": observed_at,
                "endedAt": observed_at,
            }
        )
        relations.extend(
            [
                {
                    "type": "used",
                    "from": observation_id,
                    "to": action_id or record.decision_id,
                },
                {"type": "wasGeneratedBy", "from": outcome_id, "to": observation_id},
                {"type": "wasAssociatedWith", "from": observation_id, "to": policy_agent_id},
            ]
        )

    if record.decision.result.value == "allow" and action_id is None:
        missing = ["adapter_action"]
        if record.outcome is None:
            missing.append("outcome")
        completeness = {"state": "partial", "missingElements": missing}
    elif action_id is not None and record.outcome is None:
        completeness = {"state": "awaiting_outcome", "missingElements": ["outcome"]}
    else:
        completeness = {"state": "complete", "missingElements": []}

    return create_bundle(
        completeness=completeness,
        entities=entities,
        activities=activities,
        agents=agents,
        relations=relations,
        bundle_id=f"bundle-{digest}",
        generated_at=generated_at,
        clock=clock,
    )
