# Compatibility matrix

This matrix records the package constraints currently declared and exercised in CI. It is not a promise that every future version is compatible.

| Component | Runtime / dependency range | Validation |
|---|---|---|
| Python core SDK | Python 3.10+ | Unit tests and shared golden-record parity |
| Python policy evaluator | Python 3.10+; PyYAML and jsonschema | Policy schema, deterministic evaluation and missing-fact tests |
| Python provenance/privacy/metrics/audit/alerts | Python 3.10+ | Component tests; audit/alerts have dedicated suites |
| Collector | Python 3.12+ | Collector API tests; optional SQLite storage |
| TypeScript core SDK | Node.js 22+ for CI; no runtime dependencies | TypeScript build and Node tests |
| MCP middleware | Node.js 22+ for CI; bundled `@prefetchguard/core` runtime | Middleware tests plus clean offline local-tarball install; no live MCP server required |
| LangChain adapter | `langchain-core>=0.3,<2` when optional Runnable integration is installed | Framework-neutral tests plus compatibility guards |
| Langflow adapter | Optional Langflow host API; no Langflow dependency in core imports | A self-hosted Dockerfile builds from the pinned Langflow 1.13.2 base-image digest and installs local PrefetchGuard wheels. CI builds that image, adds synthetic-only probes in a separate test overlay, then verifies trusted component registration, authenticated API execution, guarded invocation matrix, API tweak refusal, and bypass detection. Evidence is limited to this image and synthetic flow. |
| Haystack adapter | Optional `haystack-ai==3.6.0`; Python `>=3.11` | Sync/async component contract tests, deny/defer zero-delegate enforcement, mandatory-branch isolation, cancellation/concurrency, metadata-only outcome privacy, and optional wheel build. The component must be explicitly wired; no global interception is claimed. |
| Dashboard | Node.js 22+ for CI; dependency-free | Node test runner |

The shared decision and provenance contracts are versioned independently under `schemas/`. The decision record contract is JSON Schema 2020-12 version 1.0.0. Framework-neutral adapter tests use fake retrievers/handlers. The Langflow row is backed by the pinned host integration, but neither layer proves compatibility with every host release, arbitrary flow topology, or operator deployment.

For release support, pin exact dependency versions in lockfiles and rerun the integration workflow on the release tag. A passing test matrix is evidence for the tested runtime and dependency set only.
