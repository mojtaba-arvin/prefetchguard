"""Optional PrefetchGuard collector service."""

from .app import create_app
from .auth import Principal
from .storage import EventStore, SQLiteEventStore, TenantEventStore, TenantRetentionPolicy
from .oidc import OidcPrincipalProvider, TenantGrant
from .grant_registry import SQLiteGrantRegistry
from .postgres_storage import PostgresEventStore
from .postgres_grant_registry import PostgresGrantRegistry

__all__ = [
    "create_app",
    "Principal",
    "EventStore",
    "TenantEventStore",
    "TenantRetentionPolicy",
    "SQLiteEventStore",
    "OidcPrincipalProvider",
    "TenantGrant",
    "SQLiteGrantRegistry",
    "PostgresEventStore",
    "PostgresGrantRegistry",
]
