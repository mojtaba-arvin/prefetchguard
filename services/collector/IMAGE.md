# Collector OCI image

The Collector image is built from `services/collector/Dockerfile`. The verified release workflow is designed to publish the package version and exact source commit as separate tags and attach BuildKit SBOM and provenance attestations. A matching `collector-image.json` release asset records the immutable OCI digest and source revision.

## Current release verification status

The stable GitHub Release `v1.0.0` (published 2026-12-01) does **not** contain a `collector-image.json` asset. The current repository state therefore does not establish a release-pinned Collector image digest or anonymous GHCR pullability for `1.0.0`. Do not treat `ghcr.io/mojtaba-arvin/prefetchguard/collector:1.0.0` as a verified deployment artifact until the exact image manifest, source revision, attestations, and package visibility have been independently checked.

The current release workflow contains the OCI publication and manifest-upload steps, but a workflow definition is not proof that a particular release executed successfully. A new explicitly approved release is required to produce a verifiable release asset; package visibility must then be checked separately. Do not change GHCR package visibility or advertise anonymous pulls without that verification.

A clone-free Docker-only installation is tracked separately in [issue #321](https://github.com/mojtaba-arvin/prefetchguard/issues/321). Until that issue is accepted, the documented Compose path below still requires the repository's deployment files.

## Pull and pin a release

Choose a release only after its `collector-image.json` asset is present and the package is confirmed publicly pullable (or you have authorized package access). Do not use `latest` for reproducible deployments. Replace the digest placeholder with the exact `digest` value from that release's manifest:

~~~sh
export PREFETCHGUARD_COLLECTOR_IMAGE='ghcr.io/mojtaba-arvin/prefetchguard/collector@sha256:REPLACE_WITH_VERIFIED_DIGEST'
docker pull "$PREFETCHGUARD_COLLECTOR_IMAGE"
docker image inspect "$PREFETCHGUARD_COLLECTOR_IMAGE" --format '{{json .RepoDigests}}'
~~~

The placeholder is intentionally not a usable image reference. Do not substitute `1.0.0` unless a future verified release record explicitly proves that exact digest and source revision.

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
