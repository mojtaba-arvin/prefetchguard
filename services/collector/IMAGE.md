# Collector OCI image

The Collector is published as an OCI image by the verified release workflow. The release build attaches BuildKit SBOM and provenance attestations and publishes a machine-readable image record.

## Verified v1.1.1 artifact

- Release: [v1.1.1](https://github.com/mojtaba-arvin/prefetchguard/releases/tag/v1.1.1)
- Source revision: `18b30453db9d6bb0c7b743613ced5f50b32a80d7`
- Image: `ghcr.io/mojtaba-arvin/prefetchguard/collector`
- Immutable manifest-list digest: `sha256:66f6d1044e7f036bec5b67c57d282bcc6ffd10f54466ae354e740a3e9db7972f`
- Release record: [collector-image.json](https://github.com/mojtaba-arvin/prefetchguard/releases/download/v1.1.1/collector-image.json)
- Distribution and component SBOMs, offline bundle, manifest, and checksums are attached to the same release.

The [Verified Release workflow](https://github.com/mojtaba-arvin/prefetchguard/actions/runs/49063866734) completed successfully on the exact source revision. Its log records the image manifest-list digest above, the version and source-revision tags, and successful publication of the BuildKit SBOM/provenance attestations. This proves artifact publication; it does not prove that the GHCR package is anonymously pullable. If anonymous pull fails, use an account authorized for the package as described below. Do not change package visibility or assume public access from the repository's visibility.

## Historical image digests

- v1.1.0: `sha256:d4523fb773e5718272e8dc2e37ab37ffc9aa4129522fb7cf7c846200383da179` (superseded release).
- v1.0.1: `sha256:2571c99288c37384e62db571632fc868714a5f3e984e496015dd9e8770db5190`.

## Docker-only installation (no repository checkout)

Requirements: Docker Engine. Compose is not required. The commands below use Docker CLI only; they do not require host Python, Node.js, npm, curl, or project dependencies. The exact published-image pull/run contract is exercised in CI by `scripts/release/test_published_collector_install.sh`. 

### 1. Authenticate to GHCR when required

If the package is public, skip login. If GHCR requests authentication, create a GitHub Personal Access Token (classic) with only `read:packages` and access to this package, then run:

~~~sh
docker login ghcr.io --username YOUR_GITHUB_USERNAME
~~~

Docker prompts for the token. Do not put the token in shell history or a command argument.

### 2. Pull the verified immutable image

~~~sh
export PREFETCHGUARD_COLLECTOR_IMAGE='ghcr.io/mojtaba-arvin/prefetchguard/collector@sha256:66f6d1044e7f036bec5b67c57d282bcc6ffd10f54466ae354e740a3e9db7972f'
docker pull "$PREFETCHGUARD_COLLECTOR_IMAGE"
docker image inspect "$PREFETCHGUARD_COLLECTOR_IMAGE" --format '{{json .RepoDigests}}'
~~~

The digest is pinned to the exact release image. Do not replace it with `latest` or an unverified tag.

### 3. Create a local secret file

The image's default authentication is a single shared bearer token mapped to the fixed `local` tenant. This is for one local trust domain only; it is not user identity, multi-tenant RBAC, or an account system.

~~~sh
mkdir -p "$HOME/.config/prefetchguard"
chmod 700 "$HOME/.config/prefetchguard"
TOKEN="$(docker run --rm --entrypoint python "$PREFETCHGUARD_COLLECTOR_IMAGE" -c 'import secrets; print(secrets.token_hex(32))')"
umask 077
printf 'PREFETCHGUARD_API_TOKEN=%s\n' "$TOKEN" > "$HOME/.config/prefetchguard/collector.env"
unset TOKEN
chmod 600 "$HOME/.config/prefetchguard/collector.env"
~~~

Keep this file private and back it up securely. The token is not baked into the image.

### 4. Start the hardened Collector

~~~sh
docker volume create prefetchguard-collector-data
docker run --detach --name prefetchguard-collector \
  --init \
  --restart unless-stopped \
  --env-file "$HOME/.config/prefetchguard/collector.env" \
  --env PREFETCHGUARD_DB=/data/events.sqlite3 \
  --env PREFETCHGUARD_MAX_CONCURRENT_REQUESTS=16 \
  --publish 127.0.0.1:8000:8000 \
  --mount type=volume,source=prefetchguard-collector-data,target=/data \
  --read-only \
  --tmpfs /tmp:rw,noexec,nosuid,nodev,size=16m,uid=10001,gid=10001 \
  --cap-drop ALL \
  --security-opt no-new-privileges:true \
  --health-cmd "python -c \"import urllib.request; urllib.request.urlopen('http://127.0.0.1:8000/readyz', timeout=2)\"" \
  --health-interval 15s \
  --health-timeout 3s \
  --health-start-period 10s \
  --health-retries 5 \
  "$PREFETCHGUARD_COLLECTOR_IMAGE"
~~~

The process runs as non-root UID 10001. The root filesystem is read-only, Linux capabilities are dropped, privilege escalation is disabled, and only the named data volume and bounded temporary filesystem are writable. The listener is bound to loopback; do not widen it without a separately designed TLS, authentication, and network boundary.

Check readiness without installing host tools:

~~~sh
docker inspect prefetchguard-collector --format '{{.State.Health.Status}}'
docker exec prefetchguard-collector python -c "import urllib.request; print(urllib.request.urlopen('http://127.0.0.1:8000/readyz', timeout=2).read().decode())"
docker logs --tail=100 prefetchguard-collector
~~~

The API is available at `http://127.0.0.1:8000`. Supply the bearer token from the local env file in the `Authorization: Bearer` header for authenticated API requests. Do not expose this shared-token mode as multi-tenant authentication.

## Backup, upgrade, rollback, and removal

Create a host backup directory, then run SQLite's online backup API from a one-off container that shares the running Collector's data volume. This avoids copying a live SQLite database as a raw file:

~~~sh
mkdir -p "$HOME/prefetchguard-backups"
BACKUP_FILE="$HOME/prefetchguard-backups/collector-$(date -u +%Y%m%dT%H%M%SZ).sqlite3"
docker exec prefetchguard-collector python -c 'import sqlite3; source=sqlite3.connect("/data/events.sqlite3"); target=sqlite3.connect("/data/collector-backup.sqlite3"); source.backup(target); print(target.execute("PRAGMA integrity_check").fetchone()[0]); target.close(); source.close()'
docker cp prefetchguard-collector:/data/collector-backup.sqlite3 "$BACKUP_FILE"
docker exec prefetchguard-collector rm /data/collector-backup.sqlite3
~~~

Require the output `ok`. The backup is created through SQLite's online backup API in the persistent data volume, copied to the host only after the database handle is closed, and then removed from the volume. If the copy fails, remove the temporary `/data/collector-backup.sqlite3` file after checking that no backup is in progress. Store the host copy off-host under your encryption, access-control, and retention policy.

For an upgrade, pull the next verified digest, stop and remove the old container (do not remove the named volume), then start the new image with the same environment file, volume, loopback binding, and hardening options above. For rollback, repeat with the previously recorded image digest. Keep a verified pre-upgrade backup until the upgraded service and expected records have been checked.

To stop without deleting data:

~~~sh
docker stop prefetchguard-collector
docker rm prefetchguard-collector
~~~

To permanently delete the database, first stop and remove the container, then explicitly remove the volume only after exporting all required data:

~~~sh
docker volume rm prefetchguard-collector-data
~~~

This single-node SQLite deployment is not target-host fault qualification, PostgreSQL HA, an SLA, or evidence of an RPO/RTO objective. Those remain separately qualified in deployment-owned issues. The shared bearer token is not production identity/RBAC. Do not store prompts, documents, embeddings, tool arguments, customer payloads, or secrets in Collector events.

## Repository-based Compose deployment

The development and Compose deployment remains available for operators who want the repository's deployment files. It is separate from the Docker-only procedure above. See [the Compose guide](../../deploy/compose/README.md).
