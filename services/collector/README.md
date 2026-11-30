# PrefetchGuard Collector API

Optional HTTP ingestion/query service. The embedded Python/TypeScript SDKs do not depend on this service.

## Local offline deployment

```sh
python -m pip install -e "services/collector[test]"
export PREFETCHGUARD_API_TOKEN="replace-with-a-local-secret"
export PREFETCHGUARD_DB="./prefetchguard-events.sqlite3"
uvicorn prefetchguard_collector.asgi:app --host 127.0.0.1 --port 8000
```

The service binds to localhost in this example. The ASGI entrypoint fails closed when the bearer token is unset or invalid. Do not expose it publicly without a deployment-specific authentication hook, TLS termination and network policy.

## API

The versioned contract is `openapi.yaml`.

- `GET /healthz`: liveness probe; no secrets or storage details.
- `GET /readyz`: readiness probe.
- `POST /v1/events:batch`: authenticated batch ingestion, up to 100 events and 1 MiB by default.
- `GET /v1/events`: authenticated, paginated query by policy ID and decision result.

Each event has a caller-supplied opaque `eventId` and a decision record validated against the embedded canonical 1.0.0 schema. Extra fields are rejected, so raw prompts, documents, embeddings, tool arguments, headers and customer payloads cannot enter through this API. Only validated decision metadata is persisted.

Writes are idempotent by eventId. Invalid records are reported individually with HTTP 207; accepted records remain committed and can safely be retried. Duplicate IDs are reported separately and are not inserted again. Requests exceeding the body or batch limits are rejected before ingestion. Query limits are bounded.

SQLite is the lightweight local backend, with WAL mode, a busy timeout, unique event IDs and indexed policy/result filters. `EventStore` is the storage interface for future backends. Authentication is injected through a hook; the default ASGI app uses a constant-time bearer-token comparison against `PREFETCHGUARD_API_TOKEN`.

## Load synthetic demo events

The repository includes schema-valid decision fixtures under `schemas/decision/fixtures/valid/`. To ingest one, send a JSON envelope:

```sh
FIXTURE=$(cat ../../schemas/decision/fixtures/valid/allow.json)
curl --fail-with-body \
  -H "Authorization: Bearer $PREFETCHGUARD_API_TOKEN" \
  -H "Content-Type: application/json" \
  -d "{\"schemaVersion\":\"1.0.0\",\"events\":[{\"eventId\":\"demo-allow-001\",\"decisionRecord\":$FIXTURE}]}" \
  http://127.0.0.1:8000/v1/events:batch
```

Query the local store:

```sh
curl -H "Authorization: Bearer $PREFETCHGUARD_API_TOKEN" \
  "http://127.0.0.1:8000/v1/events?decision_result=allow&limit=50"
```

## Boundaries

This is a local-first single-process collector, not an enterprise multi-tenant, HA, RBAC, archival or SLA service. It has no vendor-specific telemetry dependency. Storage failures are returned as service-unavailable errors; callers can retry idempotently.
