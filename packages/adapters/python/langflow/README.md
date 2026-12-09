# PrefetchGuard Langflow Integration

This is an optional Langflow host integration. It adds a trusted server-side component that owns the actual retriever call and evaluates a local PrefetchGuard policy immediately before retrieval.

It is not a global Langflow middleware and does not intercept other components, direct vector-store calls, custom code, or alternate retrieval paths. Every retrieval path that needs governance must be wired through this component and separately reviewed.

## Install the packages

Install the framework-neutral core, policy evaluator, and LangChain adapter into the Langflow host environment, then install this optional package:

```sh
python -m pip install -e packages/python/prefetchguard_core
python -m pip install -e packages/python/prefetchguard_policy
python -m pip install -e packages/adapters/python/langchain
python -m pip install -e "packages/adapters/python/langflow[langflow]"
```

The `prefetchguard_langflow` package can be imported without Langflow installed. Only `component.py`, loaded by the Langflow host, imports the Langflow component API.

## Trusted server-side registration

Copy the package's trusted loader shim into a server-owned category directory in the Langflow image:

```sh
mkdir -p /app/prefetchguard_components/prefetchguard
cp "$(python -c 'import pathlib, prefetchguard_langflow; print(pathlib.Path(prefetchguard_langflow.__file__).with_name("langflow_component.py"))')" \\
  /app/prefetchguard_components/prefetchguard/prefetchguard_retriever.py
```

The shim imports the reviewed component from the installed package; do not copy flow-authored source. The deployment image should set:

```sh
LANGFLOW_COMPONENTS_PATH=/app/prefetchguard_components
```

The file should import `PrefetchGuardRetrieverComponent` from this package and expose that class to Langflow's component loader. The exact loader behavior must be validated against the pinned Langflow host image before claiming compatibility.

Keep arbitrary flow-stored custom code disabled and retain administrator-only custom component authoring. Do not enable public custom components or execute untrusted flow exports. A server-installed reviewed component is the only supported registration path for this integration.

## Component contract

Connect the actual retriever handle and supply:

- the query passed to the retriever;
- a canonical PrefetchGuard YAML policy;
- candidate confidence and resource category;
- a bounded policy-evaluation timeout.

The component uses Langflow's asynchronous output method and the retriever's native ainvoke interface. It evaluates the policy locally using the canonical policy evaluator, then invokes the connected retriever itself through the existing guarded LangChain adapter. A visual predecessor node cannot authorize or bypass the invocation. The retriever timeout is enforced by the adapter, and Langflow task cancellation is propagated to the in-flight async retriever call.

| Condition | Retriever invocation count |
|---|---:|
| Allow | Exactly 1 |
| Deny | 0 |
| Defer | 0 |
| Invalid policy / malformed decision | 0 |
| Evaluator exception or timeout | 0 |
| Missing retriever | 0 |

Retriever exceptions are propagated after the single allowed invocation. Timeout and cancellation are propagated; they do not trigger a retry. A retriever that does not implement ainvoke is rejected before retrieval.

## Synthetic policy example

```yaml
schemaVersion: "1.0.0"
policyId: langflow-example
version: "1"
defaultAction: deny
rules:
  - id: allow-public-rag
    priority: 10
    enabled: true
    when:
      minConfidence: 0.8
      resourceCategories: [rag_document_reference]
    then:
      result: allow
      reasonCode: safe_prefetch
```

## Privacy and evidence

- The component does not log query text, document content, embeddings, metadata, credentials, or retriever results.
- Returned documents are passed to Langflow as output data because they are the retrieval result; downstream flow nodes remain responsible for their own data handling.
- Unit tests use synthetic values and an independent retriever invocation counter.
- Passing package tests proves only this adapter's synthetic contract. A real pinned Langflow container flow/API test is tracked separately in [#330](https://github.com/mojtaba-arvin/prefetchguard/issues/330).
- Live deployment qualification remains separate under [#193](https://github.com/mojtaba-arvin/prefetchguard/issues/193), after operator opt-in [#130](https://github.com/mojtaba-arvin/prefetchguard/issues/130) and authorized environment inventory [#131](https://github.com/mojtaba-arvin/prefetchguard/issues/131).

## Tests

```sh
python -m pip install -e packages/python/prefetchguard_core
python -m pip install -e packages/python/prefetchguard_policy
python -m pip install -e packages/adapters/python/langchain
python -m pip install -e packages/adapters/python/langflow
python -m unittest discover -s packages/adapters/python/langflow/tests -v
```
