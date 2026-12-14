# Consumer, recovery, monitoring and data governance

## Independent anonymous consumer

Every public release must be downloaded from a clean environment without a Hugging Face token,
using the exact pinned Hub revision. The check must load and parse all records, validate schema and
compare manifest hashes. A maintainer-token download does not prove anonymous accessibility.

## Publication monitoring

For every publisher run retain source commit, workflow URL, dataset/schema versions, generation
parameters, target Hub repository, resulting Hub SHA, manifest digest, validation result, timestamps
and failure reason. Upload and read-back failures must fail the workflow.

The publisher workflow is configured to open a GitHub issue for each failed publication run, with
the workflow URL, source SHA, ref, and event. This provides a durable repository-native alert. The
failure path still requires a controlled test before alert delivery can be marked verified.

## Recovery

1. Select a previously validated immutable release and verify its manifest and Hub SHA.
2. Pin consumers to that revision immediately where possible.
3. If `main` must be repaired, restore through a reviewed commit; do not rewrite history.
4. Repeat anonymous download, integrity and schema checks.
5. Record incident cause, affected releases, recovery SHA and follow-up actions.

A rollback runbook is documented, but rollback is not operationally proven until a restore drill
has completed with retained evidence.

## Governance

- Publish only classified data with explicit provenance and redistribution rights.
- Keep synthetic data clearly labeled synthetic.
- Never publish personal, customer, credential, secret or confidential enterprise data.
- Require owner, rationale, source revision and review for each release change.
- Preserve immutable release snapshots, schemas, manifests and validation evidence.
- Define retention by artifact class and dependent reproducibility needs.
- Correct public data through a reviewed new release; document any takedown separately.
