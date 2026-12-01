# Pilot collector deployment runbook template

**Status:** Preparation template; no collector is deployed by this document.  
**Work item:** [#134](https://github.com/mojtaba-arvin/prefetchguard/issues/134)  
**Parent:** [#109](https://github.com/mojtaba-arvin/prefetchguard/issues/109)

This runbook applies only after #130 operator authorization, #131 environment approval, and #133 verified adapter design. The current collector is a bounded local-first service, not an HA, multi-tenant, RBAC, archival, or SLA platform.

## Admission checks

- [ ] Operator-approved non-production environment and explicit scope are recorded.
- [ ] Collector deployment owner, service owner, rollback owner, and access reviewers are named.
- [ ] Data-flow and network-boundary review is approved.
- [ ] Telemetry allowlist is reviewed; no prompts, documents, embeddings, tool arguments/results, credentials, headers, or PII.
- [ ] Collector authentication, TLS termination, network policy, storage location, retention, backup, and deletion are approved.
- [ ] Resource limits and outage behavior are agreed.
- [ ] Exact PrefetchGuard release/commit and collector image/package digest are pinned.

## Deployment record

| Field | Operator-approved value |
|---|---|
| Environment / deployment identifier | TBD |
| Collector release and source commit | TBD |
| Image digest / package lock digest | TBD |
| Runtime / OS / architecture | TBD |
| Network ingress / TLS termination | TBD |
| Authentication hook and secret reference (never secret value) | TBD |
| Storage backend and location reference | TBD |
| Storage encryption / access-control reference | TBD |
| Retention and deletion schedule | TBD |
| CPU / memory / disk limits | TBD |
| Health/readiness probe configuration | TBD |
| Operator and rollback owner roles | TBD |

## Supported API and operational boundaries

The current API exposes:
- `GET /healthz` liveness.
- `GET /readyz` readiness.
- `POST /v1/events:batch` authenticated bounded ingestion (up to 100 events and 1 MiB by default).
- `GET /v1/events` bounded query.

The service validates canonical decision records and rejects extra fields. Ingestion is idempotent by opaque event ID; partial batches may return HTTP 207. Storage failures return service-unavailable errors. The caller must retry safely and must not block primary application requests on telemetry availability.

Do not expose the default local development binding publicly. A remote deployment requires a deployment-specific authentication hook, TLS termination, network policy, and access controls. Do not claim high availability, multi-tenancy, RBAC, archival guarantees, or an SLA from the current local-first implementation.

## Verification checklist

- [ ] Authentication rejects missing/invalid credentials.
- [ ] Health and readiness behavior verified.
- [ ] Valid sanitized decision record accepted.
- [ ] Duplicate event ID is idempotent.
- [ ] Oversized request and oversized batch rejected before persistence.
- [ ] Invalid/extra sensitive fields rejected.
- [ ] Storage outage returns bounded failure; SDK/application primary path remains functional.
- [ ] Restart/recovery and retention/deletion tested.
- [ ] Query access is limited to authorized operators.
- [ ] Sanitized logs and persisted records reviewed for sensitive payloads.

## Rollback

1. Stop adapter telemetry export and disable speculative prefetch through the operator-approved kill switch.
2. Confirm primary requests continue without collector availability.
3. Revert the collector deployment to the recorded pre-pilot state.
4. Apply the approved retention/deletion process to pilot records.
5. Record UTC timestamps, operator role, exact commands/configuration references, outcomes, and any deviation.

**No deployment or outage test is authorized by this template.** Complete and approve all TBD values in the operator-controlled environment record before execution.
