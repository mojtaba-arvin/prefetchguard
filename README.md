# prefetchguard

Governance and observability layer for predictive prefetching across RAG, MCP, and LLM pipelines. Policy-driven, provenance-tracked, Open Core.

## Contributing

Read [CONTRIBUTING.md](CONTRIBUTING.md) and [AGENTS.md](AGENTS.md) before making changes.

- [Product boundaries](docs/product/product-boundaries.md)
- [Architecture RFC](docs/architecture/architecture-rfc.md)
- [Architecture decisions](docs/architecture/architecture-decisions.md)
- [Threat model](docs/security/threat-model.md)
- [Data classification and privacy](docs/privacy/data-classification.md)
- [Security implementation checklist](docs/security/security-checklist.md)
- [Parallel development policy](docs/engineering/parallel-development.md)
- [Evidence integrity](docs/engineering/evidence-integrity.md)
- [Commit message policy](docs/commit-message-policy.md)
- [Branch naming policy](docs/governance/branch-naming.md)

Install local checks:

```bash
./scripts/install-agent-hooks.sh
./scripts/install-commit-msg-hook.sh
```

Local hooks provide early feedback. Pull-request CI and repository protection are authoritative.
