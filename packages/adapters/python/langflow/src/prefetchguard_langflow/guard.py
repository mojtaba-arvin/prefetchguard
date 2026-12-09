"""Fail-closed retrieval boundary shared by the Langflow component and tests."""

from __future__ import annotations

from collections.abc import Callable
from typing import Any

from prefetchguard_core.decision import Candidate, Decision, PolicyContext
from prefetchguard_langchain import LangChainPrefetchAdapter
from prefetchguard_policy import (
    EvaluationContext,
    canonical_policy_sha256,
    evaluate_policy,
    parse_policy,
)


def guarded_invoke(
    retriever: Any,
    query: Any,
    candidate: Candidate,
    policy_context: PolicyContext,
    policy_evaluator: Callable[[Candidate, PolicyContext], Decision],
    *,
    policy_timeout_seconds: float = 1.0,
) -> Any:
    """Invoke the supplied retriever exactly once, and only after an Allow.

    The retriever callback is deliberately created here rather than supplied
    by a preceding visual flow node. Deny, Defer, evaluator errors, malformed
    decisions, timeout, and missing retrievers all fail before retrieval.
    """
    invoke = getattr(retriever, "invoke", None)
    if not callable(invoke):
        raise TypeError("retriever must expose a callable invoke method")

    adapter = LangChainPrefetchAdapter(
        retriever,
        policy_evaluator,
        policy_timeout_seconds=policy_timeout_seconds,
    )
    return adapter.invoke(
        candidate,
        policy_context,
        lambda: invoke(query),
    )


def guarded_retrieve(
    retriever: Any,
    query: Any,
    policy_yaml: str,
    *,
    confidence: float,
    resource_category: str,
    candidate_id: str = "langflow-prefetch-candidate",
    predictor_name: str = "langflow",
    predictor_version: str = "0.1.0",
    policy_timeout_seconds: float = 1.0,
) -> Any:
    """Evaluate a supplied policy locally, then guard the real retriever call."""
    if not isinstance(policy_yaml, str) or len(policy_yaml) > 65_536:
        raise ValueError("policy_yaml must be a string no larger than 64 KiB")
    normalized_policy = parse_policy(policy_yaml)
    evaluation_context = EvaluationContext(
        confidence=confidence,
        resource_category=resource_category,
    )
    policy_context = PolicyContext(
        normalized_policy["policyId"],
        normalized_policy["version"],
        canonical_policy_sha256(normalized_policy),
    )
    candidate = Candidate(
        candidate_id=candidate_id,
        predictor_name=predictor_name,
        predictor_version=predictor_version,
        resource_category=resource_category,
        confidence=confidence,
    )
    return guarded_invoke(
        retriever,
        query,
        candidate,
        policy_context,
        lambda _candidate, _policy_context: evaluate_policy(
            normalized_policy, evaluation_context
        ).to_core_types()[0],
        policy_timeout_seconds=policy_timeout_seconds,
    )


async def guarded_aretrieve(
    retriever: Any,
    query: Any,
    policy_yaml: str,
    *,
    confidence: float,
    resource_category: str,
    candidate_id: str = "langflow-prefetch-candidate",
    predictor_name: str = "langflow",
    predictor_version: str = "0.1.0",
    policy_timeout_seconds: float = 1.0,
    retriever_timeout_seconds: float = 5.0,
) -> Any:
    """Asynchronously guard the retriever's native ainvoke call.

    Cancellation is propagated to the retriever task by the shared LangChain
    adapter. A retriever without ainvoke is rejected before any retrieval.
    """
    ainvoke = getattr(retriever, "ainvoke", None)
    if not callable(ainvoke):
        raise TypeError("retriever must expose a callable ainvoke method")
    if not isinstance(policy_yaml, str) or len(policy_yaml) > 65_536:
        raise ValueError("policy_yaml must be a string no larger than 64 KiB")
    normalized_policy = parse_policy(policy_yaml)
    evaluation_context = EvaluationContext(
        confidence=confidence,
        resource_category=resource_category,
    )
    policy_context = PolicyContext(
        normalized_policy["policyId"],
        normalized_policy["version"],
        canonical_policy_sha256(normalized_policy),
    )
    candidate = Candidate(
        candidate_id=candidate_id,
        predictor_name=predictor_name,
        predictor_version=predictor_version,
        resource_category=resource_category,
        confidence=confidence,
    )
    adapter = LangChainPrefetchAdapter(
        retriever,
        lambda _candidate, _policy_context: evaluate_policy(
            normalized_policy, evaluation_context
        ).to_core_types()[0],
        policy_timeout_seconds=policy_timeout_seconds,
        timeout_seconds=retriever_timeout_seconds,
    )
    return await adapter.ainvoke(
        candidate,
        policy_context,
        lambda: ainvoke(query),
    )
