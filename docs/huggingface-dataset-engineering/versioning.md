# Hugging Face dataset versioning

## Release identity

A release is identified by a semantic dataset version, schema version, source commit, generator
version and the full Hugging Face Hub commit SHA. These identifiers are distinct and must not be
substituted for one another.

The moving `main` branch is a development pointer, not a reproducibility reference. Consumers
must pin the full Hub commit SHA:

```python
from datasets import load_dataset

dataset = load_dataset(
    "mojtaba-arvin/prefetchguard-synthetic-erp-prefetch-workload",
    revision="<full-hub-commit-sha>",
)
```

## Version policy

- PATCH: metadata or documentation corrections that do not alter records or their meaning.
- MINOR: backward-compatible additions demonstrated against supported consumers.
- MAJOR: breaking schema, field meaning, label semantics, or record contract changes.

Because the current schema rejects unknown properties and enumerates scenarios, new fields and
scenarios are not automatically backward-compatible. A compatibility claim requires tests against
the prior release and supported consumers.

Never rewrite a released snapshot. Publish a new revision and retain the prior SHA and manifest.
The current 9-record CI fixture is a synthetic test fixture, not a production benchmark. The
logical dataset version and schema version are declared in `datasets/huggingface/dataset-version.json`
and copied to the published dataset as `dataset-version.json`. The Hub SHA remains the immutable
snapshot identifier and is captured as publication evidence.

## Release gate

1. Generate from a pinned source commit and deterministic arguments.
2. Validate schema, uniqueness, scenario invariants and distribution.
3. Produce a manifest with SHA-256 and byte counts.
4. Upload using the GitHub Actions OIDC publisher.
5. Download the published revision independently and anonymously.
6. Verify hashes, schema, record count, coverage and generator reproducibility.
7. Record the resulting Hub SHA, source SHA, schema version and dataset version in the release evidence.

A release is not complete if read-back verification fails.
