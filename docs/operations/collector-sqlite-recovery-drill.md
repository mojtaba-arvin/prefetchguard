# SQLite collector backup/restore recovery drill

**Status:** synthetic hosted-runner measurements are recorded below. Target-filesystem/operator recovery qualification, fault injection, and any RPO/RTO objective remain unproven.

## Purpose and safety

The drill validates the supported single-node SQLite collector backup/restore path using only the repository's synthetic, schema-valid allow.json decision fixture. It does not access a pilot host, production data, credentials, or customer content. Run it on an isolated filesystem with enough free space for the source database, backup, restored database, and JSON report.

Do not infer an RPO, RTO, SLA, availability guarantee, or production readiness from a single synthetic run.

## Prerequisites

1. Check out the exact commit to be measured and record its SHA.
2. Use an isolated machine/container and record OS, filesystem/storage type, Python version, SQLite version, available disk, CPU, and memory.
3. Install the collector test extra from the checkout:

   ~~~sh
   python -m pip install -e "services/collector[test]"
   ~~~

4. Ensure the output directory does not already contain events.sqlite3, events.backup.sqlite3, events.restored.sqlite3, or recovery-report.json.

## Run the synthetic concurrent-write drill

From the repository root:

~~~sh
python services/collector/scripts/recovery_drill.py \
  --events-per-tenant 1000 \
  --tenants 3 \
  --output-dir /tmp/prefetchguard-recovery-drill
~~~

The drill starts one writer per tenant, synchronizes after each tenant has committed half of its configured event set, and creates a SQLite online backup while the remaining writers are active. The store's process-local lock serializes backup with writes. It then waits for all writers, restores the backup to a new path, verifies SQLite integrity, and compares per-tenant backup counts against final source counts. At least the checkpoint half of each tenant's events must be present in the backup; later writes may or may not be included depending on lock acquisition order.

The script preserves the source database, backup, restored database, and a JSON report in the output directory. After closing the original store, it reopens the source database as a fresh store instance and verifies that every acknowledged event remains queryable and the source passes SQLite integrity_check; this is a process-restart persistence check, not a power-loss or filesystem crash simulation. It then restores the backup to a separate path. The report includes environment metadata, workload, backup/restore duration, backup size, completed writer counts, per-tenant snapshot/final counts, source-restart counts, and source/backup integrity results.

## Interpret the result

- backupTenantEventCounts are the committed snapshot counts in the backup.
- finalTenantEventCounts are the source counts after all writers finish.
- A per-tenant backup count below the final count is expected when writes complete after the backup lock is acquired; it is not evidence of loss of an acknowledged write before the snapshot boundary.
- A count below one for any tenant, cross-tenant mismatch, failed integrity check, or failed restore is a drill failure.
- Preserve the exact report and do not edit measured values by hand. Record any reruns as separate artifacts.

The script is a baseline correctness drill, not a complete fault-injection suite. Additional controlled runs should cover larger datasets, slow storage, disk-full/read-only filesystems, interrupted backup, missing/corrupt backup, and destination-exists behavior. The built-in close/reopen check validates ordinary process-restart persistence, but does not simulate abrupt process kill, kernel crash, power loss, or filesystem corruption. Document failures and inconclusive runs.

## Automated backup-write failure injection

The collector API test suite includes a POSIX-only `RLIMIT_FSIZE` subprocess test. It populates a source database, caps the child process's maximum file size at 1 MiB, ignores `SIGXFSZ` so SQLite reports the write failure, and attempts an online backup. The test requires the backup operation to fail without publishing a destination snapshot, remove its temporary file, and leave the original source queryable with `PRAGMA integrity_check = ok`.

This is a deterministic per-process file-size-limit simulation, not physical filesystem `ENOSPC`, a read-only remount, abrupt process termination, kernel crash, power loss, or filesystem corruption. It complements (but does not replace) the operator's target-filesystem fault-injection procedure. The test is skipped on non-POSIX platforms.

## Required report metadata

For each accepted drill artifact, record:

- repository commit SHA and script version;
- machine/container identity at a non-sensitive level, OS/architecture, Python and SQLite versions;
- filesystem/storage type, disk capacity/free space, CPU and memory limits;
- tenant count, events per tenant, concurrency, and run count;
- source/backup/restore file sizes;
- backup and restore elapsed time, integrity result, per-tenant counts, and sample-record validation;
- observed snapshot/acknowledged-write boundary and any errors or deviations.

Do not publish raw credentials, absolute host paths that disclose sensitive infrastructure, customer data, or PII. No numeric RPO/RTO objective is defined by this drill.

## Operator recovery procedure

1. Stop or quiesce writers if the deployment's recovery plan requires a quiet point; otherwise use SQLite's online backup API through the backup_to method.
2. Protect backup files with restrictive filesystem permissions and encryption-at-rest where required. Keep authorization-registry backups separate from event-data backups.
3. Restore only to a new path with the SQLiteEventStore.restore_from(backup_path, destination_path) method; never overwrite the source backup.
4. Verify PRAGMA integrity_check, per-tenant counts, representative records, and application behavior before switching traffic.
5. For a restore from a backup that predates later retention deletions, replay the latest tenant tombstone sidecar **before** importing any older event archives. See the collector README's tenant deletion tombstone section.
6. Record the restore commit, backup identity, observed data boundary, operator, and rollback decision in the deployment's approved operational record.

A successful integrity check is necessary but not sufficient for disaster recovery. Tombstones must remain available for as long as any older backup/archive can be restored. Immutable media cannot be retroactively rewritten; no physical-erasure or compliance claim follows from this procedure.


## Automated CI smoke drill

The repository workflow at .github/workflows/collector-sqlite-recovery-drill.yml runs three synthetic concurrent backup/restore drills on pull requests touching the recovery harness and supports manual dispatch: 3 tenants × 1,000, 10,000, and 100,000 events per tenant (3,000, 30,000, and 300,000 events total). The machine-readable reports are uploaded as a 30-day artifact. The harness records Python/SQLite/platform, filesystem type where available, disk capacity/free space, CPU count, and cgroup memory limit where available; absolute output paths are redacted. This is synthetic hosted-runner evidence, not an operator-sized recovery exercise, an RPO/RTO measurement, or proof of behavior on the target filesystem. The operator must still run environment-specific slow-storage, disk-full/read-only, interrupted-backup, and restore-after-restart scenarios.


## Hosted-runner measurements — 2026-12-01

The exact-head recovery workflow for PR [#258](https://github.com/mojtaba-arvin/prefetchguard/pull/258) completed successfully in run [#46734507063](https://github.com/mojtaba-arvin/prefetchguard/actions/runs/46734507063). Artifact ID `15535940992` (`collector-recovery-f6c62145c9fdad9f242a1c339c8c6ff4cb4757a7`) expires 2026-12-31. The report's `GITHUB_SHA` is merge commit `f6c62145c9fdad9f242a1c339c8c6ff4cb4757a7`. The three sanitized machine-readable reports are also committed in this directory:

- [3 × 1,000 report](results/collector-recovery-1k-2026-12-01.json)
- [3 × 10,000 report](results/collector-recovery-10k-2026-12-01.json)
- [3 × 100,000 report](results/collector-recovery-100k-2026-12-01.json)

Environment: GitHub-hosted Linux x86_64 / Azure runner, kernel `7.0.0-1020-azure`, glibc `2.43`, Python `3.12.16`, SQLite `3.46.1`, ext4 filesystem, 4 reported CPUs, total disk capacity 154,993,672,192 bytes. Available disk space varied by run and is retained in each raw report. The runner did not expose a cgroup memory limit (`memoryLimitBytes: null`); this is unknown, not a claim of unlimited memory. Absolute output paths are redacted.

| Synthetic workload | Snapshot events | Final source events | Backup size | Backup time | Restore time | Ingestion + backup |
|---|---:|---:|---:|---:|---:|---:|
| 3 × 1,000 | 1,502 | 3,000 | 1,867,776 B | 0.018074 s | 0.015229 s | 1.084092 s |
| 3 × 10,000 | 15,003 | 30,000 | 18,305,024 B | 0.125291 s | 0.126899 s | 10.069043 s |
| 3 × 100,000 | 150,003 | 300,000 | 182,947,840 B | 1.338888 s | 1.319555 s | 100.335525 s |

At 100,000 events per tenant, the snapshot contained 50,001 events per tenant; the completed source contained 100,000 per tenant. After closing and reopening the source store, all 300,000 events remained queryable and source integrity was `ok`. The backup contained no more events than the completed source, passed integrity checks, restored successfully, and passed per-tenant count/sample checks. Snapshot counts vary slightly with lock acquisition order; this is a consistent point-in-time boundary, not a promise that later writes appear in the backup.

These are measurements from an ephemeral GitHub-hosted runner and a synthetic fixture. They are not target-filesystem qualification, physical disk-full/read-only tests, abrupt-process-kill/power-loss tests, RPO/RTO targets, SLAs, or production capacity guarantees. The artifact and committed reports are evidence of these exact synthetic runs only.
