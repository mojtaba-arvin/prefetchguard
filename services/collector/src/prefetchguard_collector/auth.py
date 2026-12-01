"""Authenticated collector principal and operation permissions."""

from __future__ import annotations

from dataclasses import dataclass
import re

_IDENTIFIER = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._:-]{0,127}$")
KNOWN_PERMISSIONS = frozenset(
    {"events:ingest", "events:read", "events:export", "events:import", "identity:admin"}
)


@dataclass(frozen=True)
class Principal:
    """Trusted identity context returned by the configured authentication provider.

    tenant_id must be resolved from verified identity and server-side grants.
    It must never be copied directly from an untrusted request field.
    """

    principal_id: str
    tenant_id: str
    permissions: frozenset[str]

    def __post_init__(self) -> None:
        if not isinstance(self.principal_id, str) or not _IDENTIFIER.fullmatch(self.principal_id):
            raise ValueError("invalid principal_id")
        if not isinstance(self.tenant_id, str) or not _IDENTIFIER.fullmatch(self.tenant_id):
            raise ValueError("invalid tenant_id")
        if not isinstance(self.permissions, frozenset):
            raise ValueError("permissions must be a frozenset")
        if not self.permissions.issubset(KNOWN_PERMISSIONS):
            raise ValueError("unknown collector permission")

    def allows(self, permission: str) -> bool:
        return permission in self.permissions
