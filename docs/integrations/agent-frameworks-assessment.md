# Agent orchestration and tool-execution integration assessment

**Scope:** research-only assessment for issue [#416](https://github.com/mojtaba-arvin/prefetchguard/issues/416), under ecosystem roadmap [#414](https://github.com/mojtaba-arvin/prefetchguard/issues/414).  
**Evidence cut-off:** 2026-12-14.  
**Evidence class:** upstream documentation and source inspection only. No framework package was installed or locally exercised for this document. The results do not establish compatibility, production adoption, or predictive-prefetch behavior.

## Executive decision

None of the assessed frameworks is documented as generating PrefetchGuard-style predictive candidates natively. They do expose useful **pre-tool-execution** seams. These seams can enforce a decision for an externally generated candidate, but ordinary model-selected tool calls, parallel tool calls, retries, and workflow scheduling are not predictive prefetch.

- **Feasible surfaces:** LangGraph ToolNode wrappers, CrewAI before-tool hooks, and Microsoft Agent Framework function middleware / pre_tool_call hooks.
- **Constrained surface:** AutoGen's intervention handler can gate a FunctionCall routed through its explicit ToolAgent pattern; this is not evidence of a universal hook across every AutoGen tool-execution path.
- **Do not duplicate:** MCP tool dispatch is already covered by PrefetchGuard's optional TypeScript MCP middleware for explicitly marked speculative calls.
- **Do not start a new Semantic Kernel adapter:** Microsoft now identifies Microsoft Agent Framework as Semantic Kernel's successor. Evaluate the successor as the forward-looking Microsoft surface rather than adding a new adapter to the predecessor.
- **No adapter issue is recommended yet.** A framework hook is only an execution boundary; a separate external predictor must supply an explicitly marked candidate and a real product use case must justify another maintained package.

## Evidence and scope rules

| Label | Meaning in this assessment |
|---|---|
| Documented | An upstream document or source file describes the API or behavior. |
| Inferred integration shape | A possible PrefetchGuard wrapper pattern derived from the documented API; not locally tested. |
| Not demonstrated | No primary-source evidence was found for native predictive candidate generation, stable candidate identity, or downstream usefulness attribution. |
| Tested | Reserved for an exact local/synthetic host run. **No framework in this document is labeled tested.** |

Version discipline:

- **LangGraph:** current upstream main source snapshot; no immutable release tag was pinned or installed.
- **CrewAI:** the upstream repository's versioned v1.13.0 execution-hooks documentation; no package was installed.
- **AutoGen:** current stable documentation snapshot; no package was installed.
- **Semantic Kernel:** current Microsoft Learn filter documentation; no package was installed.
- **Microsoft Agent Framework:** Microsoft documents the successor at version 1.0; this is a documentation claim, not a local compatibility test.
- **MCP:** the 2026-07-28 protocol specification; PrefetchGuard's own MCP package remains governed by its separate compatibility matrix.

## Framework evidence matrix

| System | Candidate generation | Supported pre-execution seam | What can be denied before execution? | Evidence boundary and disposition |
|---|---|---|---|---|
| **LangGraph** | No native predictive-prefetch producer identified. A model-generated tool call is an ordinary requested action unless an external producer explicitly marks it speculative. | ToolNode accepts synchronous wrap_tool_call and asynchronous awrap_tool_call wrappers. The wrapper receives a request and an execution callable. | A wrapper can return a ToolMessage or Command without calling the execution callable. | **Feasible surface; not tested.** The source documents that the execution callable may be called multiple times for retries, while ToolNode fans calls out through an executor / asyncio.gather. An adapter must enforce one allowed invocation per candidate and use concurrency-safe idempotency. |
| **CrewAI** | No native predictive-prefetch producer identified. Planning, task scheduling, and parallel agent work are not predictive prefetch by themselves. | Versioned execution-hooks documentation exposes before_tool_call and after_tool_call; hooks can be global or crew-scoped. | A before-tool hook can return False to block the tool call. After-tool hooks can inspect the completed call. | **Feasible surface; not tested.** Hook order and registration scope matter; the context includes tool identity and input, so raw arguments must not be copied into telemetry. A candidate marker still has to come from an external predictor. |
| **AutoGen** | No native predictive-prefetch producer identified. Function calls are generated as part of ordinary agent execution. | The documented intervention-handler cookbook intercepts FunctionCall messages sent from a custom RoutedAgent to a ToolAgent. ToolAgent.handle_function_call executes the tool. | The intervention handler can reject/drop or transform the routed message before the tool agent receives it. | **Constrained / no generic adapter yet.** The evidence proves the custom ToolAgent route only. It does not prove that every AgentChat or custom tool path passes through this handler. A safe adapter would require an explicitly owned ToolAgent route and tests for cancellation and duplicate delivery. |
| **Semantic Kernel** | No native predictive-prefetch producer identified. Kernel function invocation is ordinary function execution. | Function invocation filters wrap a function call and receive a continuation (next). | A filter can short-circuit by not calling next; post-execution result changes cannot undo a function that already ran. | **Do not create a new adapter against Semantic Kernel without a separate product decision.** Microsoft's Python project README now identifies Microsoft Agent Framework as the successor. Retain the filter evidence as API context, but evaluate the successor for future work. |
| **Microsoft Agent Framework** | No native predictive-prefetch producer identified. Agent tool calls are still ordinary tool calls unless an external producer supplies a candidate marker. | Agent Hooks expose pre_tool_call; function middleware intercepts individual function invocations. The Python middleware API provides a FunctionInvocationContext and call_next. | A pre-tool hook or function middleware can short-circuit before the function continuation is invoked. | **Promising follow-up candidate; not tested.** The documented approval and middleware ordering rules must be preserved. Middleware that runs only after approval is not a substitute for a pre-execution policy boundary. |
| **MCP client/server dispatch** | The protocol defines tool discovery and tools/call; it does not define a predictive candidate generator. Parallel tool calls are possible but are not predictive prefetch. | A client-side wrapper can gate a marked call before sending tools/call; a server-side wrapper can gate before its local tool handler. | A client can avoid sending the request; a server can refuse to invoke its handler. These are distinct enforcement boundaries. | **Already covered in PrefetchGuard's MCP middleware. Do not duplicate it.** Keep the current explicit speculative-call marker and do not claim that MCP itself predicts or schedules prefetch. |

## Recommended generic integration pattern

If a real external predictor and product use case later justify an adapter, use one narrow contract across frameworks:

1. **External candidate ownership.** The predictor owns candidate generation and supplies an explicit speculative marker, a stable candidate ID, candidate type, bounded resource metadata, and provenance. Do not infer speculation from a tool name, model message, parallel call, retry, or framework plan.
2. **Pre-execution wrapper.** The framework adapter receives the marked candidate before the tool/retriever side effect. Ordinary calls bypass PrefetchGuard unchanged.
3. **Fail-closed decision.** Missing/malformed candidate metadata, evaluator timeout/failure, unknown policy result, or unavailable required context must not invoke the speculative delegate.
4. **Exactly-once allow path.** On allow, invoke the continuation once. Do not let a retry helper call it repeatedly under one decision. Use an idempotency key scoped to candidate and tenant; framework call IDs alone may change across retries.
5. **Independent mandatory work.** Denying one speculative branch must not suppress mandatory sibling graph nodes, tools, or workflow branches.
6. **Outcome after execution.** Record execution outcome separately from downstream usefulness. A returned result or cache hit is not proof that the application consumed it.
7. **Privacy-safe evidence.** Persist only allow-listed bounded metadata, candidate IDs, reason codes, timings, and outcome classifications. Never export raw prompts, tool arguments/results, document contents, embeddings, or credentials.

## Threats and failure modes

| Risk | Why the framework seam does not solve it | Required control before any adapter |
|---|---|---|
| Duplicate side effects | LangGraph explicitly permits multiple calls to the wrapper's execution callable for retry logic; agent frameworks can also retry or replay tool calls. | One decision per candidate, one continuation call on allow, idempotency/fencing at the side-effect boundary, and duplicate/replay tests. |
| Concurrent calls | LangGraph's ToolNode dispatches multiple calls concurrently; other frameworks can run agents/tools in parallel. | Thread-/coroutine-safe decision state, atomic candidate claim, tenant-scoped keys, and race tests. |
| Cancellation after execution starts | Cancellation cannot reliably undo an external API, write, payment, or database mutation already accepted by a tool. | Check cancellation before the continuation; use idempotent or compensatable tools; report unknown outcome when completion cannot be observed. |
| Hook ordering | Multiple hooks/middleware can transform or approve a call in different orders. | Register policy enforcement at the documented pre-execution boundary and test ordering with other middleware. |
| Marker spoofing | Tool metadata and MCP annotations may be untrusted, especially across remote servers. | Trust the candidate marker only from an authenticated/allow-listed predictor or host integration; validate every field. |
| Payload leakage | Framework hook contexts often expose raw arguments and results. | Redact before every sink; do not log or persist raw payloads by default. |
| Misclassified ordinary work | Normal planning, required tool use, parallel execution, and retries can resemble speculative activity. | Only explicit externally generated candidates are governed; mandatory calls remain outside the speculative branch. |
| Outcome overclaim | Framework completion events do not prove downstream consumption or avoided work. | Keep execution status, cache/resource outcome, and downstream usefulness as separate evidence fields. |

## Go / no-go and roadmap disposition

| Candidate | Decision | Rationale | Evidence needed before an implementation issue |
|---|---|---|---|
| LangGraph | **Feasible; defer implementation** | Strong documented wrapper immediately around tool execution, including sync/async forms. No native predictive producer. | Pin an exact release; synthetic graph with explicit candidate marker; deny/defer zero tool calls; allow exactly one; mandatory sibling node continues; parallel duplicate and cancellation tests. |
| CrewAI | **Feasible; defer implementation** | Versioned before-tool hooks can block and after-tool hooks can observe results. No native predictive producer. | Pin an exact release; prove hook scope/order; zero invocation on deny/defer; exactly-once allow; async, retry, and concurrent crew tests. |
| AutoGen | **Constrained; no generic adapter** | The primary-source example gates only messages routed to a custom ToolAgent. | First demonstrate that the intended supported application topology routes every governed tool call through the same handler; then test replay, drop/error semantics, cancellation, and duplicate delivery. |
| Semantic Kernel | **No new adapter recommended** | The project identifies Microsoft Agent Framework as its successor; a new integration against the predecessor risks duplicating effort. | Only revisit if a maintained product dependency explicitly requires Semantic Kernel and a supported release is pinned. |
| Microsoft Agent Framework | **Promising follow-up research candidate** | Current successor has documented pre-tool hooks and function middleware. | Create a separate issue only after product priority is established; pin a stable package version and test pre-approval/pre-execution ordering, short-circuit behavior, cancellation, and outcome attribution. |
| MCP | **Existing; no duplicate work** | PrefetchGuard already has an optional TypeScript middleware for explicitly marked speculative calls. MCP itself defines tool invocation, not prediction. | Continue the existing MCP adapter's own compatibility and conformance work; do not create a second framework wrapper. |

## Sources

Primary upstream documentation/source inspected:

- [LangGraph ToolNode source — wrapper contract and parallel execution](https://github.com/langchain-ai/langgraph/blob/main/libs/prebuilt/langgraph/prebuilt/tool_node.py) — current main snapshot, not an immutable version pin.
- [CrewAI v1.13.0 execution hooks](https://github.com/crewAIInc/crewAI/blob/main/docs/v1.13.0/en/learn/execution-hooks.mdx) — versioned upstream documentation; no local package test.
- [AutoGen intervention handler cookbook](https://microsoft.github.io/autogen/stable/user-guide/core-user-guide/cookbook/tool-use-with-intervention.html) and [ToolAgent API](https://microsoft.github.io/autogen/stable/reference/python/autogen_core.tool_agent.html) — proves the explicitly routed ToolAgent pattern only.
- [Semantic Kernel filters](https://learn.microsoft.com/semantic-kernel/concepts/enterprise-readiness/filters) and [Semantic Kernel Python project README](https://github.com/microsoft/semantic-kernel/blob/main/python/README.md) — documents filters and identifies Microsoft Agent Framework as successor.
- [Microsoft Agent Framework middleware](https://learn.microsoft.com/en-us/agent-framework/agents/middleware/) and [Agent Hooks](https://learn.microsoft.com/en-us/agent-framework/agents/agent-hooks) — current successor documentation; version 1.0 is a documentation statement, not a PrefetchGuard test.
- [MCP 2026-07-28 server tools specification](https://github.com/modelcontextprotocol/modelcontextprotocol/blob/main/docs/specification/2026-07-28/server/tools.mdx) — defines tools/list and tools/call; does not define predictive candidate generation.

## Limitations

This is a documentation/source assessment, not an installation, integration, benchmark, security audit, or adoption study. No framework-specific package version beyond the cited documentation versions was installed or tested. No external predictor, production tool, customer data, credential, or paid service was used. Reassess links and API stability before creating any adapter issue.
