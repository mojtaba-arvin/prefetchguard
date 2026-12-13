# ADR-011: Langflow as the first synthetic consumer integration

- **Status:** Accepted
- **Date:** 2026-12-09
- **Decision owner:** Repository owner
- **Related issues:** #328, #329, #330, #363
- **Related pilot tracking:** #109, #130, #131, #177, #183, #193

## Context

PrefetchGuard is a framework-neutral governance layer. Its value must be demonstrated at a real consumer boundary: a host application must execute its normal retrieval flow while PrefetchGuard decides whether the underlying retriever may be invoked.

The repository already contains a framework-neutral synthetic guarded-retriever conformance fixture (#183). It verifies allow invokes the wrapped retriever exactly once and deny, defer, malformed decisions, and evaluator failures invoke it zero times. That fixture does not run an external host application.

The static candidate assessment in #177 and `docs/pilot/alternative-host-qualification.md` identifies Langflow as the strongest conditional candidate because it documents custom components, component lifecycle, and server-side controls for custom code. This evidence does not establish a safe interception boundary in an arbitrary deployed flow.

## Decision

Use **Langflow as PrefetchGuard's first open-source consumer for automated, synthetic integration testing**.

The integration will be an optional adapter, implemented as a trusted server-installed component/template that owns the actual retriever invocation. The component must obtain a PrefetchGuard decision before invoking the retriever. It must not delegate enforcement to a preceding visual node whose output can be bypassed.

The GitHub Actions integration will run a real, pinned Langflow container and execute a deterministic synthetic flow through Langflow's supported execution API. It will not call the component only in-process and claim host integration.

## Security and privacy constraints

1. Install only a reviewed, trusted server-side component/template.
2. Keep arbitrary flow-stored custom Python code disabled. Do not weaken Langflow's administrator controls to make tests pass.
3. Do not expose a public custom-code authoring surface or run untrusted flow exports.
4. Use synthetic, non-sensitive fixtures only. Never include prompts, document contents, embeddings, customer data, credentials, or PII in logs or artifacts.
5. The guard must fail closed before retrieval on deny, defer, timeout, malformed policy/decision, evaluator error, and unavailable guard.
6. Keep the Langflow dependency optional; core SDKs and existing integrations must remain usable without Langflow installed.
7. Pin the Langflow release and immutable container digest used by CI. Do not use `latest`.

## Required automated contract

An independent test-only retriever invocation counter must establish:

| Guard result / condition | Underlying retriever invocations |
|---|---:|
| Allow | Exactly 1 |
| Deny | 0 |
| Defer | 0 |
| Timeout | 0 |
| Malformed decision | 0 |
| Evaluator exception | 0 |
| Unavailable guard | 0 (required fail-closed condition; not separately exercised in the pinned host matrix) |

The integration must invoke the flow through Langflow's supported API, verify component registration and execution, and fail if any assertion is violated. Exception propagation, privacy-safe metadata, readiness, and clean container shutdown are covered by the pinned host job. Framework-neutral async adapter tests separately cover cancellation propagation; the Langflow host job does not claim host-triggered cancellation or rollback acceptance.

The API host must set `LANGFLOW_TWEAKS_POLICY=off`. A caller attempt to replace a server-owned deny policy with an allow policy through the API `tweaks` field must be rejected with HTTP 422 `TWEAKS_REFUSED` before retrieval.


## Implementation status and pinned-host evidence — 2026-12-09

The selected integration is implemented:

- The optional Langflow adapter is merged in [PR #332](https://github.com/mojtaba-arvin/prefetchguard/pull/332), closing #329.
- The real Docker/API consumer integration is merged in [PR #334](https://github.com/mojtaba-arvin/prefetchguard/pull/334), closing #330.
- The pinned host is `langflowai/langflow:base-1.13.2@sha256:3c08da866809d5d9f3b6825b8aec67b5b7b6011764d2677102587fc859793f5c`.
- Exact PR head tested: `9fe8fc260002a8ef0c2fae88390ad989268ba320`; merged main commit: `36e5e9d18b8d2f44bef8ea4bc0a3b35f8e9f7059`; PR-head GitHub Actions run: [48256103289](https://github.com/mojtaba-arvin/prefetchguard/actions/runs/48256103289); post-merge main CI: [48256539954](https://github.com/mojtaba-arvin/prefetchguard/actions/runs/48256539954) and cross-language acceptance: [48256539945](https://github.com/mojtaba-arvin/prefetchguard/actions/runs/48256539945).
- The job installs the trusted component and two CI-only synthetic components as separate server-owned modules. It runs non-root, keeps public custom components disabled, restricts authoring to administrators, and sets `LANGFLOW_TWEAKS_POLICY=off`.
- A generated superuser session and database-backed API key exist only inside the ephemeral CI container. No external model-provider key is used. Only a sanitized scenario summary is uploaded.

The exact-host API matrix passed:

| Scenario | HTTP result | Retriever invocations |
|---|---:|---:|
| Allow | 200 | 1 |
| Deny | 500 | 0 |
| Defer | 500 | 0 |
| Policy timeout | 500 | 0 |
| Malformed decision | 500 | 0 |
| Evaluator exception | 500 | 0 |
| Retriever exception after Allow | 500 | 1 |
| Attempted deny-to-allow policy override through API tweaks | 422 `TWEAKS_REFUSED` | 0 |
| Deliberate unguarded bypass sentinel | 200 | 1; independent counter detects the bypass |

This evidence qualifies only the pinned image, trusted component modules, and synthetic flow. It does not prove global interception of arbitrary Langflow flows or qualify an operator deployment. #193 remains open and requires #130 and #131. Host-driven cancellation and rollback remain live-operator acceptance items; async cancellation propagation is separately covered by the framework-neutral adapter unit tests.

## Self-hosted image delivery — 2026-12-12

[PR #363](https://github.com/mojtaba-arvin/prefetchguard/pull/363) adds a reproducible self-hosted Langflow image under `deploy/langflow`. The Dockerfile pins the exact 1.13.2 base-image digest already used by the synthetic API acceptance, installs the four locally built PrefetchGuard wheels offline, and copies only the reviewed server-side component loader. CI builds this production image first, verifies its non-root runtime and absence of test-only components, then builds a separate test overlay containing the synthetic retriever and bypass probes.

PR #363 merged at `b37cc0689d94a5272af8b966b5ca834e64527e4`. The exact PR-head required aggregate passed, including Docker/API acceptance. The post-merge roadmap reconciliation is in PR #365, merged at `e49ea908111cc2ee412c1e019a0590f7394ff747`.

This completes the repository-owned adapter, pinned synthetic host integration, and reproducible self-hosted image path. It does not qualify an independently operated Langflow deployment or every possible flow topology. This repository-owned path is sufficient for OSS implementation and engineering acceptance; it requires no external operator opt-in. The independent pilot under #130/#131/#193 is optional post-completion deployment validation only. No operator opt-in, environment inventory, outreach, or live test is claimed.

## Alternatives considered

- **Dify:** substantial RAG/workflow capabilities, but the reviewed public plugin/tool path does not prove that every retrieval route is forced through one policy boundary.
- **RAGFlow:** strong RAG engine, but no better verified pre-retrieval extension contract was established in the current repository evidence.
- **AnythingLLM:** no-go for the inspected path in #133; do not revive without materially new evidence.
- **Vincio:** no-go for the previously inspected candidate in #162.
- **LangChain-only synthetic adapter tests:** already covered in #183 and useful as unit/conformance evidence, but they do not prove integration with a real host application.

Langflow is selected for a bounded test target, not because it is proven universally safer or more popular.

## Lifecycle boundary and evidence claims

This decision authorizes repository-owned adapter development and synthetic CI integration. Passing CI proves only the tested Langflow image, component, flow, and synthetic cases at the recorded source SHA.

It does **not** prove:
- all retrieval paths in arbitrary Langflow flows are guarded;
- compatibility with untested Langflow versions or deployment topologies;
- production readiness, security certification, SLA, or performance characteristics;
- acceptance by an independent operator or operation in a customer environment.

An independent live deployment qualification, if pursued, is separately governed by #130 (operator authorization before external access), #131 (authorized environment inventory), and #193 (exact deployment and retrieval-path qualification). These are gates only for that optional external pilot. They are not prerequisites for repository-owned implementation, testing, documentation, release, or OSS completion. Synthetic project-owned CI establishes bounded, reproducible repository evidence; it does not claim live deployment qualification.

No live outreach, access, provisioning, instrumentation, or testing is authorized by this ADR.

## Consequences

- The optional Langflow adapter is implemented and merged in #332; the pinned Docker/API consumer integration is implemented and merged in #334; the reproducible self-hosted image is implemented and merged in #363.
- Keep the generic conformance fixture (#183) as the fast, framework-neutral contract layer.
- Keep optional host-specific operator qualification under #193, sequenced after #130 and #131 only when an external pilot is actually pursued.
- Revisit the selection only if the Langflow extension contract changes materially, its integration cannot meet the fail-closed boundary, or a stronger consumer candidate is supported by concrete evidence.

## Review triggers

Reconsider this ADR if:
- Langflow cannot safely register and execute a trusted server-installed component without enabling arbitrary flow-stored code;
- the supported execution API or component lifecycle changes incompatibly;
- the integration requires secrets, paid external providers, or production services to pass CI;
- a bypass path is found in the controlled synthetic flow;
- the project changes its framework-neutral/optional-integration product boundary.
