#!/usr/bin/env bash
set -euo pipefail

IMAGE="${1:-prefetchguard-collector:security-test}"
CONTAINER="prefetchguard-collector-security-test"
cleanup() {
  docker rm -f "$CONTAINER" >/dev/null 2>&1 || true
}
trap cleanup EXIT

docker build --pull -t "$IMAGE" -f services/collector/Dockerfile services/collector
IMAGE_USER="$(docker image inspect --format '{{.Config.User}}' "$IMAGE")"
if [ "$IMAGE_USER" != "10001:10001" ]; then
  echo "Expected non-root image user 10001:10001, got: $IMAGE_USER" >&2
  exit 1
fi

docker run -d --name "$CONTAINER" --network none --read-only \
  --cap-drop=ALL --security-opt=no-new-privileges \
  --tmpfs /data:rw,nosuid,nodev,noexec,size=16m,uid=10001,gid=10001 \
  -e PREFETCHGUARD_API_TOKEN=local-security-test-token \
  "$IMAGE" >/dev/null

for attempt in $(seq 1 30); do
  if docker exec "$CONTAINER" python -c \
    "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8000/healthz', timeout=2)"; then
    echo "Collector is healthy in a network-isolated, read-only, non-root container."
    exit 0
  fi
  sleep 1
done

docker logs "$CONTAINER"
echo "Collector failed to become healthy under hardened container settings." >&2
exit 1
