# Security implementation checklist

Use this checklist for each package, adapter, service, and release. A checked item must point to a test, configuration, or review artifact; an unchecked item is not evidence of completion.

## Inputs and policy
- [ ] Runtime validation at every public input boundary.
- [ ] Explicit byte, depth, length, count, numeric, and timeout limits.
- [ ] Constrained policy parser; no executable expressions, eval/exec, implicit network, or filesystem access.
- [ ] Unsupported safety-critical values fail closed with stable reason codes.
- [ ] Policy version/hash is recorded with each decision.

## Privacy and telemetry
- [ ] Typed allow-list serialization; unknown fields excluded.
- [ ] Redaction before every callback, log, exporter, persistence layer, and dashboard.
- [ ] Nested payload, URL query, header, exception, and adversarial key tests.
- [ ] No raw prompts, documents, embeddings, credentials, or tool payloads in fixtures/logs.
- [ ] Bounded event sizes and observable drops/rejections.

## Services and operations
- [ ] Authentication and authorization on remote endpoints.
- [ ] Tenant scoping enforced server-side where applicable.
- [ ] TLS and secret-management configuration documented.
- [ ] Rate, concurrency, request, batch, and query limits.
- [ ] Durable commit before success acknowledgement.
- [ ] Retention, deletion, backup, and export access documented.
- [ ] Retry and queue bounds with explicit overflow behavior.

## Supply chain and release
- [ ] Dependency lockfiles and reproducible build inputs.
- [ ] Dependency/container scanning results scoped to actual checks.
- [ ] SBOM and artifact provenance generated where supported.
- [ ] No secrets in repository history or build logs.
- [ ] Release artifacts tied to an exact source commit.

## Evidence
- [ ] Tests cover positive, negative, boundary, and failure cases.
- [ ] CI results identify exact commit SHA.
- [ ] Findings and exceptions are retained; no unsupported certification/compliance claims.
