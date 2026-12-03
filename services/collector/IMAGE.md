# Collector OCI image

The Collector image is built from `services/collector/Dockerfile`. Release publication uses the package version and exact source commit as separate tags and attaches BuildKit SBOM and provenance attestations. The release asset `collector-image.json` records the immutable OCI digest and source revision.

## Pull and pin a release

Choose an explicitly published version from the GitHub Container Registry package. Do not use `latest` for reproducible deployments.

~~~sh
export PREFETCHGUARD_COLLECTOR_IMAGE=ghcr.io/mojtaba-arvin/prefetchguard/collector:1.0.0
docker pull "$PREFETCHGUARD_COLLECTOR_IMAGE"
docker image inspect "$PREFETCHGUARD_COLLECTOR_IMAGE" --format '{{json .RepoDigests}}'
~~~

GHCR package visibility is controlled separately from repository visibility. Before advertising anonymous pulls, set the published package to **Public** in the GitHub package settings. Until that is done, pulls require an account authorized for the package; a public source repository does not by itself prove anonymous image access.

To use the image with the single-node Compose deployment, first configure `deploy/compose/.env` as described in its README, then run from the repository root:

~~~sh
docker compose --env-file deploy/compose/.env -f deploy/compose/compose.yaml pull collector
docker compose --env-file deploy/compose/.env -f deploy/compose/compose.yaml up -d --no-build
~~~

The Compose file retains its local-build default. Setting `PREFETCHGUARD_COLLECTOR_IMAGE` selects a published image; `--no-build` prevents Compose from replacing that selection with a local build. The dashboard profile, when enabled, continues to build its own optional dashboard image.

For stronger pinning, use the digest recorded in the matching release asset:

~~~sh
export PREFETCHGUARD_COLLECTOR_IMAGE=ghcr.io/mojtaba-arvin/prefetchguard/collector@sha256:REPLACE_WITH_VERIFIED_DIGEST
~~~

Compare the digest with `collector-image.json` from the same GitHub Release before deploying. The OCI labels expose the source URL, package version, and exact source revision.

## Upgrade and rollback

Before upgrading, create and verify a SQLite online backup using the procedure in [the Compose deployment guide](../../deploy/compose/README.md). Select the new version or digest, pull it, and recreate the Collector. To roll back, select the previously recorded version/digest and recreate the service. Keep the data-volume backup until the operator verifies the restored service and expected records.

The published image is a packaging artifact, not proof of target-host qualification, HA, SLA, RPO/RTO, or production readiness. Keep the default host binding loopback-only and follow the Collector's authentication and storage limitations.
