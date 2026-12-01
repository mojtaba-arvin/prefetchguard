# PrefetchGuard LangChain Adapter

Optional adapter boundary for governing RAG document/chunk/embedding prefetch candidates. It does not implement retrieval, embedding or vector storage.

## Install

Install the shared core and adapter:

```sh
python -m pip install -e packages/python/prefetchguard_core
python -m pip install -e packages/adapters/python/langchain
```

Install LangChain integration only when using `as_runnable`:

```sh
python -m pip install -e "packages/adapters/python/langchain[langchain]"
```

Importing `prefetchguard_langchain` does not import LangChain. The framework-neutral `invoke` and `ainvoke` methods can be tested with fake retrievers and callbacks.

## Example

```python
from prefetchguard_langchain import LangChainPrefetchAdapter, ResourceReference

adapter = LangChainPrefetchAdapter(
    retriever,
    policy_evaluator,  # injected deterministic evaluator
    timeout_seconds=3,
    telemetry_timeout_seconds=0.1,
    on_record=decision_record_sink,
    on_resource_references=provenance_reference_sink,
)

documents = adapter.invoke(
    candidate,
    policy_context,
    lambda: retriever.invoke(query),
    resource_references=[
        ResourceReference("opaque-doc-123", "document"),
        ResourceReference("opaque-chunk-456", "chunk"),
    ],
)
```

For LangChain's Runnable API, use `as_runnable(candidate_factory=..., policy_context_factory=...)`. The adapter lazily imports `langchain_core.runnables.RunnableLambda` only when this method is called.

## Compatibility matrix

| LangChain Core | Status |
|---|---|
| 0.3.x | Supported |
| 1.x | Supported |
| Below 0.3 | Rejected |
| 2.x and later | Rejected until explicitly tested |

The supported range is `langchain-core>=0.3,<2`. Unsupported installed versions fail with `UnsupportedLangChainVersion`.

## Governance and privacy

- The policy evaluator runs before the retriever callback. Deny/defer emits a decision record and never invokes the callback.
- Candidate and policy context use the shared Python core types.
- Document, chunk and embedding references are opaque identifiers with `redacted=true`; no page content, query text, embedding vector or document metadata is copied.
- The adapter emits the shared `DecisionRecord`, including adapter action, outcome status and measured callback latency.
- Non-empty sequences are `hit`, empty sequences are `miss`, and unclassifiable results are `unknown`. Supply an outcome classifier to report `unused` when downstream consumption is observable.
- Async callbacks support timeout and cancellation outcomes. Sync callbacks are available for local/test integrations.
- Record and resource-reference callbacks are isolated from retriever results.

## Telemetry isolation

Decision/provenance callbacks are best-effort and must not hold the governed retrieval path indefinitely. The default telemetry wait bound is 100 ms and can be changed with `telemetry_timeout_seconds`. Sync `invoke` dispatches callbacks on one daemon worker thread per adapter instance; it waits only up to the configured bound. Async `ainvoke` dispatches one telemetry task and waits up to the same bound without cancelling a sink that may still complete. There is no internal queue: if a prior callback is still running, the next record is dropped rather than growing memory or creating more workers.

Inspect `telemetry_dropped_count`, `telemetry_failed_count`, and `telemetry_timed_out_count` to detect loss. A timed-out callback may complete later; telemetry delivery is not durable or guaranteed. Sync callbacks execute on a worker thread and must be thread-safe. Keep callbacks lightweight and prefer enqueueing into an application-owned bounded exporter.

Telemetry failure or saturation never changes the already-made allow/deny decision or the retriever result.

## Tests

```sh
python -m pip install -e packages/python/prefetchguard_core
python -m pip install -e packages/adapters/python/langchain
python -m unittest discover -s packages/adapters/python/langchain/tests -v
```

Tests use fake retrievers and no paid services, vector databases or live LangChain servers.


## Policy evaluator isolation

The injected policy evaluator is part of the pre-execution safety boundary and is bounded separately from retriever execution and telemetry. `policy_timeout_seconds` defaults to 1 second and must be positive and finite. Synchronous evaluators run on one daemon worker per adapter instance; if one times out, later calls fail closed while that worker remains active, preventing unbounded worker growth. Async evaluators are given the same deadline; after a timeout the outstanding task retains the single evaluator slot until it settles. A timeout, exception, invalid result, or saturated evaluator never invokes the retriever callback. Inspect `policy_timed_out_count`, `policy_failed_count`, and `policy_saturated_count`. Prefer a local deterministic evaluator; do not perform network calls in the policy callback.
