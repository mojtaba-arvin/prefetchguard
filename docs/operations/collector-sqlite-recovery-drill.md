# SQLite collector backup/restore recovery drill

**Status:** procedure and synthetic drill implementation; no measured recovery result is claimed until an operator executes it and commits the resulting sanitized report.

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

The repository workflow at .github/workflows/collector-sqlite-recovery-drill.yml runs two synthetic concurrent backup/restore drills on pull requests touching the recovery harness and supports manual dispatch: 3 tenants × 1,000 events per tenant and 3 tenants × 10,000 events per tenant. Both JSON reports are uploaded as a 30-day artifact. This adds a repeatable 10× dataset-size comparison on hosted runners; it is still synthetic CI evidence, not an operator-sized recovery exercise, an RPO/RTO measurement, or proof of behavior on the target filesystem. The operator must still run environment-specific slow-storage, disk-full/read-only, interrupted-backup, and restore-after-restart scenarios.
