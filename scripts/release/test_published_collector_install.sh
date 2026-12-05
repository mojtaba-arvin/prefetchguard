#!/usr/bin/env bash
set -euo pipefail

image="ghcr.io/mojtaba-arvin/prefetchguard/collector@sha256:2571c99288c37384e62db571632fc868714a5f3e984e496015dd9e8770db5190"
container="prefetchguard-ci-${GITHUB_RUN_ID:-local}"
volume="${container}-data"
env_file="${RUNNER_TEMP:-/tmp}/${container}.env"

cleanup() {
  docker rm -f "$container" >/dev/null 2>&1 || true
  docker volume rm "$volume" >/dev/null 2>&1 || true
  rm -f "$env_file"
  docker logout ghcr.io >/dev/null 2>&1 || true
}
trap cleanup EXIT

: "${GHCR_USERNAME:?GHCR_USERNAME is required}"
: "${GHCR_TOKEN:?GHCR_TOKEN is required}"
printf '%s' "$GHCR_TOKEN" | docker login ghcr.io --username "$GHCR_USERNAME" --password-stdin
docker pull "$image"

token="$(docker run --rm --entrypoint python "$image" -c 'import secrets; print(secrets.token_hex(32))')"
umask 077
printf 'PREFETCHGUARD_API_TOKEN=%s\n' "$token" > "$env_file"
unset token

docker volume create "$volume" >/dev/null
run_collector() {
  docker run --detach --name "$container" \
    --init \
    --restart unless-stopped \
    --env-file "$env_file" \
    --env PREFETCHGUARD_DB=/data/events.sqlite3 \
    --env PREFETCHGUARD_MAX_CONCURRENT_REQUESTS=16 \
    --publish 127.0.0.1:8000:8000 \
    --mount "type=volume,source=$volume,target=/data" \
    --read-only \
    --tmpfs /tmp:rw,noexec,nosuid,nodev,size=16m,uid=10001,gid=10001 \
    --cap-drop ALL \
    --security-opt no-new-privileges:true \
    --health-cmd "python -c \"import urllib.request; urllib.request.urlopen('http://127.0.0.1:8000/readyz', timeout=2)\"" \
    --health-interval 15s \
    --health-timeout 3s \
    --health-start-period 10s \
    --health-retries 5 \
    "$image" >/dev/null
}

wait_healthy() {
  for attempt in {1..30}; do
    state="$(docker inspect "$container" --format '{{.State.Health.Status}}' 2>/dev/null || true)"
    if [[ "$state" == "healthy" ]]; then
      return 0
    fi
    if [[ "$state" == "unhealthy" ]]; then
      docker logs "$container"
      return 1
    fi
    sleep 2
  done
  docker logs "$container"
  echo "Collector did not become healthy in time." >&2
  return 1
}

verify_api_and_storage() {
  docker exec "$container" python -c 'import os, sqlite3, urllib.request; token=os.environ["PREFETCHGUARD_API_TOKEN"]; request=urllib.request.Request("http://127.0.0.1:8000/v1/events", headers={"Authorization": "Bearer " + token}); response=urllib.request.urlopen(request, timeout=3); assert response.status == 200; connection=sqlite3.connect("/data/events.sqlite3"); assert connection.execute("PRAGMA integrity_check").fetchone()[0] == "ok"; connection.close()'
}

verify_online_backup() {
  backup="$RUNNER_TEMP/prefetchguard-ci-backup.sqlite3"
  docker exec "$container" python -c 'import sqlite3; source=sqlite3.connect("/data/events.sqlite3"); target=sqlite3.connect("/data/collector-backup.sqlite3"); source.backup(target); assert target.execute("PRAGMA integrity_check").fetchone()[0] == "ok"; target.close(); source.close()'
  docker cp "$container:/data/collector-backup.sqlite3" "$backup"
  test -s "$backup"
  rm -f "$backup"
  docker exec "$container" rm /data/collector-backup.sqlite3
}

run_collector
wait_healthy
verify_api_and_storage
verify_online_backup
docker exec "$container" python -c 'from pathlib import Path; Path("/data/.ci-volume-marker").write_text("persisted")'

# Recreate the container against the same named volume and prove data readiness persists.
docker rm -f "$container" >/dev/null
run_collector
wait_healthy
verify_api_and_storage
docker exec "$container" python -c 'from pathlib import Path; marker=Path("/data/.ci-volume-marker"); assert marker.read_text() == "persisted"; marker.unlink()'

echo "Published Collector image passed Docker-only pull, hardened run, auth, readiness, SQLite online backup, and persistent-volume recreation checks."
