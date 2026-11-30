# External pilot candidate assessment

**Issue:** [#109](https://github.com/mojtaba-arvin/prefetchguard/issues/109)  
**Assessment date:** 2026-11-30  
**Decision:** Select AnythingLLM as the first candidate to approach; do not treat it as an approved or deployed pilot.

## Recommended candidate

- Project: [AnythingLLM](https://github.com/Mintplex-Labs/anything-llm)
- Operator/maintainer: Mintplex Labs (repository owner: `Mintplex-Labs`)
- Product fit: its public README describes document chat, document ingestion and retrieval, built-in AI agents, multi-user deployments, a developer API, and explicit MCP compatibility.
- Deployment options: the project documents Docker and desktop deployments; the pilot should use a dedicated non-production Docker instance controlled by an operator who explicitly volunteers.
- Candidate status: public project fit confirmed from repository documentation only. No maintainer response, deployment, authorization, compatibility test, or performance result is implied.

## Why this is the first candidate

AnythingLLM provides both sides of the target use case in one independently maintained application: a document/RAG workflow and MCP-compatible agent tooling. That makes it a stronger first pilot candidate than a generic MCP server with no end-user RAG application. Its developer API and self-hosted Docker option also provide plausible integration and rollback surfaces without modifying PrefetchGuard core.

Public source reviewed: [AnythingLLM README](https://github.com/Mintplex-Labs/anything-llm#readme). The README is discovery evidence, not proof that a particular release exposes a compatible hook for PrefetchGuard.

## Mandatory preflight before implementation

The operator must explicitly confirm all of the following:

1. They control the selected AnythingLLM instance and can authorize instrumentation.
2. The instance is isolated/non-production or uses synthetic/explicitly approved non-sensitive documents and prompts.
3. They can provide exact AnythingLLM commit/version, deployment topology, model/vector-store versions, and a rollback owner.
4. They can expose or implement a narrow retriever/tool invocation boundary where PrefetchGuard can govern candidate execution before the callback.
5. They can run prefetch-off, ungoverned, and governed modes under the same frozen workload and measurement boundary.
6. They can retain sanitized raw observations and independently reproduce the report.

If the MCP compatibility path does not expose a safe pre-execution decision boundary, use the document retrieval path instead. Do not instrument after the retriever/tool has already executed and claim that denied work was prevented.

## Proposed pilot topology

- Dedicated AnythingLLM Docker instance, isolated from customer data and production credentials.
- Synthetic document corpus with stable checksums and a versioned query workload.
- PrefetchGuard SDK/adapter outside the core, wrapping only the verified pre-execution retrieval/tool boundary.
- Three modes: baseline with prefetch disabled; existing/un governed prefetch; PrefetchGuard-governed prefetch.
- Collector/export disabled initially; enable only after payload minimization and privacy scans pass. No prompt, document, embedding, MCP argument/result, token, or personal data in telemetry.
- A single operator-controlled kill switch restores the original path; primary requests must remain functional with PrefetchGuard and its collector unavailable.

This is a proposed topology, not a verified integration design. Confirm actual hook points against the exact selected AnythingLLM revision before writing adapter code.

## Outreach and authorization record

- Outreach sent: **No**.
- Operator authorization: **Not obtained**.
- Pilot environment: **Not provisioned**.
- Pilot execution: **Not started**.

A public repository is not consent to instrument or deploy against its maintainers' infrastructure. Obtain a positive written response and an operator-provided test environment before connecting to any external service. If no response or authorization is obtained, select another willing operator; do not silently substitute a PrefetchGuard-owned demo.

## Prepared outreach request

> We maintain PrefetchGuard, an open-source prefetch-governance SDK. We are seeking an independently operated, isolated AnythingLLM deployment for a small, non-production validation. The test would use synthetic documents only, compare prefetch-off / ungoverned / governed modes, verify deny-before-execution and rollback, and publish sanitized reproducible measurements with limitations. We would not request production/customer data, credentials, or access to your hosted infrastructure. Would your team or a community operator be willing to nominate an instance owner and explicitly authorize this test? Participation is entirely optional; no endorsement or product claim would be implied.

## Exit criteria

Do not mark #109 complete until an operator accepts, a real deployment and rollback are demonstrated, the frozen three-mode experiment is run, sanitized raw evidence is retained, and a clean independent reproduction/report is reviewed.
