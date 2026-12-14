"""Optional PrefetchGuard LlamaIndex adapter."""

from .adapter import (
    AdapterDependencyError,
    AdapterError,
    LlamaIndexPrefetchAdapter,
    PolicyBlockedError,
    ResourceReference,
    UnsupportedLlamaIndexVersion,
    supported_llamaindex_version,
)

__all__ = [
    "AdapterDependencyError",
    "AdapterError",
    "LlamaIndexPrefetchAdapter",
    "PolicyBlockedError",
    "ResourceReference",
    "UnsupportedLlamaIndexVersion",
    "supported_llamaindex_version",
]
