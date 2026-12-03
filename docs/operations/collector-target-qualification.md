# Collector target qualification through GitHub Actions

**Status:** repository workflow prepared; no target runner or protected environment is configured by this change.

The manual workflow `.github/workflows/collector-target-qualification.yml` provides a controlled entrypoint for two bounded, non-destructive observations on an operator-managed Linux runner:

- `sqlite-recovery`: 3 tenants × 100,000 synthetic events on the configured qualification filesystem; preserves the recovery report and validates source/backup/restore integrity.
- `capacity`: 10,000 loopback HTTP requests × 10 synthetic events, concurrency 8, one Uvicorn worker; records the benchmark report and process/resource observations.

These are two separate modes and separate runs. The capacity mode is still a local loopback benchmark, not a representative network soak. Neither mode qualifies PostgreSQL managed failover, fencing, PITR, or HA; those remain the explicit operator procedure in #283.

## One-time repository configuration

A repository administrator must configure these controls before dispatch is possible:

1. Create a GitHub Actions Environment named `collector-qualification`.
2. Configure required reviewers on that Environment and prevent self-review where the repository's plan/settings support it. Do not store deployment credentials in this Environment; this workflow needs none.
3. Register a dedicated Linux self-hosted runner with labels `self-hosted`, `linux`, and `prefetchguard-collector-qualification`.
4. Prefer an ephemeral runner that is destroyed/reimaged after each job. Do not share it with untrusted PR workflows or general-purpose workloads. Restrict its network egress and GitHub repository access to the minimum needed to check out source and upload artifacts.
5. Configure runner-level environment variable `PREFETCHGUARD_QUALIFICATION_ROOT` to an absolute path on the approved disposable test volume. The directory must be writable by the runner account, not a symlink, and must resolve onto a dedicated mount other than the runner root filesystem. The workflow records the filesystem type and rejects an unmounted directory. It must have enough free space for the source, backup, restored SQLite databases and temporary benchmark files. Never point it at a live collector database or a production volume.
6. Ensure the runner has permission to create and remove test data on that volume and that the operator has a tested cleanup procedure.

The workflow fails closed if the root is missing, relative, a symlink, or not writable. It does not create the runner, volume, GitHub Environment, reviewer rules, firewall, or infrastructure. It never uses repository secrets or deployment credentials.

## Dispatch

From the repository Actions tab, select **Collector Target Qualification**, choose the `main` branch, select one mode, and provide a short non-sensitive run label. The workflow itself rejects non-main dispatches. A reviewer must approve the protected Environment before the self-hosted job is scheduled.

Do not put hostnames, tenant identifiers, tickets containing sensitive information, or other infrastructure details in the run label. The workflow uses a unique run ID/attempt directory under the configured scratch root; it does not overwrite prior run output.

## Evidence and interpretation

The workflow checks out the exact dispatch commit SHA from `main`, installs the collector test extra, runs the selected existing harness, and uploads only JSON reports, a provenance manifest, and SHA-256 checksums. SQLite database, backup, and restored database files remain on the runner's scratch volume and are not uploaded. Artifacts expire after seven days; copy approved sanitized reports to the operator's controlled evidence store before expiry if longer retention is required.

The provenance manifest records the repository SHA, workflow run, runner identity/OS/architecture, Python/platform, mode and run label. It deliberately redacts the absolute scratch path. The recovery harness records filesystem type and disk capacity/free space where Linux exposes them. The capacity harness uses a temporary SQLite database and loopback HTTP; its result must not be interpreted as production throughput or a host-network measurement.

After each run:
1. Inspect the complete report and checksum file; retain failed and inconclusive runs.
2. Verify that the report's source SHA is the intended commit and that workload parameters match the qualification plan.
3. Inspect the runner's filesystem/mount and resource limits independently; a missing field is unknown, not zero or unlimited.
4. Remove the run directory only after evidence has been exported and the operator has approved cleanup. Destroy/reimage the ephemeral runner.
5. Record the actual target identity/configuration and conclusions in #272 or #276. Do not close either issue based only on hosted CI or workflow syntax validation.

## What this workflow does not do

- It does not contact, provision, deploy to, or reconfigure an independent host.
- It does not prove physical ENOSPC, read-only remount, kernel/power failure, or a full backup/restore incident procedure by itself.
- It does not run PostgreSQL failover, old-primary fencing/rejoin, PITR, or cross-host network partition tests.
- It does not establish an SLA, RPO/RTO, HA, compliance, or production-readiness claim.
- It does not satisfy the external RAG/MCP Pilot operator agreement in #130.

A successful hosted PR check validates only the workflow contract. A successful target run is evidence only for the exact runner, scratch volume, source SHA, and selected test. See #295 for scope and acceptance criteria.
