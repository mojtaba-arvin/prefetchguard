# PrefetchGuard OSS Audit Export

Tamper-evident JSONL export, verification, import and local retention for canonical decision and provenance records. This is an OSS operator workflow, not an enterprise archive, WORM store, compliance certification or secure-erasure guarantee.

## Install

```sh
python -m pip install -e packages/python/prefetchguard_audit
```

## Export before deleting old collector events

The retention adapter reads the collector's local SQLite `events` table. It exports and verifies a bounded batch before deleting exactly those event IDs.

```sh
prefetchguard-audit export-and-prune \
  --database ./prefetchguard-events.sqlite3 \
  --before 2026-01-01T00:00:00Z \
  --jsonl ./exports/decisions-2025.jsonl \
  --manifest ./exports/decisions-2025.manifest.json \
  --limit 10000
```

Existing output files are not overwritten unless `--overwrite` is explicitly supplied. The tool refuses to delete when export writing or verification fails. If deletion partially fails, the verified export remains available and remaining database records can be retried.

## Verify and import

```sh
prefetchguard-audit verify ./exports/decisions-2025.jsonl \
  --manifest ./exports/decisions-2025.manifest.json
```

Python API:

```python
from prefetchguard_audit import import_jsonl

records = import_jsonl(jsonl_text, manifest)
```

Each JSONL entry includes the record type, record ID, schema-versioned record, monotonically increasing sequence, previous-entry hash and SHA-256 entry hash. The manifest commits to entry count, first/final hashes and creation time. Verification detects modifications, missing/truncated lines, reordered entries, duplicate record IDs and invalid schema payloads.

Both decision records and provenance bundles are validated against embedded copies of the canonical repository schemas. Tests compare the embedded schemas with the source contracts to detect drift. Extra fields are rejected, preventing raw prompts, documents, embeddings, tool arguments and unapproved attributes from entering the export.

## Optional signed manifest and key custody

The Python API accepts caller-supplied `signer` and `verifier` callbacks. The signer receives the manifest SHA-256 digest bytes and returns signature bytes; the verifier receives digest, signature and key ID. The key ID is included in the manifest hash. The library never reads, stores, generates or manages private keys. Keep private keys in an operator-controlled KMS/HSM or offline signing environment. Export-before-delete requires a verifier when signing is enabled.

An unsigned hash chain detects accidental or malicious modification only while the manifest itself is trusted. A signed manifest adds an operator-controlled authenticity check. Neither option prevents an administrator from deleting both the export and its manifest.

## Retention and deletion limits

- Retention uses an explicit RFC 3339 cutoff and bounded batch size.
- Export files are atomically written and verified from disk before the store deletion call.
- SQLite deletion removes logical rows; it does not promise secure erasure from WAL files, snapshots, backups, SSD remapping or arbitrary media.
- Operators own export location, encryption at rest, backup, access control, signing-key custody and retention policy.
- OSS export is not immutable archival storage, a WORM guarantee, a legal hold system or an Enterprise archive.

## Tests

```sh
python -m pip install -e packages/python/prefetchguard_audit
python -m unittest discover -s packages/python/prefetchguard_audit/tests -v
```

All tests use local files/SQLite and synthetic schema-valid records. No paid service or external archive is required.
