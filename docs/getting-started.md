# Getting started

PrefetchGuard is a governance and observability layer around speculative prefetch candidates. It records a caller-supplied candidate, policy context and decision. The core SDK does **not** predict candidates, evaluate policy, execute retrieval/tool calls, or send telemetry.

## Install the framework-neutral Python SDK

From the repository root:

```sh
python -m pip install -e packages/python/prefetchguard_core
```

Create a validated decision record:

```python
from prefetchguard_core.decision import (
    Candidate,
    Decision,
    PolicyContext,
    create_decision_record,
)

candidate = Candidate(
    candidate_id="candidate-42",
    predictor_name="catalog-prefetcher",
    predictor_version="1.0.0",
    resource_category="public_catalog",
    confidence=0.93,
)
policy_context = PolicyContext(
    policy_id="default",
    version="1",
    sha256="a" * 64,  # illustrative digest; use the actual canonical policy hash
)
decision = Decision(result="allow", reason_code="policy_allow")

record = create_decision_record(
    candidate,
    policy_context,
    decision,
    trace_id="trace-42",
)
print(record.to_dict())
```

The example is illustrative: replace identifiers, policy version and digest with values from the application and its actual policy evaluator. Do not copy prompts, documents, embeddings, tool arguments, headers or customer payloads into candidate metadata.

Attach an outcome only after it has actually been observed. An `allow` decision is not evidence that a prefetch happened or was useful. See the [decision record contract](../schemas/decision/decision-record.schema.json).

## Evaluate policy separately

Install the deterministic policy package:

```sh
python -m pip install -e packages/python/prefetchguard_policy
```

The evaluator accepts policy text and runtime facts explicitly. It has no network, filesystem, plugin or environment-variable side effects:

```python
from prefetchguard_policy import EvaluationContext, evaluate_policy, parse_policy

policy = parse_policy(policy_text)
result = evaluate_policy(
    policy,
    EvaluationContext(
        confidence=0.93,
        resource_category="public_catalog",
        data_saver_mode=False,
    ),
)
decision, policy_context = result.to_core_types()
```

The policy evaluator applies global deny rules before ascending-priority first-match rules. Missing facts do not silently become zero, false, fresh or within budget. Read the [policy package guide](../packages/python/prefetchguard_policy/README.md) for the full contract and failure behavior.

## TypeScript SDK

The framework-neutral TypeScript SDK is under `packages/typescript/prefetchguard-core`. It has no runtime dependencies. From that directory:

```sh
npm ci
npm test
```

See the [TypeScript SDK guide](../packages/typescript/prefetchguard-core/README.md) and shared decision schema. Inject an ID provider on runtimes without Web Crypto `crypto.randomUUID()`.

## Choose an integration

- [LangChain Python adapter](../packages/adapters/python/langchain/README.md): policy-gated retriever callbacks with sync/async support.
- [MCP TypeScript middleware](../packages/adapters/typescript/mcp/README.md): explicitly marked speculative tool calls, timeouts, cancellation and idempotency controls.
- [Collector API](../services/collector/README.md): optional authenticated metadata ingestion and query service.
- [Read-only dashboard](../apps/dashboard/README.md): optional UI for collector decision metadata.

Adapters inject the policy evaluator and application callbacks; they do not replace the application's retrieval, tool transport or policy authoring responsibilities.

## Development and validation

```sh
python -m pip install -r requirements-dev.txt build
make check
```

Dedicated GitHub Actions workflows are authoritative for schema, adapter, collector and integration-specific tests. Synthetic fixtures are not production observations.

## Privacy and production boundaries

- Store only opaque IDs, stable reason codes, bounded categories and approved cost metadata.
- Do not export raw prompts, documents, embeddings, tool arguments, headers or customer payloads.
- Deny/defer decisions must prevent speculative execution in the integration layer.
- Configure authentication, TLS, secret storage, backups, retention and egress policy before exposing optional services.
- The OSS project does not claim regulatory certification, compliance, enterprise SLA, SAP/Oracle adapters or model prediction.
