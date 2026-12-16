# PrefetchGuard Langflow Integration

This is an optional Langflow host integration. It adds a trusted server-side component that owns the actual retriever call and evaluates a local PrefetchGuard policy immediately before retrieval. For a reproducible self-hosted image, use the [Langflow deployment guide](../../../../deploy/langflow/README.md).

It is not a global Langflow middleware and does not intercept other components, direct vector-store calls, custom code, or alternate retrieval paths. Every retrieval path that needs governance must be wired through this component and separately reviewed.

## Development install from a source checkout

Install the framework-neutral core, policy evaluator, and LangChain adapter into the Langflow host environment, then install this optional package:

```sh
python -m pip install -e packages/python/prefetchguard_core
python -m pip install -e packages/python/prefetchguard_policy
python -m pip install -e packages/adapters/python/langchain
python -m pip install -e "packages/adapters/python/langflow[langflow]"
```

The `prefetchguard_langflow` package can be imported without Langflow installed. Only `component.py`, loaded by the Langflow host, imports the Langflow component API.

## Development-only trusted server-side registration

Copy the package's trusted loader shim into a server-owned category directory in the Langflow image:

```sh
mkdir -p /app/prefetchguard_components/prefetchguard
cp "$(python -c 'import pathlib, prefetchguard_langflow; print(pathlib.Path(prefetchguard_langflow.__file__).with_name("langflow_component.py"))')" \
  /app/prefetchguard_components/prefetchguard/prefetchguard_retriever.py
```

The shim imports the reviewed component from the installed package; do not copy flow-authored source. The deployment image should set:

```sh
LANGFLOW_COMPONENTS_PATH=/app/prefetchguard_components
```

The shim subclasses the installed package component so Langflow resolves the trusted class from the server-owned loader module. The current repository-owned Docker/API qualification uses Langflow 1.14.0, pinned to base-image index digest `sha256:d61d923ad1bc8b6f785f228b14220ff40ade9236e5b64bbf840efe9fd2edc1db`; the exact-head acceptance passed in [PR #450](https://github.com/mojtaba-arvin/prefetchguard/pull/450) ([run #49317880622](https://github.com/mojtaba-arvin/prefetchguard/actions/runs/49317880622)). The earlier Langflow 1.13.2 loader-path qualification in [PR #334](https://github.com/mojtaba-arvin/prefetchguard/pull/334) is historical evidence, not the current pinned host. Other releases and image digests require their own pinned integration run.

Keep arbitrary flow-stored custom code disabled and retain administrator-only custom component authoring. Do not enable public custom components or execute untrusted flow exports. A server-installed reviewed component is the only supported registration path for this integration. The tested host security settings are:

```sh
LANGFLOW_ALLOW_CUSTOM_COMPONENTS=false
LANGFLOW_CUSTOM_COMPONENT_ADMIN_ONLY=true
LANGFLOW_ALLOW_PUBLIC_CUSTOM_COMPONENTS=false
LANGFLOW_TWEAKS_POLICY=off
```

`LANGFLOW_TWEAKS_POLICY=off` rejects caller-supplied component tweaks, so policy YAML, confidence, resource category, and timeout settings remain server-owned. For dynamic user queries, wire a trusted input node into the component; do not expose guard settings as API tweaks.

## Component contract

Connect the actual retriever handle and supply:

- the query passed to the retriever;
- a canonical PrefetchGuard YAML policy;
- candidate confidence and resource category;
- a bounded policy-evaluation timeout.

The component uses Langflow's asynchronous output method and the retriever's native ainvoke interface. It evaluates the policy locally using the canonical policy evaluator, then invokes the connected retriever itself through the existing guarded LangChain adapter. A visual predecessor node cannot authorize or bypass the invocation. The retriever timeout is enforced by the adapter, and Langflow task cancellation propagates through the in-flight async call. The pinned Langflow 1.14.0 host acceptance exercises this through Workflow API background mode and `POST /api/v2/workflows/stop`, asserting that the in-flight synthetic async retriever receives `asyncio.CancelledError`. This evidence applies only to the pinned host image and tested flow topology.

| Condition | Retriever invocation count |
|---|---:|
| Allow | Exactly 1 |
| Deny | 0 |
| Defer | 0 |
| Invalid policy / malformed decision | 0 |
| Evaluator exception or timeout | 0 |
| Missing retriever | 0 |

Retriever exceptions are propagated after the single allowed invocation. Timeout and cancellation propagate; they do not trigger a retry. A retriever that does not implement ainvoke is rejected before retrieval. The pinned host test also proves that an API attempt to replace a deny policy with an allow policy is refused with HTTP 422 `TWEAKS_REFUSED` and zero retriever invocations.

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
- The current pinned Langflow 1.14.0 Docker/API integration is implemented and merged in [#450](https://github.com/mojtaba-arvin/prefetchguard/pull/450) (exact-head run [#49317880622](https://github.com/mojtaba-arvin/prefetchguard/actions/runs/49317880622)). It validates the exact server-installed component path, authenticated API flow execution, guarded invocation matrix, tweak refusal, and bypass sentinel for the tested synthetic flow only. It does not prove all retrieval paths in arbitrary flows, every Langflow release, an independent operator deployment, or production readiness. The earlier 1.13.2 qualification is retained in [#334](https://github.com/mojtaba-arvin/prefetchguard/pull/334) as historical evidence.
- This synthetic repository-owned acceptance is sufficient for OSS engineering validation and does not require an external operator or live pilot. A separately requested external deployment is outside OSS delivery scope and requires authorization from that environment's owner; it is not a product or release gate.

## Tests

```sh
python -m pip install -e packages/python/prefetchguard_core
python -m pip install -e packages/python/prefetchguard_policy
python -m pip install -e packages/adapters/python/langchain
python -m pip install -e packages/adapters/python/langflow
python -m unittest discover -s packages/adapters/python/langflow/tests -v
```
