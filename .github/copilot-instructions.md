# Repository instructions for GitHub Copilot

Before editing, read `AGENTS.md`, the linked issue, and the relevant documents under `docs/architecture/`, `docs/product/`, and `docs/engineering/`. For multi-step work, follow the `prefetchguard-delivery` skill in `.agents/skills/prefetchguard-delivery/SKILL.md`.

Non-negotiable rules:
- Use one real issue-linked branch per task and the exact naming policy in `docs/governance/branch-naming.md`.
- Preserve user work and shared history. No force-push, destructive reset, branch-protection bypass, or fabricated completion/CI/review/merge claims.
- Respect issue scope and path ownership. Do not silently alter shared schemas or public contracts.
- Keep independent work parallel; wait only for actual dependencies, not unrelated CI.
- Never fabricate tests, benchmark measurements, approvals, security findings, compatibility, or performance claims.
- Label measurements, estimates, simulations, fixtures, and targets separately. Preserve raw results and exact commit/environment metadata.
- Include negative and inconclusive evidence, denominators, missing data, uncertainty, and limitations.
- Do not use real customer data or emit sensitive payloads in logs, telemetry, fixtures, or examples.
- Keep core packages framework-neutral and integrations optional.
- Add tests for positive, negative, boundary, and failure paths.
- Merge only after required checks pass for the exact PR head SHA and GitHub protection permits it.
- Report exact commands, results, unresolved risks, and what was not verified.
