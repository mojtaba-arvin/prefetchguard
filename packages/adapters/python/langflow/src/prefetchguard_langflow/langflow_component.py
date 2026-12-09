"""Trusted Langflow loader shim for the installed PrefetchGuard component."""

from prefetchguard_langflow.component import (
    PrefetchGuardRetrieverComponent as _PrefetchGuardRetrieverComponent,
)


class PrefetchGuardRetrieverComponent(_PrefetchGuardRetrieverComponent):
    """Expose the installed component as a class defined in the loader module."""


__all__ = ["PrefetchGuardRetrieverComponent"]
