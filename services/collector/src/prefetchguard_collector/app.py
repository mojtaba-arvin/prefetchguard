"""Optional FastAPI collector with bounded ingestion and privacy-filtered queries."""
from __future__ import annotations

import asyncio

import anyio
import base64
import hashlib
import hmac
import inspect
import json
import logging
import os
import re
from collections.abc import Callable
from typing import Any

from fastapi import FastAPI, HTTPException, Query, Request
from fastapi.responses import JSONResponse

from .auth import Principal
from .schemas import DECISION_RECORD_VALIDATOR
from .storage import (
    EventStore,
    LocalOnlyEventStoreAdapter,
    SQLiteEventStore,
    TenantEventStore,
)

_EVENT_ID = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._:-]{0,127}$")
_ALLOWED_RESULTS = {"allow", "deny", "defer"}
_INGEST_PERMISSION = "events:ingest"
_READ_PERMISSION = "events:read"
_LOGGER = logging.getLogger(__name__)



class _RequestAdmissionMiddleware:
    """Pure ASGI admission middleware that retains slots through cancellation."""

    def __init__(self, app, *, max_concurrent_requests: int) -> None:
        self.app = app
        self.max_concurrent_requests = max_concurrent_requests
        self.active_requests = 0
        self.lock = asyncio.Lock()

    async def __call__(self, scope, receive, send) -> None:
        if scope["type"] != "http" or scope.get("path") in {"/healthz", "/readyz"}:
            await self.app(scope, receive, send)
            return

        async with self.lock:
            overloaded = self.active_requests >= self.max_concurrent_requests
            if not overloaded:
                self.active_requests += 1
        if overloaded:
            response = JSONResponse(
                status_code=503,
                content={"detail": {"code": "overloaded"}},
                headers={"Retry-After": "1"},
            )
            await response(scope, receive, send)
            return

        try:
            await self.app(scope, receive, send)
        finally:
            async with self.lock:
                self.active_requests -= 1


async def _run_blocking(operation, *args, **kwargs):
    """Keep admission occupied until a cancelled request's worker actually exits.

    Cancelling an await of asyncio.to_thread does not stop its worker thread.
    Waiting for that task before propagating cancellation prevents repeated
    client disconnects from releasing admission slots while I/O keeps running.
    """
    worker = asyncio.create_task(asyncio.to_thread(operation, *args, **kwargs))
    try:
        return await asyncio.shield(worker)
    except asyncio.CancelledError:
        # Starlette may cancel the request inside an AnyIO cancel scope. Shield
        # the wait itself so the worker finishes before admission is released.
        with anyio.CancelScope(shield=True):
            try:
                await asyncio.shield(worker)
            except Exception:
                # Preserve request cancellation while ensuring worker completion.
                pass
        raise


def _environment_auth(request: Request) -> Principal | None:
    """Local single-tenant bearer auth; production deployments inject a verifier."""
    configured = os.environ.get("PREFETCHGUARD_API_TOKEN")
    supplied = request.headers.get("authorization", "")
    if not configured or not hmac.compare_digest(supplied, f"Bearer {configured}"):
        return None
    return Principal(
        principal_id="local-token",
        tenant_id="local",
        permissions=frozenset({_INGEST_PERMISSION, _READ_PERMISSION}),
    )


def create_app(
    storage: EventStore | TenantEventStore | None = None,
    *,
    auth_hook: Callable[[Request], Any] | None = None,
    max_body_bytes: int = 1_048_576,
    max_batch_events: int = 100,
    max_query_limit: int = 1000,
    max_concurrent_requests: int = 16,
    grant_registry: Any | None = None,
    admin_enabled: bool = False,
) -> FastAPI:
    """Create an isolated app with bounded per-process request admission.

    auth_hook returns a trusted Principal.

    Legacy boolean auth hooks and EventStore backends remain local-tenant only.
    Multi-tenant deployments must return Principal and use TenantEventStore.
    """
    if (
        max_body_bytes < 1
        or max_batch_events < 1
        or max_query_limit < 1
        or max_concurrent_requests < 1
        or not isinstance(admin_enabled, bool)
    ):
        raise ValueError("collector limits must be positive")
    configured_store = (
        storage
        if storage is not None
        else SQLiteEventStore(os.environ.get("PREFETCHGUARD_DB", "prefetchguard-events.sqlite3"))
    )
    if getattr(configured_store, "tenant_scoped", False):
        store: TenantEventStore = configured_store
    else:
        store = LocalOnlyEventStoreAdapter(configured_store)
    app = FastAPI(
        title="PrefetchGuard Collector API",
        version="1.0.0",
        description="Optional ingestion and query service for privacy-filtered decision metadata.",
    )
    app.state.storage = store
    app.state.grant_registry = grant_registry
    app.state.admin_enabled = admin_enabled

    # Pure ASGI middleware keeps the slot until the inner operation finishes,
    # including when cancellation must wait for an offloaded worker thread.
    app.add_middleware(
        _RequestAdmissionMiddleware,
        max_concurrent_requests=max_concurrent_requests,
    )

    async def authorize(request: Request, permission: str) -> Principal:
        if auth_hook is None:
            raise _api_error(503, "auth_not_configured")
        try:
            principal = auth_hook(request)
            if inspect.isawaitable(principal):
                principal = await principal
        except Exception as exc:
            raise _api_error(503, "auth_unavailable") from exc
        # 1.x boolean hooks remain safe for the fixed local tenant only.
        if isinstance(principal, bool):
            if not principal:
                raise _api_error(401, "unauthorized")
            principal = Principal(
                principal_id="legacy-auth-hook",
                tenant_id="local",
                permissions=frozenset({_INGEST_PERMISSION, _READ_PERMISSION}),
            )
        if principal is None:
            raise _api_error(401, "unauthorized")
        if not isinstance(principal, Principal):
            raise _api_error(503, "auth_invalid_result")
        if not principal.allows(permission):
            raise _api_error(403, "forbidden")
        return principal

    async def bounded_body(request: Request) -> bytes:
        content_length = request.headers.get("content-length")
        if content_length:
            try:
                if int(content_length) > max_body_bytes:
                    raise _api_error(413, "body_too_large")
            except ValueError as exc:
                raise _api_error(400, "invalid_content_length") from exc
        chunks = []
        size = 0
        async for chunk in request.stream():
            size += len(chunk)
            if size > max_body_bytes:
                raise _api_error(413, "body_too_large")
            chunks.append(chunk)
        return b"".join(chunks)


    async def admin_payload(request: Request, fields: set[str]) -> dict[str, str]:
        content_type = (
            request.headers.get("content-type", "")
            .split(";", 1)[0]
            .strip()
            .lower()
        )
        if content_type != "application/json":
            raise _api_error(415, "unsupported_media_type")
        body = await bounded_body(request)
        try:
            payload = json.loads(body)
        except (json.JSONDecodeError, UnicodeDecodeError) as exc:
            raise _api_error(400, "invalid_json") from exc
        if (
            not isinstance(payload, dict)
            or set(payload) != fields
            or any(
                not isinstance(value, str) or not value
                for value in payload.values()
            )
        ):
            raise _api_error(422, "invalid_admin_request")
        return payload

    def admin_service():
        if not admin_enabled:
            raise _api_error(404, "admin_not_enabled")
        registry = app.state.grant_registry
        if registry is None:
            raise _api_error(503, "admin_registry_not_configured")
        return registry

    def admin_mutation(operation):
        try:
            return operation()
        except PermissionError as exc:
            if "self-grant" in str(exc):
                raise _api_error(403, "self_grant_prohibited") from exc
            raise _api_error(403, "forbidden") from exc
        except ValueError as exc:
            raise _api_error(422, "invalid_admin_request") from exc
        except Exception as exc:
            raise _api_error(503, "admin_registry_unavailable") from exc

    @app.get("/healthz")
    async def healthz():
        return {"status": "ok"}

    @app.get("/readyz")
    async def readyz():
        try:
            ready = await _run_blocking(store.health)
        except Exception:
            ready = False
        if not ready:
            raise _api_error(503, "storage_unavailable")
        return {"status": "ready"}

    @app.post("/v1/events:batch")
    async def ingest_batch(request: Request):
        principal = await authorize(request, _INGEST_PERMISSION)
        content_type = (
            request.headers.get("content-type", "")
            .split(";", 1)[0]
            .strip()
            .lower()
        )
        if content_type != "application/json":
            raise _api_error(415, "unsupported_media_type")
        body = await bounded_body(request)
        try:
            envelope = json.loads(body)
        except (json.JSONDecodeError, UnicodeDecodeError) as exc:
            raise _api_error(400, "invalid_json") from exc
        if (
            not isinstance(envelope, dict)
            or set(envelope) != {"schemaVersion", "events"}
            or envelope.get("schemaVersion") != "1.0.0"
            or not isinstance(envelope.get("events"), list)
            or not 1 <= len(envelope["events"]) <= max_batch_events
        ):
            raise _api_error(422, "invalid_batch_envelope")

        accepted = []
        duplicates = []
        rejected = []
        for index, event in enumerate(envelope["events"]):
            if (
                not isinstance(event, dict)
                or set(event) != {"eventId", "decisionRecord"}
                or not isinstance(event.get("eventId"), str)
                or not _EVENT_ID.fullmatch(event["eventId"])
                or not isinstance(event.get("decisionRecord"), dict)
            ):
                rejected.append({"index": index, "code": "invalid_event"})
                continue
            errors = list(DECISION_RECORD_VALIDATOR.iter_errors(event["decisionRecord"]))
            if errors:
                rejected.append(
                    {"index": index, "eventId": event["eventId"], "code": "invalid_decision_record"}
                )
                continue
            try:
                inserted = await _run_blocking(
                    store.put,
                    principal.tenant_id,
                    event["eventId"],
                    event["decisionRecord"],
                )
            except PermissionError as exc:
                raise _api_error(403, "tenant_scope_unavailable") from exc
            except Exception as exc:
                # Earlier inserts are committed and safe to retry by tenant + eventId.
                raise _api_error(503, "storage_unavailable") from exc
            (accepted if inserted else duplicates).append(event["eventId"])

        result = {
            "accepted": accepted,
            "duplicates": duplicates,
            "rejected": rejected,
            "partial": bool(rejected),
        }
        return JSONResponse(status_code=207 if rejected else 200, content=result)

    @app.get("/v1/events")
    async def query_events(
        request: Request,
        limit: int = Query(default=100, ge=1, le=1000),
        offset: int = Query(default=0, ge=0),
        policy_id: str | None = None,
        decision_result: str | None = None,
    ):
        principal = await authorize(request, _READ_PERMISSION)
        if limit > max_query_limit:
            raise _api_error(422, "query_limit_exceeded")
        if decision_result is not None and decision_result not in _ALLOWED_RESULTS:
            raise _api_error(422, "invalid_decision_result")
        if policy_id is not None and not _EVENT_ID.fullmatch(policy_id):
            raise _api_error(422, "invalid_policy_id")
        try:
            items, total = await _run_blocking(
                store.query,
                principal.tenant_id,
                limit=limit,
                offset=offset,
                policy_id=policy_id,
                decision_result=decision_result,
            )
        except PermissionError as exc:
            raise _api_error(403, "tenant_scope_unavailable") from exc
        except Exception as exc:
            raise _api_error(503, "storage_unavailable") from exc
        return {
            "items": items,
            "total": total,
            "limit": limit,
            "offset": offset,
        }



    @app.post("/v1/admin/grants")
    async def admin_grant_role(request: Request):
        if not admin_enabled:
            raise _api_error(404, "admin_not_enabled")
        actor = await authorize(request, "identity:admin")
        registry = admin_service()
        payload = await admin_payload(
            request, {"issuer", "subject", "tenantId", "role"}
        )
        changed = await _run_blocking(
            admin_mutation,
            lambda: registry.grant_role(
                actor,
                payload["issuer"],
                payload["subject"],
                payload["tenantId"],
                payload["role"],
            )
        )
        return {"changed": changed}

    @app.delete("/v1/admin/grants")
    async def admin_revoke_role(request: Request):
        if not admin_enabled:
            raise _api_error(404, "admin_not_enabled")
        actor = await authorize(request, "identity:admin")
        registry = admin_service()
        payload = await admin_payload(
            request, {"issuer", "subject", "tenantId", "role"}
        )
        changed = await _run_blocking(
            admin_mutation,
            lambda: registry.revoke_role(
                actor,
                payload["issuer"],
                payload["subject"],
                payload["tenantId"],
                payload["role"],
            )
        )
        return {"changed": changed}

    @app.post("/v1/admin/principals:disable")
    async def admin_disable_principal(request: Request):
        if not admin_enabled:
            raise _api_error(404, "admin_not_enabled")
        actor = await authorize(request, "identity:admin")
        registry = admin_service()
        payload = await admin_payload(request, {"issuer", "subject"})
        changed = await _run_blocking(
            admin_mutation,
            lambda: registry.disable_principal(
                actor, payload["issuer"], payload["subject"]
            )
        )
        return {"changed": changed}

    @app.post("/v1/admin/principals:enable")
    async def admin_enable_principal(request: Request):
        if not admin_enabled:
            raise _api_error(404, "admin_not_enabled")
        actor = await authorize(request, "identity:admin")
        registry = admin_service()
        payload = await admin_payload(request, {"issuer", "subject"})
        changed = await _run_blocking(
            admin_mutation,
            lambda: registry.enable_principal(
                actor, payload["issuer"], payload["subject"]
            )
        )
        return {"changed": changed}

    @app.post("/v1/admin/tokens:revoke")
    async def admin_revoke_token(request: Request):
        if not admin_enabled:
            raise _api_error(404, "admin_not_enabled")
        actor = await authorize(request, "identity:admin")
        registry = admin_service()
        payload = await admin_payload(request, {"issuer", "tokenId"})
        changed = await _run_blocking(
            admin_mutation,
            lambda: registry.revoke_token(
                actor, payload["issuer"], payload["tokenId"]
            )
        )
        return {"changed": changed}

    @app.get("/v1/admin/audit")
    async def admin_audit(
        request: Request,
        limit: int = Query(default=100, ge=1, le=1000),
        cursor: str | None = None,
    ):
        if not admin_enabled:
            raise _api_error(404, "admin_not_enabled")
        actor = await authorize(request, "identity:admin")
        registry = admin_service()
        after_id = 0
        if cursor is not None:
            try:
                padded = cursor + "=" * ((4 - len(cursor) % 4) % 4)
                decoded = base64.b64decode(
                    padded, altchars=b"-_", validate=True
                ).decode("ascii")
                after_id = int(decoded)
                if after_id < 0:
                    raise ValueError("negative cursor")
            except (ValueError, UnicodeDecodeError) as exc:
                raise _api_error(422, "invalid_audit_cursor") from exc
        try:
            entries = await _run_blocking(
                registry.audit_entries, limit=limit + 1, after_id=after_id
            )
        except Exception as exc:
            raise _api_error(503, "admin_registry_unavailable") from exc
        has_more = len(entries) > limit
        items = entries[:limit]
        _LOGGER.info(
            "collector_admin_audit_read actor_key=%s returned_count=%d after_id=%d",
            hashlib.sha256(actor.principal_id.encode("utf-8")).hexdigest()[:16],
            len(items),
            after_id,
        )
        next_cursor = None
        if has_more and items:
            raw_cursor = str(items[-1]["audit_id"]).encode("ascii")
            next_cursor = (
                base64.urlsafe_b64encode(raw_cursor)
                .decode("ascii")
                .rstrip("=")
            )
        return {"items": items, "nextCursor": next_cursor}

    return app


def _api_error(status_code: int, code: str) -> HTTPException:
    return HTTPException(status_code=status_code, detail={"code": code})
