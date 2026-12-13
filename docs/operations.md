# Operations and deployment guide

PrefetchGuard's SDKs are embedded libraries. The collector, dashboard, audit export, alert sinks and offline bundle are optional operator-controlled components.

## Collector

The optional collector stores validated decision metadata in local SQLite. See [Collector API](../services/collector/README.md) for installation, authentication, limits, readiness/liveness, query pagination and database behavior. For an operator-approved isolated target run, use the [Collector target qualification workflow](operations/collector-target-qualification.md).

For local development, bind to loopback. Do not expose the development server publicly. A production deployment needs TLS termination, a strong bearer token or an injected authentication hook, bounded ingress, access controls, encrypted storage, backups and a documented retention policy.

## Dashboard

The dashboard is read-only and dependency-free. It displays metadata from the collector API and does not change policy or trigger retrieval. See [Dashboard README](../apps/dashboard/README.md) for startup and tests.

Metrics must retain their denominator and loaded-sample boundary. Precision/recall and actual-cost comparison remain unavailable unless the necessary ground truth and measured-cost sidecars are present.

## Audit and retention

The OSS audit package is available under [packages/python/prefetchguard_audit](../packages/python/prefetchguard_audit/README.md). It provides schema-validated JSONL export, hash-chain integrity, optional caller-managed signatures and export-before-delete for the local collector store. It is not WORM storage, secure erasure, legal hold or an Enterprise archive.

## Alerts

The [Python alerts package](../packages/python/prefetchguard_alerts/README.md) provides bounded in-memory asynchronous delivery, metadata-only payloads and measurable sink failures. It is not a durable broker or guaranteed delivery system.

## Offline installation

Use only offline bundles produced by the repository's verified workflow for the exact tested source/runtime combination. Verify artifact versions, license metadata and SHA-256 values before transfer and installation. A bundle is not a signed release, a universal air-gap guarantee, or a substitute for exact release verification. If the manifest and network-isolated checks are not present in the deployed revision, do not hand-build a bundle or bypass verification.

## External RAG/MCP pilot

For an independently operated, explicitly authorized application, follow the [external pilot protocol](operations/external-pilot-protocol.md) and complete the [pilot report template](operations/external-pilot-report-template.md). Repository fixtures and local demos do not count as an external pilot. Keep application content, prompts, credentials and personal data out of evidence bundles.

The latest admission assessment is recorded in the [2026-12-12 external pilot status report](operations/external-pilot-status-2026-12-12.md). It records a not-admitted outcome; it is not a completed pilot or performance report.

## Security and privacy

Read the [threat model](security/threat-model.md), [security checklist](security/security-checklist.md) and [data classification guide](privacy/data-classification.md). A green CI scan is not a penetration test or certification. Deployment owners remain responsible for secrets, TLS, backup, host/network controls and vulnerability response.
