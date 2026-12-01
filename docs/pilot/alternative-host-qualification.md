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

For Langflow, treat **1.13.2+ only as a minimum security-configuration baseline to verify**, not as a tested compatible release or a pinned deployment. The operator must supply the exact patch version, immutable image digest, auth mode, custom-component settings, flow export, and full retrieval-entrypoint inventory. The release-specific component template must be reviewed and installed server-side; arbitrary flow-stored custom code must remain disabled. The guarded component must own the retriever invocation and fail closed before any retrieval call.

### What can proceed without operator access

- Maintain this candidate decision record and a generic test protocol.
- Prepare a reusable synthetic conformance fixture that records retriever invocation count.
- Do not claim host compatibility, change #133's no-go, or schedule live #134/#135 integration until #130 admission and #131 environment identification are complete.


## Synthetic guarded-retriever conformance fixture

PR #183 adds adapter-level contract tests for the reusable boundary expected of a host component:

- allow invokes the wrapped retriever exactly once;
- deny and defer invoke it zero times;
- evaluator exceptions and malformed evaluator results fail closed before retrieval.

The fixture uses a fake retriever with an independent invocation counter and synthetic inputs. It does **not** import or run Langflow, does not prove that a deployed flow routes every retrieval path through the component, and does not qualify a Langflow release or deployment. Those remain operator-environment acceptance checks under #130/#131. Existing timeout tests additionally cover evaluator timeout and saturation for sync/async calls.

Run the fixture with:

```sh
python -m pip install -e packages/python/prefetchguard_core
python -m pip install -e packages/adapters/python/langchain
python -m unittest discover -s packages/adapters/python/langchain/tests -v
```

