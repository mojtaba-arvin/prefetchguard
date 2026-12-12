# prefetchguard

Governance and observability layer for predictive prefetching across RAG, MCP, and LLM pipelines. Policy-driven, provenance-tracked, MIT-licensed.

## Contributing

Read [CONTRIBUTING.md](CONTRIBUTING.md) and [AGENTS.md](AGENTS.md) before making changes.

- [Product boundaries](docs/product/product-boundaries.md)
- [Compatibility matrix](docs/compatibility.md)
- [Security policy](SECURITY.md)
- [Architecture RFC](docs/architecture/architecture-rfc.md)
- [Architecture decisions](docs/architecture/architecture-decisions.md)
- [Threat model](docs/security/threat-model.md)
- [Data classification and privacy](docs/privacy/data-classification.md)
- [Security implementation checklist](docs/security/security-checklist.md)
- [Parallel development policy](docs/engineering/parallel-development.md)
- [Evidence integrity](docs/engineering/evidence-integrity.md)
- [Commit message policy](docs/commit-message-policy.md)
- [Branch naming policy](docs/governance/branch-naming.md)

## Adoption and operations

- [Getting started](docs/getting-started.md): install the Python SDK, evaluate policy, and choose an integration.
- [Operations and deployment](docs/operations.md): collector, dashboard, audit, alerts, offline installation, and security boundaries.
- [Troubleshooting](docs/troubleshooting.md): installation, policy, adapter, collector, dashboard and benchmark diagnostics.
- [LangChain adapter](packages/adapters/python/langchain/README.md)
- [Langflow integration](packages/adapters/python/langflow/README.md)
- [Self-hosted Langflow image](deploy/langflow/README.md)
- [MCP middleware](packages/adapters/typescript/mcp/README.md)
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

`make check` runs lint/format checks, Python tests, local Markdown-link validation, the Python core package build, and the TypeScript core compilation. The dedicated schema workflow validates positive and negative decision fixtures. Local hooks provide early feedback; GitHub Actions and repository protection are authoritative.

## Repository layout

- `schemas/`: versioned language-neutral contracts and synthetic fixtures.
- `packages/python/` and `packages/typescript/`: framework-neutral SDKs.
- `packages/adapters/`: optional framework integrations.
- `services/collector/` and `apps/dashboard/`: optional service and UI.
- `benchmarks/` and `examples/`: reproducible workloads and synthetic walkthroughs.
- `docs/`: product, architecture, security, privacy, and operations guidance.

The repository is distributed under the MIT License; see [LICENSE](LICENSE).
