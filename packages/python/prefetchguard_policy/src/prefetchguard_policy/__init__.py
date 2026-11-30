"""PrefetchGuard deterministic policy evaluation."""

from .evaluator import (
    EvaluationContext,
    PolicyDecision,
    PolicyValidationError,
    canonical_policy_sha256,
    evaluate_policy,
    evaluate_policy_core,
    parse_policy,
    validate_policy,
)

__all__ = [
    "EvaluationContext",
    "PolicyDecision",
    "PolicyValidationError",
    "canonical_policy_sha256",
    "evaluate_policy",
    "evaluate_policy_core",
    "parse_policy",
    "validate_policy",
]

__version__ = "1.0.0-rc.1"
