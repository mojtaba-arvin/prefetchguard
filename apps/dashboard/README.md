# PrefetchGuard Read-only Dashboard

A dependency-free, responsive browser dashboard for the collector API. It displays decision metadata only; it does not change policy, replay requests or trigger adapters.

## Offline local startup

Terminal 1 — start the collector with a local bearer token:

```sh
python -m pip install -e "services/collector[test]"
export PREFETCHGUARD_API_TOKEN="replace-with-a-local-secret"
export PREFETCHGUARD_DB="./prefetchguard-events.sqlite3"
uvicorn prefetchguard_collector.asgi:app --host 127.0.0.1 --port 8000
```

Terminal 2 — serve the dashboard and same-origin proxy:

```sh
python apps/dashboard/dev_server.py
```

Open `http://127.0.0.1:8080`, enter the same bearer token and connect. The development server binds to loopback and proxies only `GET /v1/events` to the collector. It is not a production reverse proxy.

## Features

- Decision timeline with result, timestamp, reason and outcome filters.
- Detail view for decision/policy IDs, version/hash, matched rule IDs, redacted candidate metadata, adapter action, outcome, trace and parent IDs, and estimated costs.
- Summary metrics with explicit denominators and missing-data behavior.
- Bounded loading: up to 1,000 records, paginated in 100-record pages. When more records exist, the UI labels all metrics as a loaded-sample summary.
- Loading, error and empty states; responsive layout; keyboard-operable controls and semantic table headings.

## Metric limitations

Hit rate is hits / (hits + misses). Unused-prefetch rate is unused / (hits + misses + unused). Denial rate is denied / all loaded decisions. Latency p95 uses only outcomes with a measured latency.

The current collector API does not expose ground-truth labels or measured-cost sidecars, so precision/recall and actual-cost comparison are shown as unavailable rather than fabricated. The UI shows estimated costs from the decision record. Every metric states its denominator or sample count and is limited to the loaded records.

## Tests

```sh
cd apps/dashboard
npm test
```

Tests use Node's built-in runner and mocked API responses. No third-party frontend package or hosted service is required.
