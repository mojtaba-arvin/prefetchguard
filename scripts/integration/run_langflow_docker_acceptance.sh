#!/usr/bin/env bash
set -euo pipefail

GITHUB_SHA="${GITHUB_SHA:-$(git rev-parse HEAD)}"
GITHUB_RUN_ID="${GITHUB_RUN_ID:-local}"
LANGFLOW_IMAGE_REF="${LANGFLOW_IMAGE_REF:-langflowai/langflow:base-1.14.0@sha256:d61d923ad1bc8b6f785f228b14220ff40ade9236e5b64bbf840efe9fd2edc1db}"
LANGFLOW_ADAPTER_REVISION="${LANGFLOW_ADAPTER_REVISION:-$GITHUB_SHA}"
LANGFLOW_CI_CHECKOUT_SHA="${LANGFLOW_CI_CHECKOUT_SHA:-$GITHUB_SHA}"
LANGFLOW_SUMMARY_PATH="${LANGFLOW_SUMMARY_PATH:-tests/integration/langflow/.work/summary.json}"

if [[ "$LANGFLOW_IMAGE_REF" != *@sha256:* ]]; then
  echo "Langflow base image must be pinned by immutable SHA-256 digest."
  exit 1
fi

python -m py_compile tests/integration/langflow/run_api_acceptance.py
python -m py_compile tests/integration/langflow/synthetic_retriever.py
python -m py_compile tests/integration/langflow/synthetic_bypass_probe.py

mkdir -p deploy/langflow/.work/wheelhouse
python -m pip wheel --no-deps --wheel-dir deploy/langflow/.work/wheelhouse \
  packages/python/prefetchguard_core \
  packages/python/prefetchguard_policy \
  packages/adapters/python/langchain \
  packages/adapters/python/langflow

expected_digest="${LANGFLOW_IMAGE_REF##*@}"
docker pull "$LANGFLOW_IMAGE_REF"
resolved_digests="$(docker image inspect "$LANGFLOW_IMAGE_REF" --format '{{join .RepoDigests "\n"}}')"
if ! printf '%s\n' "$resolved_digests" | grep -Fq "$expected_digest"; then
  echo "Pulled Langflow image did not resolve to the pinned manifest digest."
  exit 1
fi

name="prefetchguard-langflow-$GITHUB_RUN_ID"
production_image="prefetchguard-langflow:ci"
test_image_tag="prefetchguard-langflow-tests:$GITHUB_SHA"
base_url="http://127.0.0.1:7860"
password="$(python -c 'import secrets; print(secrets.token_urlsafe(32))')"
secret_key="$(python -c 'from secrets import token_urlsafe; print(token_urlsafe(32))')"
temp_dir="$(mktemp -d)"
cleanup() {
  docker rm -f "$name" >/dev/null 2>&1 || true
  rm -rf "$temp_dir"
}
trap cleanup EXIT

docker build --file deploy/langflow/Dockerfile --tag "$production_image" .
docker run --rm --entrypoint python "$production_image" -c 'import os; assert os.getuid() == 1000'
docker run --rm --entrypoint sh "$production_image" -c 'test -f "$LANGFLOW_COMPONENTS_PATH/prefetchguard/prefetchguard_retriever.py" && test ! -f "$LANGFLOW_COMPONENTS_PATH/prefetchguard/synthetic_retriever.py" && test ! -f "$LANGFLOW_COMPONENTS_PATH/prefetchguard/synthetic_bypass_probe.py"'

docker build --file tests/integration/langflow/Dockerfile --tag "$test_image_tag" .
docker run --rm --entrypoint python "$test_image_tag" -c 'import os; assert os.getuid() == 1000'
docker run --rm --entrypoint sh "$test_image_tag" -c 'test -f "$LANGFLOW_COMPONENTS_PATH/prefetchguard/synthetic_retriever.py" && test -f "$LANGFLOW_COMPONENTS_PATH/prefetchguard/synthetic_bypass_probe.py"'

docker run -d --name "$name" -p 127.0.0.1:7860:7860 \
  -e LANGFLOW_AUTO_LOGIN=false \
  -e LANGFLOW_SUPERUSER=ci-admin \
  -e LANGFLOW_SUPERUSER_PASSWORD="$password" \
  -e LANGFLOW_SECRET_KEY="$secret_key" \
  -e LANGFLOW_CONFIG_DIR=/app/langflow \
  -e LANGFLOW_SAVE_DB_IN_CONFIG_DIR=true \
  -e LANGFLOW_WORKERS=1 \
  -e LANGFLOW_DEVELOPER_API_ENABLED=true \
  -e LANGFLOW_LOG_LEVEL=ERROR \
  -e LANGFLOW_API_KEY_SOURCE=db \
  "$test_image_tag" >/dev/null

ready=false
for attempt in $(seq 1 90); do
  status="$(curl -s -o /dev/null -w '%{http_code}' "$base_url/health_check" || true)"
  if [[ "$status" == "200" ]]; then
    ready=true
    break
  fi
  sleep 2
done
if [[ "$ready" != "true" ]]; then
  container_state="$(docker inspect "$name" --format '{{.State.Status}}/{{.State.ExitCode}}' 2>/dev/null || echo unavailable)"
  echo "Langflow did not become ready; container state: $container_state"
  exit 1
fi

docker exec "$name" sh -c 'test "$LANGFLOW_ALLOW_CUSTOM_COMPONENTS" = "false" && test "$LANGFLOW_CUSTOM_COMPONENT_ADMIN_ONLY" = "true" && test "$LANGFLOW_ALLOW_PUBLIC_CUSTOM_COMPONENTS" = "false" && test "$LANGFLOW_TWEAKS_POLICY" = "off" && test -f "$LANGFLOW_COMPONENTS_PATH/prefetchguard/prefetchguard_retriever.py" && test -f "$LANGFLOW_COMPONENTS_PATH/prefetchguard/synthetic_retriever.py" && test -f "$LANGFLOW_COMPONENTS_PATH/prefetchguard/synthetic_bypass_probe.py"'

login_status="$(curl -sS -o "$temp_dir/login.json" -w '%{http_code}' \
  -X POST "$base_url/api/v1/login" \
  -H 'Content-Type: application/x-www-form-urlencoded' \
  --data-urlencode 'username=ci-admin' \
  --data-urlencode "password=$password")"
if [[ "$login_status" != "200" ]]; then
  echo "Langflow superuser login failed with HTTP $login_status"
  exit 1
fi
access_token="$(python -c 'import json,sys; print(json.load(open(sys.argv[1], encoding="utf-8"))["access_token"])' "$temp_dir/login.json")"

key_status="$(curl -sS -o "$temp_dir/api-key.json" -w '%{http_code}' \
  -X POST "$base_url/api/v1/api_key/" \
  -H "Authorization: Bearer $access_token" \
  -H 'Content-Type: application/json' \
  -d '{"name":"prefetchguard-ci-acceptance"}')"
if [[ "$key_status" != "200" && "$key_status" != "201" ]]; then
  python - "$temp_dir/api-key.json" <<'PY'
import json
import sys
try:
    payload = json.load(open(sys.argv[1], encoding="utf-8"))
except Exception:
    payload = {}
safe = {
    key: payload.get(key)
    for key in ("detail", "message", "error")
    if isinstance(payload.get(key), str)
}
print("Langflow API key provisioning error:", json.dumps(safe)[:500])
PY
  echo "Langflow API key creation failed with HTTP $key_status"
  exit 1
fi
api_key="$(python -c 'import json,sys; data=json.load(open(sys.argv[1], encoding="utf-8")); print(data.get("api_key") or data.get("key") or "")' "$temp_dir/api-key.json")"
if [[ -z "$api_key" ]]; then
  echo "Langflow did not return an API key."
  exit 1
fi

export LANGFLOW_ADAPTER_REVISION
export LANGFLOW_CI_CHECKOUT_SHA
export LANGFLOW_IMAGE_REF
export LANGFLOW_ACCESS_TOKEN="$access_token"
export LANGFLOW_API_KEY="$api_key"
export LANGFLOW_BASE_URL="$base_url"
export LANGFLOW_CONTAINER_NAME="$name"
export LANGFLOW_SUMMARY_PATH
mkdir -p "$(dirname "$LANGFLOW_SUMMARY_PATH")"
unset access_token api_key password secret_key
python tests/integration/langflow/run_api_acceptance.py
