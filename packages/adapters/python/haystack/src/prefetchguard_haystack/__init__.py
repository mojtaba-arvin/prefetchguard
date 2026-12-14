"""Optional Haystack integration for PrefetchGuard."""

from .adapter import (
    HAYSTACK_VERSION,
    HaystackAdapterError,
    HaystackDependencyError,
    HaystackPrefetchAdapter,
    PolicyEvaluationBusy,
    PolicyEvaluationError,
    PolicyEvaluationTimeout,
    UnsupportedHaystackVersion,
    supported_haystack_version,
)

__all__ = [
    "HAYSTACK_VERSION",
    "HaystackAdapterError",
    "HaystackDependencyError",
    "HaystackPrefetchAdapter",
    "PolicyEvaluationBusy",
    "PolicyEvaluationError",
    "PolicyEvaluationTimeout",
    "UnsupportedHaystackVersion",
    "supported_haystack_version",
]
