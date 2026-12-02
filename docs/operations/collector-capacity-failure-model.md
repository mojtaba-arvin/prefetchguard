# Collector capacity and failure model

**Status:** source-derived operating-boundary inventory; not a load qualification or production deployment claim.

This document records what the current collector implementation actually bounds, what it does not bound, and the measurements required before an operating envelope can be published. It applies to the optional collector only; the embedded SDKs do not depend on it.

## Current topology

The checked-in ASGI entrypoint constructs one `SQLiteEventStore` and passes it to `create_app`. `create_app` also applies a default non-queueing admission cap of 16 active HTTP requests per process; overload receives HTTP 503 with Retry-After: 1 before the request body is consumed, while liveness/readiness probes bypass this cap. The shipped container starts Uvicorn with the default worker configuration and stores the SQLite database under `/data/events.sqlite3`. The database is local to the container/volume. SQLite uses WAL for file-backed databases, a 5-second connection timeout and `PRAGMA busy_timeout = 5000`. A process-local re-entrant lock serializes operations made through one store instance.

This is a **single-process, single-node, durable-local-storage profile**. It is not a horizontally scaled or HA profile. Multiple processes or replicas sharing a SQLite file are not a supported scaling strategy established by the current tests. Loss of the node or its persistent volume remains a storage availability/recovery event; a backup is not a live replica.

## Existing explicit bounds

| Boundary | Current default / behavior | Evidence and limitation |
|---|---|---|
| Ingestion request body | 1,048,576 bytes | `create_app(max_body_bytes=...)` checks declared Content-Length and counts streamed bytes. This is a per-request bound, not a global concurrent-memory bound. |
| Active HTTP requests | 16 per process by default | Non-queueing admission middleware rejects excess active requests with HTTP 503 and Retry-After: 1 before reading the body. /healthz and /readyz bypass admission. This is per process, not a host-wide or multi-worker global cap. |
| Batch size | 1–100 events | `create_app(max_batch_events=...)` rejects empty or oversized batches. |
| Query page | default 100, hard maximum 1,000 | `GET /v1/events` validates page size and offset. |
| SQLite lock wait | 5 seconds | Connection timeout and `busy_timeout`; sustained contention can surface as a storage error/HTTP 503. |
| SQLite write transaction | one event per `put` commit | Batch processing is sequential and each accepted event is committed individually; a later storage error can occur after earlier events were committed. Tenant+event ID idempotency makes retries safe. |
| OIDC network operations | adapter-configured timeouts; README example uses JWKS 5s and grant resolver 2s | These are example settings, not enforced global defaults for every deployment. |
| Collector body processing | full bounded body is accumulated before JSON parsing | Memory per active request includes the body plus parsed Python objects; the 1 MiB body limit does not bound aggregate memory under unbounded concurrency. |
| Health/readiness | `/healthz` is process liveness; `/readyz` calls storage health | Liveness intentionally does not prove storage availability. |

## Failure behavior and known gaps

| Failure | Current behavior established by code | Remaining qualification |
|---|---|---|
| Invalid/oversized request | 400/413/415/422 before ingestion as applicable | Verify behavior under concurrent oversized requests and slow clients. |
| Application overload | Immediate 503 with Retry-After: 1 before reading body when 16 active requests are already admitted | Cap is per process; validate proxy/server backlog and multi-worker aggregate behavior in deployment tests. |
| Storage unavailable or SQLite operation error | API returns 503; earlier per-event commits in the same batch remain committed and are safe to retry | Inject disk-full, read-only volume, corrupted DB, and lock contention; measure time-to-failure and recovery. |
| SQLite writer contention | Per-instance lock serializes local calls; SQLite busy timeout is 5 seconds | Cross-process contention, fairness, tail latency, and multi-worker behavior are not qualified. |
| Identity/JWKS/grant resolver failure | OIDC path is designed to fail closed; adapter calls are bounded by configured timeouts | Measure cancellation, timeout propagation, and request resource occupancy under slow resolver behavior. |
| Process termination/restart | ASGI shutdown handlers close the SQLite store; a fresh app instance reopens the same database and reads the acknowledged event | TestClient lifecycle close/reopen is covered; SIGKILL, kernel crash, power loss, physical-volume failure, and in-flight cancellation window remain unqualified. |
| Disk full / volume loss | Not given a dedicated recovery response beyond storage exceptions | Fault injection and operator recovery procedure are required. |
| Collector unavailable | SDK governance must remain independent; collector is optional | Verify adapters do not block primary application behavior on telemetry failure. |
| Multiple replicas | Not supported by the current local SQLite profile | Require a separately designed shared durable backend, leader/write semantics, migration plan, and failure-domain analysis before claiming HA. |

## Operational rules until qualification

1. Keep the collector optional and do not make a collector outage change the primary application's policy decision.
2. Run one collector process against one durable local SQLite volume for this profile. Do not mount the same SQLite database into multiple active replicas as a substitute for HA.
3. Keep request, batch, and query limits enabled. Do not raise them without measuring aggregate memory, CPU, SQLite contention, and tail latency under the intended concurrency.
4. Treat HTTP 503 as a retryable service/storage failure only with bounded exponential backoff and jitter at the caller; event IDs make already-committed batch items idempotent.
5. Protect the volume and backups as tenant metadata. Use the documented backup/restore primitives and periodically restore to a separate path; a successful integrity check alone is not a disaster-recovery exercise.
6. Do not publish throughput, latency, availability, RPO/RTO, SLA, HA, or production-readiness claims from source inspection or fixture tests.

## Required reproducible qualification

Before publishing an operating envelope, run a pinned synthetic workload against an identified machine/container image and exact commit. Record concurrency, request/batch sizes, duration, warm-up, sample count, CPU/memory, disk type/space, SQLite mode, and all configuration values. Preserve sanitized raw measurements.

At minimum, test:
- steady-state ingestion and mixed read/write load at increasing concurrency;
- bursts and overload, including slow clients and maximum-size batches;
- SQLite lock contention and a slow/unavailable storage path;
- disk-full and read-only filesystem behavior;
- slow/unavailable OIDC grant resolver and JWKS endpoint;
- SIGTERM/SIGINT during active ingestion, followed by database integrity and accepted-event reconciliation;
- process restart and backup/restore recovery;
- collector outage while the primary adapter/application remains available.

Report p50/p95/p99 latency, throughput, errors/rejections, memory high-water mark, CPU, disk growth, committed-event counts, and any in-flight loss. State negative and inconclusive results. Do not convert a single synthetic run into an SLA.

## References

- `services/collector/src/prefetchguard_collector/app.py`: body, batch, query, authentication, and error bounds.
- `services/collector/src/prefetchguard_collector/storage.py`: SQLite timeout, WAL, locking, commit, backup, and restore behavior.
- `services/collector/src/prefetchguard_collector/asgi.py` and `services/collector/Dockerfile`: deployed entrypoint and container topology.
- #189: production collector profile; #207: capacity/backpressure/failure qualification.


## Automated loopback baseline

The repository now includes a synthetic loopback HTTP benchmark at `services/collector/scripts/capacity_benchmark.py` and a pull-request/manual workflow at `.github/workflows/collector-capacity-benchmark.yml`. The workflow runs one Uvicorn process against a temporary local SQLite database, sends 1,000 requests of 10 events each with concurrency 8, verifies the stored count, and uploads a 30-day JSON artifact. The report includes request p50/p95/p99, throughput, environment, runner commit, and child maximum RSS as a platform-dependent raw value.

This is a repeatable CI-runner baseline only. Loopback and hosted-runner measurements are not representative of a production network, hardware, storage device, concurrency envelope, or sustained workload. Compare reports only when the environment and exact workflow inputs match. Do not treat these values as an SLA or capacity guarantee.


## Bounded request admission implementation

`create_app(max_concurrent_requests=16)` admits at most 16 active HTTP requests per process by default. It does not queue excess requests: it rejects them immediately with HTTP 503, detail code `overloaded`, and `Retry-After: 1`, before reading their request body. `/healthz` and `/readyz` bypass the admission counter so an overload does not mask liveness/readiness. The cap is process-local; multiple Uvicorn workers multiply the effective total. It does not bound kernel accept queues, proxy buffers, or upstream client queues. Deployments must align worker count, proxy limits, and this per-process cap. Regression tests hold one async authentication request open, prove the second request is rejected before auth/storage, and prove admission resumes after release.


## Two-scale hosted-runner benchmark protocol

The CI benchmark workflow now runs two sequential synthetic workloads against separate fresh collector processes and SQLite files: (1) 1,000 requests × 10 events at concurrency 8, and (2) 10,000 requests × 10 events at concurrency 8. Each run emits a separate JSON report with its own accepted/stored-event reconciliation, latency distribution, wall time, throughput, environment metadata, and child RSS observation. The second run increases the sample and event count by 10×; it is a longer bounded stress sample, not a sustained soak, representative deployment test, or capacity guarantee. Compare the two reports only as measurements from their recorded ephemeral runner environment and exact commit. The workflow timeout is 30 minutes to bound CI resource consumption.


## Bounded synchronous identity-resolver work

A synchronous OIDC grant resolver runs in a worker thread. Cancelling its await after the configured grant timeout does not stop that thread, so releasing request admission immediately could otherwise allow timed-out resolver work to accumulate in the default executor. The provider now has a bounded synchronous-resolver slot limit (default 16). A slot remains occupied until the underlying thread exits, including after request timeout/cancellation. When all slots are occupied, another synchronous resolver call fails closed with an authentication-unavailable response instead of queuing more worker threads. The bound is configurable for direct provider construction with `max_concurrent_grant_resolvers` (1–256); asynchronous resolvers remain subject to the HTTP request-admission bound.

The regression test uses a deliberately blocked synchronous resolver: the first request times out while its worker remains active, the next request is rejected without starting a second worker, and a later request succeeds after the first worker exits. This is deterministic concurrency/failure-path evidence, not a representative identity-provider outage or deployment load test.



## Multi-worker aggregate-resource diagnostic

The capacity workflow also runs a two-worker Uvicorn sample (1,000 requests × 10 events, client concurrency 8) against one temporary SQLite file. The report records the configured worker count and samples the Uvicorn parent/descendant process tree for peak summed RSS on Linux. It records the PR source head separately from GitHub's workflow/merge SHA so the measurement remains attributable to the exact reviewed source commit. Per-process RSS can count shared pages more than once and is not cgroup/container memory; the measurement is a diagnostic comparison, not a physical-memory guarantee.

The default request-admission and synchronous OIDC resolver limits are process-local. Increasing Uvicorn workers multiplies those limits; this workflow makes that multiplier visible but does not qualify a supported multi-worker production topology. The SQLite database is still a single local file on one host. It does not establish multi-node safety, HA, a global admission limit, or an SLA. Keep the supported deployment profile single-process until a separately reviewed storage/coordination architecture and representative operational evidence justify otherwise.



## ASGI shutdown and restart durability

The collector API tests now ingest one event through the default SQLite ASGI profile, exit the TestClient context (executing the registered ASGI shutdown handlers and closing the store), construct a fresh application against the same database path, and verify that the acknowledged event remains queryable. This validates application-lifecycle close/reopen durability on the test filesystem. It is not an OS-level SIGKILL, kernel crash, power-loss, or physical-volume failure test.

A request that has not received an accepted response when the server shuts down is not an acknowledged write. The caller must retry with the same tenant/event ID; idempotency prevents duplicate logical events if the original transaction committed before the response was lost. This test does not measure an in-flight cancellation window, RPO/RTO, or an SLA.
