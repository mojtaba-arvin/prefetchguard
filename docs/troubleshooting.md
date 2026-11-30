# Troubleshooting

This guide covers the OSS packages and optional services. First identify the package boundary involved; the repository root is not a single Python or npm package.

## Python imports or installation failures

Install the specific package from the repository root, for example:

```sh
python -m pip install -e packages/python/prefetchguard_core
python -m pip install -e packages/python/prefetchguard_policy
```

Use the same virtual environment for installation and execution. If an import still fails, inspect the installed distribution with `python -m pip show prefetchguard-core` or `python -m pip show prefetchguard-policy`, then reinstall the relevant package. Do not install the repository root as though it were a single package.

## TypeScript build or module-resolution failures

The framework-neutral core package and each adapter have their own package root and lockfile. Run `npm ci` and `npm test` from the package directory documented by that package's README. For the MCP middleware, use its bundled standalone package contract and import core types from `@prefetchguard/mcp-middleware/core`; do not rely on a monorepo-relative `dist` path.

Use Node.js 22 or newer for the CI-supported TypeScript package workflows. A successful compile does not prove compatibility with every host MCP SDK or transport version.

## Policy parse errors or unexpected decisions

- Confirm `schemaVersion`, `policyId`, `version`, unique rule IDs and supported rule fields.
- Check the policy package README and [policy language schema](../schemas/policy/policy-document.schema.json) for the exact contract.
- Supply runtime facts explicitly. Missing confidence, freshness, resource category or budget data is not silently treated as a safe default.
- Review the stable `reasonCode`, matched rule IDs, policy version and policy hash. Do not infer a prefetch occurred from an `allow` decision alone.
- `deny` and `defer` must prevent speculative execution in the integration layer. If the handler ran, treat it as an integration defect and preserve a minimal synthetic reproduction.

## MCP middleware behavior

Only requests explicitly marked with `_meta.prefetchguard.speculative === true` are governed. Other calls pass through unchanged. A `PolicyBlockedError` means the middleware intentionally did not call the tool handler; inspect its decision record and policy context.

Timeouts abort the handler's `AbortSignal`, but JavaScript cannot forcibly stop a non-cooperative handler. Retries are disabled by default and require an explicit idempotency declaration. Do not enable retries for side-effecting tools unless the tool itself guarantees idempotency. See the [MCP middleware guide](../packages/adapters/typescript/mcp/README.md).

## Collector authentication and readiness

The collector returns `503 auth_not_configured` when no authentication hook is configured. The default ASGI entrypoint reads `PREFETCHGUARD_API_TOKEN`; send it as `Authorization: Bearer <token>`. Do not put tokens in source control or command history.

- `/healthz` is a liveness check; it does not prove storage is writable.
- `/readyz` checks the configured storage and can return `503 storage_unavailable`.
- `401` indicates missing/invalid authorization.
- `413` indicates the request body exceeded the configured byte limit.
- `415` indicates a non-JSON content type.
- `422` indicates an invalid batch envelope, event, filter or query limit.
- `207` means the batch was partially accepted; inspect `accepted`, `duplicates` and `rejected` rather than treating it as all-or-nothing success.

For SQLite, confirm the database path selected by the deployed collector version, then ensure its parent directory exists and is writable by the collector UID. Do not copy a live SQLite database file as a backup while writes are active; use SQLite's online backup mechanism or stop/quiesce writers and follow SQLite's documented WAL handling. Test restore procedures before relying on backups.

## Dashboard shows missing or empty metrics

The dashboard is read-only. Confirm the collector URL, authentication and query filters first. Some rates require ground-truth or measured-cost sidecars; without those inputs the UI should show unavailable data rather than invent a denominator. Collector ingestion success does not imply a metric has sufficient observations.

## Offline installation or manifest verification

Use the staged artifacts and lockfiles produced for the target runtime. Verify the manifest and SHA-256 values before installation. If an artifact is missing, its license metadata is unknown, or a digest differs, stop rather than bypassing verification. The offline workflow is a build/install proof for the included artifacts, not proof that every third-party service or runtime can operate air-gapped.

## Benchmark results look inconsistent

Use the same source commit, workload, dependency lock, hardware, runtime, warm-up, repetitions and measurement settings. Preserve raw outputs and failed/missing observations. Distinguish measured local evaluator latency from synthetic fixture outcomes, estimated resource costs and aspirational targets. The current benchmark harnesses do not measure end-to-end retrieval, network, storage or model latency.

See [comparative evaluation](../benchmarks/experiments/README.md), [performance methodology](../benchmarks/performance/README.md), and the [evidence integrity protocol](engineering/evidence-integrity.md).

## Privacy or security concern

Do not attach real prompts, customer documents, embeddings, credentials, bearer tokens or production payloads to an issue. Replace them with synthetic data and opaque identifiers. For vulnerability reports, follow [SECURITY.md](../SECURITY.md) rather than opening a public issue with exploit details.
