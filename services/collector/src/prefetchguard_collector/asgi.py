"""Environment-configured ASGI entrypoint for local and opt-in OIDC deployments."""

from __future__ import annotations

import json
import os
from collections.abc import Mapping
from typing import Any

from fastapi import FastAPI

from .app import _environment_auth, create_app
from .grant_registry import SQLiteGrantRegistry
from .postgres_grant_registry import PostgresGrantRegistry
from .oidc import OidcPrincipalProvider
from .storage import SQLiteEventStore
from .postgres_storage import PostgresEventStore

_OIDC_KEYS = (
    "PREFETCHGUARD_OIDC_ISSUER",
    "PREFETCHGUARD_OIDC_AUDIENCE",
    "PREFETCHGUARD_OIDC_JWKS_URL",
    "PREFETCHGUARD_OIDC_ROLE_PERMISSIONS",
)


def _enabled(value: str | None) -> bool:
    """Parse an explicit boolean instead of treating arbitrary strings as true."""
    normalized = (value or "false").strip().lower()
    if normalized not in {"true", "false"}:
        raise RuntimeError("PREFETCHGUARD_ADMIN_ENABLED must be true or false")
    return normalized == "true"


def _positive_limit(
    settings: Mapping[str, str],
    name: str,
    *,
    default: int,
    maximum: int,
) -> int:
    raw = settings.get(name)
    if raw is None:
        return default
    try:
        value = int(raw)
    except ValueError as exc:
        raise RuntimeError(
            f"{name} must be an integer between 1 and {maximum}"
        ) from exc
    if not 1 <= value <= maximum:
        raise RuntimeError(f"{name} must be an integer between 1 and {maximum}")
    return value


def _role_permissions(raw: str) -> dict[str, set[str]]:
    try:
        value: Any = json.loads(raw)
    except json.JSONDecodeError as exc:
        raise RuntimeError(
            "PREFETCHGUARD_OIDC_ROLE_PERMISSIONS must be valid JSON"
        ) from exc
    if not isinstance(value, dict) or not value:
        raise RuntimeError("OIDC role permissions must be a non-empty JSON object")
    result: dict[str, set[str]] = {}
    for role, permissions in value.items():
        if (
            not isinstance(role, str)
            or not role
            or not isinstance(permissions, list)
            or any(
                not isinstance(permission, str) or not permission
                for permission in permissions
            )
        ):
            raise RuntimeError(
                "each OIDC role must map to a JSON array of permission strings"
            )
        result[role] = set(permissions)
    return result


def build_app(environ: Mapping[str, str] | None = None) -> FastAPI:
    """Build the collector from explicit deployment settings.

    OIDC and the administrative control plane are opt-in. The default remains
    the fixed-local-tenant bearer-token deployment.
    """
    settings = os.environ if environ is None else environ
    max_concurrent_requests = _positive_limit(
        settings,
        "PREFETCHGUARD_MAX_CONCURRENT_REQUESTS",
        default=16,
        maximum=256,
    )
    admin_enabled = _enabled(settings.get("PREFETCHGUARD_ADMIN_ENABLED"))
    configured_oidc = [key for key in _OIDC_KEYS if settings.get(key)]
    if configured_oidc and len(configured_oidc) != len(_OIDC_KEYS):
        missing = sorted(set(_OIDC_KEYS) - set(configured_oidc))
        raise RuntimeError("incomplete OIDC configuration; missing: " + ", ".join(missing))
    if admin_enabled and len(configured_oidc) != len(_OIDC_KEYS):
        raise RuntimeError("admin API requires a complete OIDC configuration")

    storage_backend = (
        settings.get("PREFETCHGUARD_STORAGE_BACKEND", "sqlite").strip().lower()
    )
    if storage_backend == "sqlite":
        if settings.get("PREFETCHGUARD_POSTGRES_DSN"):
            raise RuntimeError(
                "PREFETCHGUARD_POSTGRES_DSN requires "
                "PREFETCHGUARD_STORAGE_BACKEND=postgres"
            )
        storage = SQLiteEventStore(
            settings.get("PREFETCHGUARD_DB", "prefetchguard-events.sqlite3")
        )
    elif storage_backend == "postgres":
        postgres_dsn = settings.get("PREFETCHGUARD_POSTGRES_DSN", "").strip()
        if not postgres_dsn:
            raise RuntimeError(
                "PostgreSQL storage backend requires PREFETCHGUARD_POSTGRES_DSN"
            )
        try:
            pool_size = int(settings.get("PREFETCHGUARD_POSTGRES_POOL_SIZE", "4"))
            pool_timeout = float(
                settings.get("PREFETCHGUARD_POSTGRES_POOL_TIMEOUT_SECONDS", "1")
            )
            statement_timeout_ms = int(
                settings.get("PREFETCHGUARD_POSTGRES_STATEMENT_TIMEOUT_MS", "5000")
            )
        except ValueError as exc:
            raise RuntimeError("invalid PostgreSQL storage pool settings") from exc
        storage = PostgresEventStore(
            postgres_dsn,
            pool_size=pool_size,
            pool_timeout=pool_timeout,
            statement_timeout_ms=statement_timeout_ms,
            initialize_schema=False,
        )
    else:
        raise RuntimeError(
            "PREFETCHGUARD_STORAGE_BACKEND must be sqlite or postgres"
        )
    if not configured_oidc:
        if admin_enabled:
            storage.close()
            raise RuntimeError("admin API cannot use local bearer-token authentication")
        application = create_app(
            storage,
            auth_hook=_environment_auth,
            max_concurrent_requests=max_concurrent_requests,
        )
        application.router.on_shutdown.append(storage.close)
        return application

    registry: SQLiteGrantRegistry | PostgresGrantRegistry | None = None
    try:
        role_permissions = _role_permissions(
            settings["PREFETCHGUARD_OIDC_ROLE_PERMISSIONS"]
        )
        if admin_enabled and not any(
            "identity:admin" in permissions
            for permissions in role_permissions.values()
        ):
            raise RuntimeError(
                "admin API requires an explicit OIDC role mapping to identity:admin"
            )
        algorithms = tuple(
            item.strip()
            for item in settings.get("PREFETCHGUARD_OIDC_ALGORITHMS", "RS256").split(",")
            if item.strip()
        )
        grants_backend = (
            settings.get("PREFETCHGUARD_GRANTS_BACKEND", "sqlite").strip().lower()
        )
        if grants_backend == "sqlite":
            if settings.get("PREFETCHGUARD_GRANTS_POSTGRES_DSN"):
                raise RuntimeError(
                    "PREFETCHGUARD_GRANTS_POSTGRES_DSN requires "
                    "PREFETCHGUARD_GRANTS_BACKEND=postgres"
                )
            registry = SQLiteGrantRegistry(
                settings.get(
                    "PREFETCHGUARD_GRANTS_DB", "prefetchguard-grants.sqlite3"
                )
            )
        elif grants_backend == "postgres":
            postgres_dsn = settings.get("PREFETCHGUARD_GRANTS_POSTGRES_DSN", "").strip()
            if not postgres_dsn:
                raise RuntimeError(
                    "PostgreSQL grants backend requires "
                    "PREFETCHGUARD_GRANTS_POSTGRES_DSN"
                )
            try:
                pool_size = int(
                    settings.get("PREFETCHGUARD_GRANTS_POSTGRES_POOL_SIZE", "4")
                )
                pool_timeout = float(
                    settings.get(
                        "PREFETCHGUARD_GRANTS_POSTGRES_POOL_TIMEOUT_SECONDS", "1"
                    )
                )
                statement_timeout_ms = int(
                    settings.get(
                        "PREFETCHGUARD_GRANTS_POSTGRES_STATEMENT_TIMEOUT_MS", "3000"
                    )
                )
            except ValueError as exc:
                raise RuntimeError(
                    "invalid PostgreSQL grant-registry pool settings"
                ) from exc
            registry = PostgresGrantRegistry(
                postgres_dsn,
                pool_size=pool_size,
                pool_timeout=pool_timeout,
                statement_timeout_ms=statement_timeout_ms,
                initialize_schema=False,
            )
        else:
            raise RuntimeError(
                "PREFETCHGUARD_GRANTS_BACKEND must be sqlite or postgres"
            )
        provider = OidcPrincipalProvider(
            issuer=settings["PREFETCHGUARD_OIDC_ISSUER"],
            audience=settings["PREFETCHGUARD_OIDC_AUDIENCE"],
            jwks_url=settings["PREFETCHGUARD_OIDC_JWKS_URL"],
            grant_resolver=registry.resolve_grants,
            role_permissions=role_permissions,
            algorithms=algorithms,
            jwks_timeout_seconds=int(
                settings.get("PREFETCHGUARD_OIDC_JWKS_TIMEOUT_SECONDS", "5")
            ),
            jwks_cache_seconds=int(
                settings.get("PREFETCHGUARD_OIDC_JWKS_CACHE_SECONDS", "300")
            ),
            grant_timeout_seconds=float(
                settings.get("PREFETCHGUARD_OIDC_GRANT_TIMEOUT_SECONDS", "2")
            ),
        )
        application = create_app(
            storage,
            auth_hook=provider,
            grant_registry=registry,
            admin_enabled=admin_enabled,
            max_concurrent_requests=max_concurrent_requests,
        )
        application.router.on_shutdown.append(registry.close)
        application.router.on_shutdown.append(storage.close)
        return application
    except Exception:
        storage.close()
        if registry is not None:
            registry.close()
        raise


app = build_app()
