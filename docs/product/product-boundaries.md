# Product definition and boundaries

## Product statement
PrefetchGuard is a framework-neutral governance and observability layer for externally generated predictive-prefetch candidates used in RAG, MCP, and LLM application pipelines.

It evaluates candidate metadata against explicit policies, records decisions and outcomes, preserves provenance, and exports privacy-filtered operational evidence.

## Intended users
- Platform and backend engineers integrating prefetch into application pipelines.
- Reliability and operations engineers monitoring prefetch behavior and resource impact.
- Security and governance teams reviewing policy decisions and evidence.
- Developers building framework adapters and deployment tooling.

## Core user problem
Speculative prefetch can consume compute, memory, network, and token budgets; access sensitive resources; and create difficult-to-explain behavior. Integrators need a consistent, inspectable decision boundary around candidate execution without replacing their predictor or retrieval stack.

## OSS v1 capability boundary
- Python and TypeScript framework-neutral SDKs.
- Deterministic, constrained YAML/JSON policy evaluation.
- Versioned decision and outcome records.
- W3C PROV-compatible provenance.
- Privacy filters, redaction, and safe telemetry defaults.
- Optional OpenTelemetry export.
- Optional LangChain and MCP adapters.
- Synthetic workloads and deterministic test fixtures.
- Optional collector/query service and lightweight dashboard.
- Metrics, audit export, reproducible evaluation, performance harness, and offline deployment.

## Explicit non-goals for OSS v1
- Training, hosting, or selecting predictive models.
- Replacing retrieval, embedding, vector database, ERP, or general LLM observability products.
- Vendor-specific SAP, Oracle, or Dynamics integrations.
- Enterprise RBAC, advanced multi-tenancy, contractual SLAs, 24/7 support, or long-retention compliance archives.
- Legal advice, regulatory certification, or guarantees of compliance.
- Claims of security, performance, or compatibility that are not backed by reproducible evidence.

## Product principles
1. **Govern, do not predict:** accept externally produced candidates; do not imply prediction quality.
2. **Safe defaults:** deny unsafe or ambiguous execution according to the documented policy contract.
3. **Explainability:** every decision has stable reason codes and traceable policy context.
4. **Privacy first:** content capture is off by default; redact before every sink.
5. **Composable core:** SDKs remain framework-neutral; adapters are optional.
6. **Offline-capable:** core decision behavior must not require outbound network access.
7. **Evidence-led:** measured results, estimates, fixtures, simulations, and targets remain distinct.
8. **Operational honesty:** missing telemetry, unknown outcomes, and failed exports are visible rather than disguised.

## Product change process
A proposed capability must state user problem, target user, expected behavior, non-goals, security/privacy impact, dependency impact, measurable acceptance criteria, and support/maintenance cost. Update this document and the roadmap before implementation when a proposal changes product boundaries.
