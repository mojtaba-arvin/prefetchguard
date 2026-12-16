# Langflow Docker API acceptance

This suite builds the repository's deployment image from `deploy/langflow/Dockerfile`, then derives a CI-only test image by adding the synthetic retriever and bypass-probe modules. The deployment image itself contains only the trusted PrefetchGuard component.

The deployment Dockerfile uses the immutable Langflow 1.14.0 base-image digest:

`langflowai/langflow:base-1.14.0@sha256:d61d923ad1bc8b6f785f228b14220ff40ade9236e5b64bbf840efe9fd2edc1db`.

CI builds the four local PrefetchGuard wheels before Docker build. The Docker image installs from this local wheelhouse without package-registry access. It does not install model-provider extensions, use vendor API keys, or call external LLM/vector services. The container binds only to loopback and uses a generated CI superuser password, secret key, and database-backed API key.

The test overlay loads the reviewed PrefetchGuard component plus separate CI-only synthetic retriever and bypass-probe modules from the server-owned `LANGFLOW_COMPONENTS_PATH`. The deployment image keeps `LANGFLOW_ALLOW_CUSTOM_COMPONENTS=false`, `LANGFLOW_CUSTOM_COMPONENT_ADMIN_ONLY=true`, `LANGFLOW_ALLOW_PUBLIC_CUSTOM_COMPONENTS=false`, and `LANGFLOW_TWEAKS_POLICY=off`. The API registry must show all three server-installed components under those restrictions.

The flow is created and executed through Langflow's authenticated API. A separate file-backed counter is incremented only inside the synthetic LangChain retriever. The suite asserts:

| Scenario | Expected retriever invocations |
|---|---:|
| Allow | 1 |
| Deny | 0 |
| Defer | 0 |
| Policy evaluator timeout | 0 |
| Malformed policy decision | 0 |
| Policy evaluator exception | 0 |
| Retriever exception after Allow | 1 |
| Attempted policy override through API tweaks | 0 (HTTP 422 refused) |
| Deliberately unguarded bypass control | 1 (counter must detect the bypass) |
| Host-triggered cancellation through Workflow API background stop | 1 invocation; 1 observed cancellation signal; terminal job status `cancelled` |

The bypass control is intentionally unguarded and exists only to prove that the independent counter detects a direct retrieval path. It is not connected to the guarded flow and is not included in the deployment image.

The cancellation case uses Langflow 1.14.0 Workflow API background mode and stops the exact returned job ID through `/api/v2/workflows/stop`. Its CI-only retriever waits asynchronously, records invocation before waiting, and records receipt of `asyncio.CancelledError`. The test requires the job to reach `cancelled` and the retriever to observe cancellation within a bounded deadline. The Workflow API is explicitly enabled in the test container; this does not change the deployment image defaults.

The test summary contains only the image reference/digest, adapter revision, scenario names, HTTP status classes, invocation counts, and pass/fail results. It never stores request/response bodies, query text, document content, API keys, passwords, embeddings, or server logs. The synthetic document is not real user data.

This is synthetic host/API evidence only. It validates the pinned image and the exact tested flow topology, including host-triggered cancellation. It does not qualify a live Langflow deployment, establish global interception of every flow path, or claim compatibility with other Langflow versions.
