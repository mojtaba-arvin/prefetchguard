# PrefetchGuard Offline Bundle

This workflow stages supported OSS Python wheels and TypeScript package tarballs, records runtime versions and license metadata, hashes every staged artifact, and verifies installation/tests with outbound networking disabled inside Docker containers.

## Build the bundle on a connected staging machine

From a clean checkout with Python 3.12, Node.js 22, npm, Docker and network access:

```sh
bash scripts/offline/prepare_bundle.sh
```

The script:
- Builds wheels for Python core, policy, provenance, privacy, metrics, OTel, audit and alerts plus the optional collector/test extra, including transitive dependencies.
- Builds the TypeScript core and MCP middleware from source, and packs the standalone core SDK plus the pinned TypeScript 5.9.3 compiler tarball. The MCP middleware is built/tested in its monorepo layout because its standalone npm packaging contract is tracked separately in [Issue #98](https://github.com/mojtaba-arvin/prefetchguard/issues/98).
- Generates `deploy/offline/bundle/manifest.json` with source commit, runtime versions, artifact names/versions/licenses, sizes and SHA-256 hashes.
- Produces `deploy/offline/prefetchguard-offline-bundle.tar.gz`.

The bundle and archive are build outputs and are intentionally not committed to Git. Store them in an operator-controlled artifact repository or transfer them through an approved offline media process.

## Verify and install without network

Extract the archive into a checkout of the same source revision, then run:

```sh
tar -xzf prefetchguard-offline-bundle.tar.gz
python scripts/offline/bundle_manifest.py verify \
  --root deploy/offline/bundle \
  --manifest deploy/offline/bundle/manifest.json
bash scripts/offline/install_and_test.sh all
```

The installer uses `pip --no-index --find-links` and `npm --offline`. It installs Python packages only from the staged wheelhouse, installs the TypeScript compiler and local package tarballs from the staged npm directory, and runs Python, TypeScript and dashboard tests.

CI stages the same bundle, pulls the Python/Node test images before isolation, and then runs the installation and tests in Docker containers using `--network none`. This is the actual network-isolated smoke test; the artifact upload occurs only after those checks.

## Scope and limitations

- The manifest covers staged Python wheels and npm tarballs, including versions, license metadata, byte sizes and SHA-256 hashes. It does not claim a complete SBOM or cryptographic publisher attestation.
- Build-time dependency downloads occur on the connected staging machine. The isolated test phase does not download dependencies.
- Supported proof runtimes are Python 3.12 and Node.js 22. The packages declare their own minimum Python/Node versions; other combinations need separate matrix evidence.
- The collector is optional. The core SDKs, policy, provenance and dashboard do not require a live collector or hosted telemetry sink.
- The dashboard is dependency-free and tested with Node's built-in test runner.
- No SAP/Oracle/Dynamics connector, external database, model, vector store, paid service or remote telemetry sink is required for this smoke test.
- Offline deployment does not itself provide host hardening, secrets management, encryption at rest, backup, signed bundle provenance or compliance certification. Operators must secure transfer media, signing/verification keys, host access and storage.
- The offline proof covers the packages and tests named in the scripts; unsupported adapters and external sinks are not claimed to operate without network access.
