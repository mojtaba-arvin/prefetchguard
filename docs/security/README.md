# Security and deployment hardening

## Collector container

Build and smoke-test the optional collector image:

```sh
bash scripts/security/test_collector_container.sh
```

The multi-stage image builds wheels in a connected builder stage and installs only the collector wheel plus dependencies in the runtime image. The runtime uses Python 3.12 slim, UID/GID 10001, a dedicated writable `/data` volume, no package cache and a health check.

The smoke test runs the image with:
- no network namespace access;
- read-only root filesystem;
- all Linux capabilities dropped;
- `no-new-privileges`;
- a small, no-exec tmpfs for SQLite data.

This validates container startup and liveness under these constraints. It is not a penetration test or a complete production deployment profile. Production operators must supply a strong token through a secret manager, TLS/authentication at the edge, backup and volume encryption, resource limits, image signing, network policy and a patch cadence.

## Dependency and artifact evidence

The CI aggregate gate runs Gitleaks, Python dependency auditing, npm lockfile auditing and the hardened collector container smoke test. The security workflow emits dependency inventory/SBOM files and checksums as CI artifacts. Findings must be triaged; a green scan is not a security certification.

## Vulnerability disclosure

See the repository-root [SECURITY.md](../../SECURITY.md) for supported-version scope and private reporting guidance.

## No unsupported claims

The project does not claim a penetration test, external security certification, WORM storage, secure erasure or compliance certification without separate evidence.
