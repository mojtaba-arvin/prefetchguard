# PrefetchGuard

[![PyPI: prefetchguard-policy](https://img.shields.io/pypi/v/prefetchguard-policy)](https://pypi.org/project/prefetchguard-policy/)
[![Release](https://img.shields.io/github/v/release/mojtaba-arvin/prefetchguard)](https://github.com/mojtaba-arvin/prefetchguard/releases)
[![License: MIT](https://img.shields.io/github/license/mojtaba-arvin/prefetchguard)](LICENSE)

**PrefetchGuard is an open-source governance and observability layer for explicitly speculative prefetch operations in RAG, MCP, and LLM applications.** It evaluates caller-supplied candidates against deterministic policies, controls whether the speculative operation may execute, and records privacy-filtered decision, provenance, and outcome metadata.

It does **not** generate predictions, train or host models, replace your retriever or vector database, or govern mandatory work required to answer the current user request.

- **Current Python package release:** `1.1.2`
- **Decision/provenance contract:** `1.0.0`
- **License:** MIT
- **Python:** 3.10+
- **Primary product entry point:** framework-neutral Python SDK and policy evaluator; optional framework adapters and services

## How it works

The animation below walks through the candidate → policy decision → enforcement → evidence flow.

![PrefetchGuard — how it works](docs/assets/prefetchguard-how-it-works.gif)

*Animation source: `mojtaba-arvin/commands/netlify-exported/prefetchguard-gif/prefetchguard-how-it-works-1200x675-light.gif`.*

## What problem does it solve?

Predictive prefetching tries to prepare data or resources before an application explicitly needs them. A predictor might anticipate which document, retrieval query, tool result, or other resource an application is likely to need next.

That speculation can reduce latency, but it can also waste compute, memory, network bandwidth, and token budgets; access resources unnecessarily; or make system behavior difficult to explain and audit.

Without a shared control boundary, teams often implement scattered `if/else` checks, custom wrappers, ad-hoc logs, or cache-specific rules in each application. Those mechanisms are difficult to keep consistent across frameworks and do not necessarily prove that a denied speculative operation was prevented.

PrefetchGuard provides a reusable decision and evidence boundary:

1. An application or external predictor proposes an **explicitly marked optional candidate**.
2. PrefetchGuard evaluates the candidate metadata and runtime facts against a versioned policy.
3. The integration enforces the decision **before** the speculative side effect.
4. The system records the decision, policy provenance, and observed operation outcome using bounded metadata.

| Decision | Meaning | Required enforcement |
| --- | --- | --- |
| `allow` | The speculative operation satisfies policy. | Invoke the guarded operation once. |
| `deny` | The operation violates policy or is not permitted. | Do not invoke it. |
| `defer` | Required conditions are not currently satisfied. | Do not invoke it now. |

Missing or invalid facts, malformed policy, evaluator failures, and timeouts must fail closed for speculative work. Mandatory retrieval and other work required by the current user request must remain unaffected.

## Who uses it?

- **Backend and platform engineers** integrating predictive retrieval or tool prefetch into RAG and agent applications.
- **SRE and operations engineers** examining decision rates, outcomes, resource impact, and failure behavior.
- **Security and governance teams** reviewing why speculative operations were allowed, denied, or deferred.
- **Framework and integration developers** adding a consistent pre-execution policy boundary to retrieval and tool pipelines.

## Where does the candidate come from?

**The candidate producer is not PrefetchGuard.** It is the application-specific predictor or business logic that already knows how to propose an optional future operation. For example, a recommendation/routing model, a query-intent predictor, or application code may propose that a particular document or resource should be fetched speculatively.

The producer must pass an explicit speculative marker, stable candidate ID, candidate type, bounded resource metadata, and provenance to the integration. Do not treat an ordinary model-generated tool call, parallel call, retry, workflow plan, or normal user-request retrieval as predictive prefetch.

**Do we ship an external trained predictor? No.** PrefetchGuard remains the governance and enforcement layer; it does not train or host a prediction model. The repository now includes a runnable end-to-end integration with a concrete, deterministic application-owned candidate producer: a transition-table producer generates a next-resource candidate, PrefetchGuard evaluates it before speculative retrieval, and the example attaches the observed outcome and measures whether the prefetch was later used.

Run the complete [candidate producer to usefulness example](docs/integrations/candidate-producer-end-to-end.md). It covers allow/hit, allow/unused, and deny-with-primary-retrieval-continuity with automated tests. Replace the example producer with an application's existing predictor or business logic when integrating a real production signal source.

Vincio remains documented as a technically interesting external candidate, not as a shipped or deployed PrefetchGuard connector. The example above is a real, executable integration seam, but it is not a production deployment or a claim of integration with Vincio.

## Integrations and what is actually supported

| Ecosystem | PrefetchGuard integration | What it governs | Evidence boundary |
| --- | --- | --- | --- |
| LangChain (Python) | Optional adapter | Explicitly guarded retriever calls | Adapter tests; see its compatibility notes. |
| LlamaIndex (Python) | Optional adapter | Explicit speculative retriever wrapper | Tested against `llama-index-core==0.14.26`; no broader version claim. |
| Haystack (Python) | Optional component | Explicitly wired speculative pipeline branch | Tested against `haystack-ai==3.6.0`; not a global interceptor. |
| Langflow | Trusted server-installed component and self-hosted Docker image | Retrieval paths explicitly wired through PrefetchGuard Retriever | Synthetic Docker/API acceptance for the pinned image and flow; not every flow or independent deployment. |
| MCP (TypeScript) | Optional middleware | Tool calls explicitly marked speculative | Middleware tests; ordinary MCP calls are not automatically classified as prefetch. |
| Python / TypeScript | Framework-neutral SDKs | Decision, policy, provenance, and outcome contracts | Package and contract tests. |

An adapter is an enforcement seam, not a predictor. Each integration protects only the operations deliberately routed through it. Direct vector-store calls, alternate retrievers, arbitrary custom code, and other bypass paths are not intercepted automatically.

Start with the [compatibility matrix](docs/compatibility.md) and the [integration strategy](docs/integrations/ecosystem-integration-strategy.md).

## Install from PyPI

The Python packages are published on PyPI. You do not need to clone this repository to use the framework-neutral core and policy evaluator.

**Install the core SDK and policy evaluator (recommended starting point):**

```bash
python -m pip install "prefetchguard-policy[core]==1.1.2"
```

This installs `prefetchguard-policy` and its `core` extra, which brings in the matching `prefetchguard-core` dependency.

Or install both packages explicitly:

```bash
python -m pip install "prefetchguard-core==1.1.2" "prefetchguard-policy==1.1.2"
```

Package pages:

- [prefetchguard-core on PyPI](https://pypi.org/project/prefetchguard-core/)
- [prefetchguard-policy on PyPI](https://pypi.org/project/prefetchguard-policy/)
- [Release v1.1.2 and release notes](https://github.com/mojtaba-arvin/prefetchguard/releases/tag/v1.1.2)

The framework adapters have their own optional dependencies and installation instructions; follow the relevant adapter guide rather than assuming that installing the core also installs every framework.

### Minimal policy-evaluation example

The application supplies the candidate and runtime facts. The example below illustrates policy evaluation; it does not create a prediction or execute a retriever.

```python
from prefetchguard_policy import EvaluationContext, evaluate_policy, parse_policy

policy = parse_policy("""
schemaVersion: "1.0.0"
policyId: example
version: "1"
defaultAction: deny
rules:
  - id: allow-public-prefetch
    priority: 10
    enabled: true
    when:
      minConfidence: 0.8
      resourceCategories: [public_catalog]
    then:
      result: allow
      reasonCode: policy_allow
""")

result = evaluate_policy(
    policy,
    EvaluationContext(
        confidence=0.93,
        resource_category="public_catalog",
        data_saver_mode=False,
    ),
)

decision, policy_context = result.to_core_types()
print(decision.result, decision.reason_code)
```

For complete candidate records, provenance, outcomes, and adapter wiring, see [Getting started](docs/getting-started.md).

## Hugging Face dataset

[![Hugging Face dataset](https://img.shields.io/badge/%F0%9F%A4%97%20Hugging%20Face-Dataset-yellow)](https://huggingface.co/datasets/mojtaba-arvin/prefetchguard-synthetic-erp-prefetch-workload)

PrefetchGuard publishes a companion **synthetic ERP-style workload dataset** on the Hugging Face Hub:

**[mojtaba-arvin/prefetchguard-synthetic-erp-prefetch-workload](https://huggingface.co/datasets/mojtaba-arvin/prefetchguard-synthetic-erp-prefetch-workload)**

It contains nine schema-validated synthetic records covering allow/hit, deny conditions, cache miss, unused prefetch, stale candidate, cancellation, and adapter failure. It is intended for reproducible examples and test/evaluation workflows.

It is **not** a model, model checkpoint, predictor, production ERP export, or measured performance benchmark. The records do not demonstrate real-world prediction accuracy or production savings. Pin a full Hugging Face Hub commit SHA when reproducibility matters.

Load it with the Hugging Face `datasets` library:

```python
from datasets import load_dataset

dataset = load_dataset(
    "mojtaba-arvin/prefetchguard-synthetic-erp-prefetch-workload"
)
print(dataset["train"][0])
```

Dataset versioning, schema evolution, data quality, and publication governance are documented in [Hugging Face dataset engineering](docs/huggingface-dataset-engineering/versioning.md).

## Optional services

The core SDK and policy evaluator can be used without deploying a central service. The repository also includes optional components:

- **Collector API:** authenticated ingestion and query of decision/outcome metadata.
- **Read-only dashboard:** visualization of collected metadata.
- **Audit and export tooling:** inspect and export privacy-filtered evidence.

These services are not prerequisites for local policy evaluation or adapter use. Review [operations and deployment](docs/operations.md) before exposing any service; configure authentication, TLS, secrets, retention, backups, and network boundaries for your environment.

## Documentation

### Adoption and integrations

- [Getting started](docs/getting-started.md) — install, create records, evaluate policy, and choose an integration.
- [Candidate producer to usefulness](docs/integrations/candidate-producer-end-to-end.md) — runnable producer, policy gate, speculative and primary retrieval, outcomes, and usefulness measurement.
- [Product boundaries](docs/product/product-boundaries.md) — intended users, capabilities, and non-goals.
- [Compatibility matrix](docs/compatibility.md) — tested dependency and host versions.
- [Integration strategy](docs/integrations/ecosystem-integration-strategy.md) — supported integration boundaries and ecosystem decisions.
- [LangChain adapter](packages/adapters/python/langchain/README.md)
- [LlamaIndex adapter](packages/adapters/python/llamaindex/README.md)
- [Haystack adapter](packages/adapters/python/haystack/README.md)
- [Langflow integration](packages/adapters/python/langflow/README.md)
- [Self-hosted Langflow Docker image](deploy/langflow/README.md)
- [MCP TypeScript middleware](packages/adapters/typescript/mcp/README.md)

### Operations, security, and engineering

- [Operations and deployment](docs/operations.md)
- [Troubleshooting](docs/troubleshooting.md)
- [Security policy](SECURITY.md)
- [Threat model](docs/security/threat-model.md)
- [Data classification and privacy](docs/privacy/data-classification.md)
- [Architecture RFC](docs/architecture/architecture-rfc.md)
- [Architecture decisions](docs/architecture/architecture-decisions.md)
- [Collector API](services/collector/README.md)
- [Read-only dashboard](apps/dashboard/README.md)

## Development quickstart

Requirements: Python 3.10+, Node.js 22+, and npm.

```bash
python -m pip install -r requirements-dev.txt build
make check
sh scripts/install-agent-hooks.sh
sh scripts/install-commit-msg-hook.sh
```

`make check` runs lint/format checks, Python tests, local Markdown-link validation, the Python core package build, and the TypeScript core compilation. Dedicated GitHub Actions workflows are authoritative for schema, adapter, collector, and integration-specific tests. Local hooks provide early feedback; GitHub Actions and repository protection are authoritative.

## Repository layout

- `schemas/`: versioned language-neutral contracts and synthetic fixtures.
- `packages/python/` and `packages/typescript/`: framework-neutral SDKs.
- `packages/adapters/`: optional framework integrations.
- `services/collector/` and `apps/dashboard/`: optional service and UI.
- `benchmarks/` and `examples/`: reproducible workloads and synthetic walkthroughs.
- `datasets/huggingface/`: dataset version and publication metadata.
- `docs/`: product, integration, architecture, security, privacy, and operations guidance.

The repository is distributed under the MIT License; see [LICENSE](LICENSE).

## Contributing

Read [CONTRIBUTING.md](CONTRIBUTING.md) and [AGENTS.md](AGENTS.md) before making changes. Also follow the [parallel development policy](docs/engineering/parallel-development.md), [evidence integrity](docs/engineering/evidence-integrity.md), [commit message policy](docs/commit-message-policy.md), and [branch naming policy](docs/governance/branch-naming.md).
