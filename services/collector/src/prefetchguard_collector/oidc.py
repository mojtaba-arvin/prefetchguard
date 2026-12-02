"""Optional OIDC/JWKS adapter for trusted tenant-scoped collector principals."""

from __future__ import annotations

import asyncio
import hashlib
import inspect
import re
import threading
from collections.abc import Iterable
from dataclasses import dataclass
from typing import Any, Callable

from fastapi import Request

from .auth import KNOWN_PERMISSIONS, Principal

_ROLE_ID = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._:-]{0,127}$")
_ASYMMETRIC_ALGORITHMS = frozenset(
    {"RS256", "RS384", "RS512", "PS256", "PS384", "PS512", "ES256", "ES384", "ES512", "EdDSA"}
)


@dataclass(frozen=True)
class TenantGrant:
    """A server-side grant returned only after identity and revocation checks."""

    tenant_id: str
    roles: frozenset[str]

    def __post_init__(self) -> None:
        if not isinstance(self.tenant_id, str) or not _ROLE_ID.fullmatch(self.tenant_id):
            raise ValueError("invalid tenant_id")
        if not isinstance(self.roles, frozenset) or any(
            not isinstance(role, str) or not _ROLE_ID.fullmatch(role)
            for role in self.roles
        ):
            raise ValueError("roles must be a frozenset of valid role identifiers")


class OidcPrincipalProvider:
    """Verify OIDC JWTs and resolve explicit tenant grants into a Principal.

    The grant resolver is trusted server-side code. It must check principal
    disablement, token/session revocation (using token_id), and current tenant
    grants on every call. This adapter does not cache positive authorization.
    """

    def __init__(
        self,
        *,
        issuer: str,
        audience: str,
        jwks_url: str,
        grant_resolver: Callable[[str, str, str], Any],
        role_permissions: dict[str, Iterable[str]],
        algorithms: tuple[str, ...] = ("RS256",),
        tenant_header: str = "x-prefetchguard-tenant",
        leeway_seconds: int = 0,
        jwks_cache_seconds: int = 300,
        jwks_timeout_seconds: int = 5,
        grant_timeout_seconds: float = 2.0,
        max_concurrent_grant_resolvers: int = 16,
    ) -> None:
        if not issuer.startswith("https://") or not audience:
            raise ValueError("issuer must use HTTPS and audience must be configured")
        if not jwks_url.startswith("https://"):
            raise ValueError("JWKS URL must use HTTPS")
        if not algorithms or any(
            not isinstance(algorithm, str)
            or not algorithm
            or algorithm not in _ASYMMETRIC_ALGORITHMS
            for algorithm in algorithms
        ):
            raise ValueError("an explicit asymmetric signing algorithm allowlist is required")
        if (
            leeway_seconds < 0
            or jwks_cache_seconds < 1
            or jwks_timeout_seconds < 1
            or grant_timeout_seconds <= 0
            or type(max_concurrent_grant_resolvers) is not int
            or not 1 <= max_concurrent_grant_resolvers <= 256
        ):
            raise ValueError(
                "OIDC timing settings and resolver concurrency must be "
                "positive and bounded"
            )
        if not callable(grant_resolver):
            raise ValueError("grant_resolver must be callable")
        if not isinstance(tenant_header, str) or not tenant_header.strip():
            raise ValueError("tenant_header must be non-empty")

        normalized_roles: dict[str, frozenset[str]] = {}
        for role, permissions in role_permissions.items():
            if not isinstance(role, str) or not _ROLE_ID.fullmatch(role):
                raise ValueError("invalid role identifier")
            permission_set = frozenset(permissions)
            if not permission_set.issubset(KNOWN_PERMISSIONS):
                raise ValueError("role mapping contains an unknown collector permission")
            normalized_roles[role] = permission_set

        try:
            import jwt
            from jwt import PyJWKClient
            from jwt.exceptions import (
                InvalidTokenError,
                PyJWKClientConnectionError,
                PyJWKClientError,
            )
        except ImportError as exc:
            raise RuntimeError(
                "Install the collector OIDC extra: pip install 'prefetchguard-collector[oidc]'"
            ) from exc

        self._jwt = jwt
        self._invalid_token_error = InvalidTokenError
        self._jwks_connection_error = PyJWKClientConnectionError
        self._jwks_error = PyJWKClientError
        self._jwks = PyJWKClient(
            jwks_url,
            cache_jwk_set=True,
            lifespan=jwks_cache_seconds,
            timeout=jwks_timeout_seconds,
        )
        self._issuer = issuer
        self._audience = audience
        self._grant_resolver = grant_resolver
        self._role_permissions = normalized_roles
        self._algorithms = algorithms
        self._tenant_header = tenant_header.lower()
        self._leeway_seconds = leeway_seconds
        self._grant_timeout_seconds = grant_timeout_seconds
        self._grant_resolver_slots = threading.BoundedSemaphore(
            max_concurrent_grant_resolvers
        )

    def _verify_token(self, token: str) -> dict[str, Any]:
        signing_key = self._jwks.get_signing_key_from_jwt(token).key
        claims = self._jwt.decode(
            token,
            signing_key,
            algorithms=list(self._algorithms),
            issuer=self._issuer,
            audience=self._audience,
            leeway=self._leeway_seconds,
            options={
                "require": ["iss", "aud", "sub", "exp", "iat", "jti"],
                "verify_signature": True,
                "verify_exp": True,
                "verify_iat": True,
                "verify_nbf": True,
                "verify_iss": True,
                "verify_aud": True,
            },
        )
        if not isinstance(claims, dict):
            raise self._invalid_token_error("token claims must be an object")
        return claims

    async def _resolve_grants(
        self, issuer: str, subject: str, token_id: str
    ) -> list[TenantGrant]:
        if inspect.iscoroutinefunction(self._grant_resolver):
            grants = await self._grant_resolver(issuer, subject, token_id)
        else:
            # Cancelling asyncio.to_thread() does not stop its worker. Acquire
            # a bounded slot before submitting work, and retain that slot until
            # the thread actually exits even when the request times out.
            if not self._grant_resolver_slots.acquire(blocking=False):
                raise RuntimeError("grant resolver capacity exhausted")
            try:
                worker = asyncio.create_task(
                    asyncio.to_thread(
                        self._grant_resolver, issuer, subject, token_id
                    )
                )
            except BaseException:
                self._grant_resolver_slots.release()
                raise
            try:
                grants = await asyncio.shield(worker)
            except asyncio.CancelledError:
                worker.add_done_callback(
                    lambda _task: self._grant_resolver_slots.release()
                )
                raise
            except BaseException:
                self._grant_resolver_slots.release()
                raise
            else:
                self._grant_resolver_slots.release()
                if inspect.isawaitable(grants):
                    grants = await grants
        if grants is None:
            return []
        if isinstance(grants, (str, bytes)) or not isinstance(grants, Iterable):
            raise RuntimeError("grant resolver returned an invalid result")
        grant_list = list(grants)
        if any(not isinstance(grant, TenantGrant) for grant in grant_list):
            raise RuntimeError("grant resolver returned an invalid result")
        tenant_ids = [grant.tenant_id for grant in grant_list]
        if len(tenant_ids) != len(set(tenant_ids)):
            raise RuntimeError("grant resolver returned duplicate tenant grants")
        return grant_list

    async def __call__(self, request: Request) -> Principal | None:
        """Return a trusted principal, None for rejected credentials, or raise on outage."""
        authorization = request.headers.get("authorization", "")
        scheme, separator, token = authorization.partition(" ")
        if not separator or scheme.lower() != "bearer" or not token or " " in token:
            return None

        try:
            claims = await asyncio.to_thread(self._verify_token, token)
        except self._jwks_connection_error as exc:
            raise RuntimeError("identity key service unavailable") from exc
        except (self._jwks_error, self._invalid_token_error):
            return None

        subject = claims.get("sub")
        token_id = claims.get("jti")
        if not isinstance(subject, str) or not subject or not isinstance(token_id, str) or not token_id:
            return None

        # The resolver is the server-side source of active status, revocation,
        # tenant membership, and role grants. No request claim can replace it.
        grants = await asyncio.wait_for(
            self._resolve_grants(self._issuer, subject, token_id),
            timeout=self._grant_timeout_seconds,
        )
        if not grants:
            return None

        selected_tenant = request.headers.get(self._tenant_header)
        if selected_tenant is None:
            if len(grants) != 1:
                return None
            grant = grants[0]
        else:
            matches = [item for item in grants if item.tenant_id == selected_tenant]
            if len(matches) != 1:
                return None
            grant = matches[0]

        permissions: set[str] = set()
        for role in grant.roles:
            mapped = self._role_permissions.get(role)
            if mapped is None:
                return None
            permissions.update(mapped)
        if not permissions:
            return None

        principal_id = "oidc-" + hashlib.sha256(
            f"{self._issuer}\0{subject}".encode("utf-8")
        ).hexdigest()
        return Principal(
            principal_id=principal_id,
            tenant_id=grant.tenant_id,
            permissions=frozenset(permissions),
        )
