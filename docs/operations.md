# Operations and deployment guide

PrefetchGuard's SDKs are embedded libraries. The collector, dashboard, audit export, alert sinks and offline bundle are optional operator-controlled components.

## Collector

The optional collector stores validated decision metadata in local SQLite. See [Collector API](../services/collector/README.md) for installation, authentication, limits, readiness/liveness, query pagination and database behavior.

For local development, bind to loopback. Do not expose the development server publicly. A production deployment needs TLS termination, a strong bearer token or an injected authentication hook, bounded ingress, access controls, encrypted storage, backups and a documented retention policy.

## Dashboard

The dashboard is read-only and dependency-free. It displays metadata from the collector API and does not change policy or trigger retrieval. See [Dashboard README](../apps/dashboard/README.md) for startup and tests.

Metrics must retain their denominator and loaded-sample boundary. Precision/recall and actual-cost comparison remain unavailable unless the necessary ground truth and measured-cost sidecars are present.

## Audit and retention

The OSS audit package is under development in [PR #87](https://github.com/mojtaba-arvin/prefetchguard/pull/87). Until merged and released, treat its branch as preview code. The intended boundary is schema-validated JSONL export, hash-chain integrity, optional caller-managed signatures and export-before-delete for the local collector store. It is not WORM storage, secure erasure, legal hold or an Enterprise archive.

## Alerts

Operational alerts are under development in [PR #88](https://github.com/mojtaba-arvin/prefetchguard/pull/88). Until merged and released, treat the branch as preview code. The intended implementation is bounded in-memory asynchronous delivery, metadata-only payloads and measurable sink failures. It is not a durable broker or guaranteed delivery system.

## Offline installation

The staged offline bundle is under development in [PR #93](https://github.com/mojtaba-arvin/prefetchguard/pull/93). Do not rely on it as a released artifact until the network-isolated install/test workflow passes and the PR is merged. The intended transfer package includes wheel/npm artifacts, versions, license metadata, SHA-256 checksums and a manifest.

## Security and privacy

Read the [threat model](security/threat-model.md), [security checklist](security/security-checklist.md) and [data classification guide](privacy/data-classification.md). A green CI scan is not a penetration test or certification. Deployment owners remain responsible for secrets, TLS, backup, host/network controls and vulnerability response.
