# PrefetchGuard Haystack adapter

Optional, explicitly wired PrefetchGuard governance for speculative Haystack retriever calls.

## Compatibility

- Tested target: `haystack-ai==3.6.0`
- Python: `>=3.11`
- The adapter rejects other Haystack versions. A wider range is not claimed.
- The package has no mandatory Haystack dependency. Install the optional extra to create a component.

```bash
python -m pip install "prefetchguard-haystack[haystack]"
```

## Usage

The adapter wraps a caller-supplied Haystack component. It does not monkey-patch a Pipeline, intercept all retrievers, or infer speculative intent from a query.

```python
from haystack import Document, Pipeline
from haystack.components.retrievers.in_memory import InMemoryBM25Retriever
from haystack.document_stores.in_memory import InMemoryDocumentStore

from prefetchguard_core.decision import Candidate, Decision, PolicyContext
from prefetchguard_haystack import HaystackPrefetchAdapter

store = InMemoryDocumentStore()
store.write_documents([Document(content="PrefetchGuard keeps speculative retrieval policy-controlled.")])
retriever = InMemoryBM25Retriever(document_store=store)

candidate = Candidate(
    candidate_id="speculative-doc-1",
    predictor_name="application-prefetcher",
    predictor_version="1.0.0",
    resource_category="rag_document_reference",
    confidence=0.91,
)
policy_context = PolicyContext(
    policy_id="rag-policy",
    version="1",
    sha256="a" * 64,
)

adapter = HaystackPrefetchAdapter(
    retriever,
    policy_evaluator=lambda _candidate, _context: Decision(
        "allow", "policy_allowed", ("rule-safe",)
    ),
)
guarded_retriever = adapter.as_component()

pipeline = Pipeline()
pipeline.add_component("speculative_retriever", guarded_retriever)

result = pipeline.run(
    {
        "speculative_retriever": {
            "candidate": candidate,
            "policy_context": policy_context,
            "retriever_inputs": {"query": "private query"},
        }
    }
)

if result["speculative_retriever"]["allowed"]:
    documents = result["speculative_retriever"]["documents"]
```

The `retriever_inputs` mapping is passed to the delegated component's `run()` method and is not copied into PrefetchGuard decision records. A deny/defer or policy-evaluation failure returns `allowed=False`, an empty `documents` list, and `outcome_status="not_executed"`; the delegate is not called. Connect only the optional speculative branch through this component. Keep mandatory retrieval branches separate.

## Sync, async, and cancellation

- `Pipeline.run()` invokes the component's synchronous `run()` method.
- `Pipeline.run_async()` invokes the component's `run_async()` method. The adapter prefers a delegate's `run_async()`; if absent, it uses `asyncio.to_thread(delegate.run, ...)`, matching Haystack's sync-component fallback.
- Cancellation of a native async delegate is propagated and recorded as `cancelled`.
- Cancelling an async pipeline while a sync-only delegate is executing in `asyncio.to_thread` does **not** stop the underlying worker thread. The adapter records cancellation and propagates it to the caller, but the delegate may continue. Do not use this fallback when hard interruption of a side effect is required.
- Policy evaluation is single-flight per adapter instance: a concurrent call while an evaluator is active fails closed rather than queueing another speculative retrieval. A timed-out synchronous evaluator may continue in its daemon worker; while it remains active, subsequent evaluations fail closed as busy.

## Outcomes and privacy

Allowed retrieval records distinguish `hit`, `miss`, `failed`, and `unknown`. A returned document is not evidence that a downstream component consumed it or that the prefetch was useful. Supply an explicit outcome classifier only when the application has a trustworthy signal.

Decision records contain the shared core candidate, policy, decision, adapter action, and coarse outcome. They do not contain the query, document text, embeddings, retriever input mapping, or raw retriever output. The `on_record` callback receives only the metadata-only core record.

## Runtime limitations

The component returned by `as_component()` closes over a live retriever and policy evaluator. It is runtime-only and is not a serializable standalone Pipeline component. Construct it in application code when building the pipeline.

The adapter governs only the component instance returned by `as_component()`. It does not globally intercept other components, mandatory retrieval paths, document stores, or pipelines.

## Validation

The exact optional dependency pin is tested by this repository's `haystack-adapter` CI job. The job runs Ruff, the sync/async contract suite, and a wheel build. No package release is implied by the CI build.
