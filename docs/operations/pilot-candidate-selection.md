# External pilot candidate selection — technical pre-screen

**Work item:** [#162](https://github.com/mojtaba-arvin/prefetchguard/issues/162)  
**Parent:** [#109](https://github.com/mojtaba-arvin/prefetchguard/issues/109)  
**Assessment date:** 2026-12-01  
**Status:** Technical pre-screen only; no operator has been contacted, no environment accessed, and no pilot authorized.

## Decision summary

- **Do not integrate the inspected AnythingLLM snapshot** at its mandatory primary retrieval or routing-context calls. The source audit in [anythingllm-integration-assessment.md](anythingllm-integration-assessment.md) found no distinct optional speculative-prefetch producer.
- **Preferred technical candidate for operator review: Vincio**, pinned at [Ohswedd/vincio commit d1dfd79ec6eb421a9f613fa714b53f0ea4038bec](https://github.com/Ohswedd/vincio/tree/d1dfd79ec6eb421a9f613fa714b53f0ea4038bec). Its source exposes an explicit opt-in speculative embedding-cache warm before normal retrieval, and the project has a grounded-RAG application surface. This is a technical fit, not evidence of an independent operator or deployment.
- **Current admission decision: NO-GO.** No independent operator has confirmed control of a non-production instance or authorized instrumentation under #130, so no candidate is admitted to the external pilot. Vincio remains the preferred technical candidate for a future operator review only; it is not a selected or deployed pilot. Do not substitute a project-owned test.

## Candidate matrix

| Candidate | Optional prefetch evidence | Boundary assessment | Operational/consent status | Decision |
|---|---|---|---|---|
| AnythingLLM, source commit b01447009150507ae0cfd1304e3492fcaf2a92d8 | No separate speculative RAG producer found. The inspected vector search and router context feed the current primary request. | Denying either changes mandatory retrieval/context behavior. | Operator's deployed revision unknown; no instance access. | Reject this source snapshot as a safe integration target. Re-check only if an authorized operator provides a different exact revision. |
| Vincio, source commit d1dfd79ec6eb421a9f613fa714b53f0ea4038bec | SpeculativePrefetcher.warm() starts an asynchronous embedding-cache warm. ContextApp creates it only when performance.speculative_prefetch is enabled; configuration defaults to false. Runtime invokes warm() before concurrent preparation/retrieval, then cancels/awaits it when preparation completes. | A real optional pre-execution action exists. A deployment-side wrapper can evaluate PrefetchGuard before calling warm(); deny/defer must skip warm entirely while the normal retrieval path remains unchanged. This is embedding-cache warming, not a second vector search. | Public Apache-2.0 project; repository was active at the inspected snapshot. Independent operator, deployed version, and willingness to participate are unverified. | Preferred technical candidate for operator review; not yet admitted as a pilot. |
| URA ChatBot, source commit 302392b9853510eb39f30aa3c2fa59f1e8cdd855 | App/backend/app/native_voice/speculative_prefetch.py starts retrieval from stable partial-ASR prefixes and reuses hits only if the final transcript still matches. | A distinct optional retrieval task exists before final transcript retrieval; the callback boundary appears technically governable. | Public Apache-2.0 repo, but it describes a taxpayer-facing Uganda Revenue Authority system and potentially sensitive operational context. No operator authorization, deployment verification, or suitability approval. | Do not approach or instrument without explicit operator authorization and a separate data/safety review. Not selected. |

## Vincio source trace (source inspection, not pilot evidence)

Pinned source references:

- [vincio/core/config.py](https://github.com/Ohswedd/vincio/blob/d1dfd79ec6eb421a9f613fa714b53f0ea4038bec/vincio/core/config.py): speculative_prefetch defaults to false; opt-in.
- [vincio/core/app.py](https://github.com/Ohswedd/vincio/blob/d1dfd79ec6eb421a9f613fa714b53f0ea4038bec/vincio/core/app.py): constructs SpeculativePrefetcher(self.embedder) only when the option is enabled.
- [vincio/retrieval/prefetch.py](https://github.com/Ohswedd/vincio/blob/d1dfd79ec6eb421a9f613fa714b53f0ea4038bec/vincio/retrieval/prefetch.py): warm() schedules _warm(); the latter calls embed_texts and contains failures as best-effort work.
- [vincio/core/runtime.py](https://github.com/Ohswedd/vincio/blob/d1dfd79ec6eb421a9f613fa714b53f0ea4038bec/vincio/core/runtime.py): runtime calls prefetcher.warm(...) before gather_bounded(...) and cancels/awaits the prefetch handle after preparation.
- [tests/test_performance.py](https://github.com/Ohswedd/vincio/blob/d1dfd79ec6eb421a9f613fa714b53f0ea4038bec/tests/test_performance.py): upstream tests cover successful app execution with the option enabled and failed/cancelled warm behavior. These are upstream tests, not independently rerun by PrefetchGuard.

The source call graph establishes a candidate hook, not actual compatibility with a deployed version. Before implementation, pin the operator's deployed Vincio commit and verify the same call site still exists.

## Proposed deployment-side integration contract

Keep all changes in an operator-owned deployment overlay or upstream-approved extension; do not add a Vincio connector to PrefetchGuard core.

1. Construct a metadata-only candidate for the optional embedding warm. Do not send query text, prompt text, documents, vectors, credentials, or raw context to PrefetchGuard telemetry.
2. Evaluate the policy synchronously before invoking SpeculativePrefetcher.warm().
3. On allow, invoke the original warm() and retain its cancellation/result behavior.
4. On deny, defer, timeout, stale candidate, budget exhaustion, policy error, or unavailable governance adapter, do not invoke warm(); continue the normal preparation and primary retrieval unchanged.
5. Record a correlation ID and a bounded opaque resource reference. Keep the independent invocation counter outside the decision/audit sink.
6. Verify that disabling or denying prefetch does not suppress primary retrieval, model routing, or context compilation.
7. Test cancellation, timeout, failure, and collector outage without allowing optional telemetry to block the primary request.

## Admission gates

- [ ] #130: affirmative written operator opt-in, scope, data handling, access, and rollback owner.
- [ ] #131: exact deployed commit/version, topology, image digest, runtime, configuration fingerprint, and restore owner.
- [ ] Re-run source call-graph inspection at the operator's exact commit.
- [ ] Operator approves the deployment-side patch/overlay and the metadata allowlist.
- [ ] Prove deny/defer callback count is zero while primary retrieval succeeds.
- [ ] Prove telemetry redaction and collector-outage fail-safe behavior.
- [ ] Preserve sanitized raw observations and reproducible commands.

## Explicit non-claims

This document is a public-source technical pre-screen. It is not operator consent, a deployment record, an integration test, a performance measurement, an external pilot, or proof of production readiness. No outreach or environment access has occurred.

## Explicit pilot-admission decision — 2026-12-01

**Decision: NO-GO / no candidate admitted to the external pilot at this time.**

The source-level technical pre-screen is complete and identifies Vincio as the strongest technical fit among the inspected public candidates. However, the required independent-operator criterion is not met: no operator has confirmed control of a non-production instance, supplied its exact deployed revision, or provided the affirmative written authorization required by #130. Therefore this is not a pilot candidate selection or admission. No outreach, environment access, instrumentation, or deployment is authorized or claimed.

This resolves #162 with an explicit no-go outcome under its acceptance criteria. Keep parent epic #109 open. Re-open candidate admission only after an independent operator initiates participation and completes #130; then verify the exact deployed revision and create a scoped integration task. A future operator-owned candidate may differ from Vincio.
