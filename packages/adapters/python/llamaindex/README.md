# PrefetchGuard LlamaIndex Adapter

Optional adapter for explicitly marked speculative LlamaIndex retriever calls. It does not generate predictions and does not intercept ordinary query-engine retrieval.

## Install

Install the framework-neutral core and adapter:

```sh
python -m pip install -e packages/python/prefetchguard_core
python -m pip install -e packages/adapters/python/llamaindex
```

Install the tested LlamaIndex host API only when constructing a guarded retriever:

```sh
python -m pip install -e "packages/adapters/python/llamaindex[llamaindex]"
```

The first supported host version is exactly `llama-index-core==0.14.26` (Python 3.11+). Other versions are rejected until separately tested. Importing `prefetchguard_llamaindex` does not import LlamaIndex.

## Example

```python
from prefetchguard_llamaindex import LlamaIndexPrefetchAdapter

adapter = LlamaIndexPrefetchAdapter(
    underlying_prefetch_retriever,
    policy_evaluator,  # injected deterministic PrefetchGuard evaluator
    timeout_seconds=3,
    telemetry_timeout_seconds=0.1,
)

guarded_retriever = adapter.as_retriever(
    candidate_factory=lambda query: candidate_for_prefetch(query),
    policy_context_factory=lambda query: policy_context_for_prefetch(query),
)

# Use this wrapper only on the optional speculative branch.
nodes = guarded_retriever.retrieve(query_bundle)
```

For async pipelines, call `guarded_retriever.aretrieve(query_bundle)`. The wrapper delegates to the original retriever only after an Allow decision. Deny/Defer and evaluator failures do not call the underlying retriever.

## Governance and privacy

- Candidate and policy context are supplied by the caller. A normal LlamaIndex retrieval is not automatically considered speculative.
- Only calls routed through this wrapper are governed; direct retriever, query-engine, vector-store, and alternate pipeline paths are not intercepted.
- Deny/Defer emits a decision record and invokes the underlying retriever zero times.
- The adapter records metadata-only decision/outcome information. Do not put query text, node text, embeddings, metadata payloads, or customer data in candidate fields or sinks.
- A successful retrieval is a `hit` or `miss`, not proof that downstream consumers used the nodes. Supply an outcome classifier only when actual consumption is observable.
- Policy evaluation, retriever execution, and telemetry have separate time bounds. Telemetry failure does not change the already-made policy decision.

## Validation

```sh
python -m pip install -e packages/python/prefetchguard_core
python -m pip install -e "packages/adapters/python/llamaindex[test]"
python -m unittest discover -s packages/adapters/python/llamaindex/tests -v
```

Tests use synthetic retrievers and local records; no hosted LLM, embedding provider, or vector database is required.
