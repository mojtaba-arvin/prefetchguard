# Alternative external RAG/MCP host qualification

Status: **conditional candidate; not approved for live integration**

Date: 2026-12-01

Parent: #109  
Tracking issue: #177  
Operator admission gate: #130

## Why a replacement is needed

The inspected AnythingLLM path was recorded as no-go in #133 because the required pre-execution interception boundary was not established. The prior Vincio candidate was also recorded as no-go in #162. Do not treat either as an integration target without new, specific evidence.

## Candidate assessment

| Candidate | Evidence reviewed | Preliminary decision | Remaining proof |
|---|---|---|---|
| Langflow | Official docs describe custom Python components with typed inputs/outputs and component execution through `run()` / output methods. Flows explicitly connect component outputs to downstream inputs. | **Conditional candidate** for a controlled RAG flow, not a confirmed pass. A server-installed, operator-reviewed guarded-retriever component could own the retrieval call and refuse to invoke it on deny/defer. | Pin an exact supported release; inspect the actual operator flow; prove every retrieval path passes through the guarded component; test deny-before-retrieval with an independent invocation counter; verify failure/timeout/cancel and rollback behavior. |
| AnythingLLM | Existing no-go decision in #133 for the inspected pre-execution hook path. | No-go for the inspected path. | Reconsider only if a new version/path provides concrete pre-execution evidence. |
| Vincio | Existing no-go prescreen in #162. | No-go for the previously inspected candidate. | Reconsider only with materially new operator and technical evidence. |

### Langflow evidence

- Custom components are Python classes with declared inputs/outputs; output methods run when connected to downstream nodes: https://docs.langflow.org/components-custom-components
- Langflow documents custom-component execution and its API for building custom components: https://docs.langflow.org/api-reference-api-examples
- Custom component code executes in the Langflow server runtime. Langflow documents that custom components can be blocked and that server-installed component templates can be used instead of allowing arbitrary flow-stored code: https://docs.langflow.org/deployment-block-custom-components
- Langflow warns that custom-component execution is a code-execution capability and should be isolated; the custom-components flag is not a standalone production security boundary.

These sources establish an extension mechanism, not that any existing deployment has a safe hook. The intended integration must be a single guarded-retriever component that performs the policy decision and only invokes the underlying retriever on an allowed decision. Merely placing a policy component earlier in a visual flow is insufficient unless all retrieval routes are structurally forced through it and tested.

## Required proof before selecting Langflow

1. An independently operated Langflow instance owner provides affirmative written opt-in under #130, including scope, access, synthetic workload, data handling, stop conditions, and rollback owner.
2. Record the exact Langflow version, image digest, deployment topology, auth model, and custom-component policy.
3. Prefer a server-installed, administrator-reviewed component template. Do not enable public execution of arbitrary flow-stored Python code. Keep custom component authoring restricted to trusted administrators.
4. Implement a guarded retriever that owns the actual retrieval invocation. On deny, defer, timeout, malformed policy, or unavailable policy service, it must not invoke the underlying retriever.
5. Instrument a test-only independent retriever invocation counter. Prove allowed invokes exactly once and denied/deferred/failed decisions invoke zero times.
6. Enumerate every retrieval entrypoint and prove no bypass path exists. If any path cannot be covered, record no-go.
7. Test collector unavailable/slow/error, redaction, cancellation, bounded resource use, and rollback with primary application behavior preserved.
8. Only after these checks may #133 be superseded/replaced with a Langflow-specific integration task and #134/#135 dependencies be revised.

## Safety and evidence rules

- No live access, provisioning, instrumentation, or contact without explicit operator authorization.
- No project-owned demo can satisfy the independent-pilot requirement.
- Use only synthetic or explicitly approved non-sensitive data.
- Never commit prompts, documents, embeddings, MCP arguments/results, credentials, secrets, or PII.
- No claim of production readiness, SLA, certification, or generalized performance from this candidate assessment.

## Decision

Langflow is the strongest candidate identified in this static review because it documents operator-installed custom components and explicit component-to-component execution. It is **not yet qualified**: the exact operator deployment, version, topology, and deny-before-retrieval proof are unknown. Keep #177 and #130 open. Do not start live integration until the admission and technical proof gates pass.
