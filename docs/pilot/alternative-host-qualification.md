# Alternative external RAG/MCP host qualification

Status: **archived historical assessment; not an active pilot plan, product workstream, or release gate**

> **Archive notice (2026-12-14):** This document is retained for technical history only. The repository-owned Langflow 1.14.0 integration is qualified for the exact pinned image and synthetic flow in [PR #450](https://github.com/mojtaba-arvin/prefetchguard/pull/450). No independent operator, external host, or written opt-in is required for repository-owned implementation, testing, documentation, packaging, or release. The former external-pilot issues are not active OSS delivery items. Any separately requested third-party environment access remains outside this project scope and requires authorization from its owner.

Date: 2026-12-12 (static candidate comparison retained below as 2026-12-01 evidence)

Historical tracking references: #109, #130, #131, #177, and #193. These records are not active OSS delivery gates.

## Why a replacement is needed

The inspected AnythingLLM path was recorded as no-go in #133 because the required pre-execution interception boundary was not established. The prior Vincio candidate was also recorded as no-go in #162. Do not treat either as an integration target without new, specific evidence.

## Candidate assessment

| Candidate | Evidence reviewed | Preliminary decision | Remaining proof |
|---|---|---|---|
| Langflow | Official component/API docs, PR #334 pinned Docker/API CI, and PR #363 self-hosted image build. | **Repository-owned consumer integration verified; live candidate remains conditional.** A server-installed guarded-retriever component executes through the authenticated Langflow API, and a reproducible self-hosted image installs the local PrefetchGuard wheels. | Inspect the operator's exact deployment and flow; prove every retrieval path is guarded; repeat invocation, cancellation, failure, and rollback acceptance in the operator environment. |
| AnythingLLM | Existing no-go decision in #133 for the inspected pre-execution hook path. | No-go for the inspected path. | Reconsider only if a new version/path provides concrete pre-execution evidence. |
| Vincio | Existing no-go prescreen in #162. | No-go for the previously inspected candidate. | Reconsider only with materially new operator and technical evidence. |

### Langflow evidence

- Custom components are Python classes with declared inputs/outputs; output methods run when connected to downstream nodes: https://docs.langflow.org/components-custom-components
- Langflow documents custom-component execution and its API for building custom components: https://docs.langflow.org/api-reference-api-examples
- Custom component code executes in the Langflow server runtime. Langflow documents that custom components can be blocked and that server-installed component templates can be used instead of allowing arbitrary flow-stored code: https://docs.langflow.org/deployment-block-custom-components
- Langflow warns that custom-component execution is a code-execution capability and should be isolated; the custom-components flag is not a standalone production security boundary.

These sources establish an extension mechanism, not that any existing deployment has a safe hook. The intended integration must be a single guarded-retriever component that performs the policy decision and only invokes the underlying retriever on an allowed decision. Merely placing a policy component earlier in a visual flow is insufficient unless all retrieval routes are structurally forced through it and tested.

## Historical safety conditions for any separately requested external deployment

1. Any separately requested access to a third-party Langflow environment requires authorization from that environment's owner before access. This condition is unrelated to repository-owned engineering and is not a product or release gate.
2. Record the exact Langflow version, image digest, deployment topology, auth model, and custom-component policy.
3. Prefer a server-installed, administrator-reviewed component template. Do not enable public execution of arbitrary flow-stored Python code. Keep custom component authoring restricted to trusted administrators.
4. The project-owned guarded retriever and synthetic API flow are implemented and tested by #334. For a live pilot, verify that the operator's actual flow routes every retrieval invocation through the same guarded boundary.
5. PR #334 proves the invocation contract with an independent test counter on the pinned synthetic host flow. Repeat the counter-based proof against the operator-approved flow and deployment.
6. Enumerate every retrieval entrypoint and prove no bypass path exists. If any path cannot be covered, record no-go.
7. Test collector unavailable/slow/error, redaction, cancellation, bounded resource use, and rollback with primary application behavior preserved.
8. This historical checklist is not a current work plan or OSS release gate. The former #134/#135 and #130/#131/#193 records are not active product tasks. Retain #133 as the historical no-go for the inspected AnythingLLM path.

## Safety and evidence rules

- No live access, provisioning, instrumentation, or contact without explicit operator authorization.
- No project-owned demo can satisfy the independent-pilot requirement.
- Use only synthetic or explicitly approved non-sensitive data.
- Never commit prompts, documents, embeddings, MCP arguments/results, credentials, secrets, or PII.
- No claim of production readiness, SLA, certification, or generalized performance from this candidate assessment.

## Decision

Langflow remains the strongest candidate because it documents operator-installed custom components and explicit component-to-component execution. The project-owned synthetic host path is verified by #334, and the reproducible self-hosted image is merged in #363. The repository-owned Langflow 1.14.0 integration is now qualified by PR #450 for the exact pinned image and synthetic flow only. This historical comparison does not imply live-deployment compatibility or universal interception. External-pilot issues are not part of active OSS delivery.


## Expanded public-doc candidate comparison — 2026-12-01

This is a static architecture screen, not an operator deployment test. The candidate must expose a way to make every retrieval/tool invocation pass through one policy-enforcing boundary before the underlying call.

| Candidate | Public extension evidence | What it proves | What it does not prove | Decision for pilot |
|---|---|---|---|---|
| **Langflow** | Custom Python components; component output methods execute when connected; `_pre_run_setup` and run/output lifecycle hooks. Server-installed templates and administrator-only custom component authoring are documented. [Component lifecycle](https://docs.langflow.org/components-custom-components), [custom-code security](https://docs.langflow.org/deployment-block-custom-components). | A trusted server-installed component can own a retrieval operation inside a designed flow; component code can be restricted to administrators. Current docs state that custom-component creation/code editing require superuser by default starting in 1.13.2. | Does not establish a universal global retrieval middleware, actual flow topology, exact image tag, every retrieval path, or deny-before-retrieval in an operator deployment. `LANGFLOW_ALLOW_CUSTOM_COMPONENTS=false` is not a complete security boundary by itself. | **Preferred conditional candidate** for an operator-controlled flow where every retriever is encapsulated by a guarded component. Minimum security configuration to verify is 1.13.2+ with trusted server templates and public custom code disabled; exact patch/image digest must be pinned by the operator. |
| **Flowise** | Custom Tool functions can be attached to Agent or deterministic Tool nodes; Agentflow V2 exposes a Tool node that invokes the selected tool at a defined workflow step. [Tools and MCP](https://docs.flowiseai.com/tutorials/tools-and-mcp), [Agentflow V2](https://docs.flowiseai.com/using-flowise/agentflowv2). | A custom guarded tool can be used as a deliberately selected tool in a workflow. | Does not establish an engine-wide pre-execution hook or force every retriever/document-store route through the custom tool. The docs reviewed are not version-pinned and do not provide evidence that bypass paths are disabled. | **Not qualified**. Could be reconsidered only for a deployment whose graph and all retriever nodes are structurally constrained and independently tested. |
| **Dify** | Agent strategy plugins can explicitly invoke a tool through `session.tool.invoke(provider_type, provider, tool_name, parameters)`. [Official plugin strategy example](https://github.com/langgenius/dify-docs/blob/main/en/develop-plugin/dev-guides-and-walkthroughs/agent-strategy-plugin.mdx). | Plugin code can explicitly mediate calls that are routed through that plugin invocation path. | Does not establish a platform-wide hook intercepting every retrieval/tool path, nor prove all built-in/custom tools must pass through the plugin. No exact server/plugin version or deployment topology is pinned by the reviewed page. | **Not qualified** as a universal interception host. Could be reconsidered only if the operator can disable/bypass-proof all alternative retrieval/tool paths. |
| **AnythingLLM** | Prior assessment in #133. | Nothing new in this review changes the prior finding. | The inspected hook did not prove the required pre-execution boundary. | **No-go** for the inspected path. |
| **Vincio** | Prior prescreen in #162. | Nothing new in this review changes the prior finding. | The prior candidate was not admitted. | **No-go** for the previously inspected candidate. |

### Qualification decision

No candidate is qualified for a live independent pilot on public documentation alone. Langflow is the best static candidate for a controlled, operator-owned flow because its documented component lifecycle supports a trusted guarded-retriever component and its deployment documentation provides administrator-only custom-code controls. Flowise and Dify expose custom tool/plugin invocation paths, but the reviewed material does not prove a global interception boundary or prevention of bypass paths.

For Langflow, the exact `langflowai/langflow:base-1.14.0` image digest `sha256:d61d923ad1bc8b6f785f228b14220ff40ade9236e5b64bbf840efe9fd2edc1db` is verified by repository-owned synthetic CI in PR #450. This does not imply support for other tags/digests, arbitrary flow topologies, or a live deployment. The tested image installs the reviewed component server-side, disables arbitrary flow-stored custom code and caller-supplied component tweaks, and proves the guarded invocation contract in the synthetic flow.

### What can proceed without operator access

- Maintain this candidate decision record and a generic test protocol.
- Maintain the merged synthetic Langflow integration and its pinned CI acceptance matrix.
- Do not claim universal Langflow compatibility, global interception, or live-pilot readiness. This archived document does not authorize or schedule any live pilot; no external pilot is part of the active OSS roadmap.


## Synthetic guarded-retriever conformance fixture

PR #183 adds adapter-level contract tests for the reusable boundary expected of a host component:

- allow invokes the wrapped retriever exactly once;
- deny and defer invoke it zero times;
- evaluator exceptions and malformed evaluator results fail closed before retrieval.

The fixture uses a fake retriever with an independent invocation counter and synthetic inputs. It does **not** import or run Langflow, does not prove that a deployed flow routes every retrieval path through the component, and does not qualify a Langflow release or deployment. Those remain outside the current OSS delivery scope and are not release gates. Existing timeout tests additionally cover evaluator timeout and saturation for sync/async calls.

Run the fixture with:

```sh
python -m pip install -e packages/python/prefetchguard_core
python -m pip install -e packages/adapters/python/langchain
python -m unittest discover -s packages/adapters/python/langchain/tests -v
```



## Implementation update — 2026-12-09

PR [#334](https://github.com/mojtaba-arvin/prefetchguard/pull/334) is merged. The PR-head GitHub Actions run [48256103289](https://github.com/mojtaba-arvin/prefetchguard/actions/runs/48256103289) and post-merge main CI run [48256539954](https://github.com/mojtaba-arvin/prefetchguard/actions/runs/48256539954) both passed. The PR run passed on head `9fe8fc260002a8ef0c2fae88390ad989268ba320`, using the immutable Langflow 1.13.2 base-image digest recorded above.

The implementation is merged on main at commit `36e5e9d18b8d2f44bef8ea4bc0a3b35f8e9f7059`. The synthetic API acceptance verifies:

| Scenario | HTTP result | Independent retriever calls |
|---|---:|---:|
| Allow | 200 | 1 |
| Deny | 500 | 0 |
| Defer | 500 | 0 |
| Policy evaluator timeout | 500 | 0 |
| Malformed decision | 500 | 0 |
| Evaluator exception | 500 | 0 |
| Retriever exception after Allow | 500 | 1 |
| Attempt to replace a deny policy through API tweaks | 422 `TWEAKS_REFUSED` | 0 |
| Deliberate unguarded bypass sentinel | 200 | 1; detected by the independent counter |

The test host uses server-installed component modules, administrator-only custom component authoring, public custom components disabled, and `LANGFLOW_TWEAKS_POLICY=off`. API credentials and the database-backed API key are generated only inside the ephemeral CI container. The artifact contains a sanitized summary, not prompts, documents, embeddings, or credentials.

This verifies the pinned server-installed component and synthetic flow only. It does not prove global interception of arbitrary Langflow flows or operator deployment compatibility. The former #193/#130/#131 pilot sequence is historical and is not an active OSS qualification gate. Host-driven cancellation and rollback are outside the current repository-owned synthetic acceptance scope; the framework-neutral async adapter suite separately tests cancellation propagation.


## Self-hosted image update — 2026-12-12

[PR #363](https://github.com/mojtaba-arvin/prefetchguard/pull/363) adds the reproducible `deploy/langflow` image. It builds from the exact pinned Langflow 1.13.2 base-image digest used by the synthetic API acceptance, installs the four local PrefetchGuard wheels without contacting a package registry during the image build, and includes only the reviewed server-side loader. CI derives a separate test overlay for synthetic retriever and bypass-probe modules; those modules are not shipped in the deployment image.

PR #363 merged at `b37cc0689d94a5272af8b966b5ca834e64527e4`. Its exact-head CI required aggregate passed, including the Docker/API acceptance. This establishes a repository-owned build and synthetic integration path; it does not qualify an independently operated deployment or every flow topology.
