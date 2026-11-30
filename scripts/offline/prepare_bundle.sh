#!/usr/bin/env bash
set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)"
BUNDLE="$ROOT/deploy/offline/bundle"
mkdir -p "$BUNDLE/python" "$BUNDLE/npm"
rm -f "$BUNDLE"/python/* "$BUNDLE"/npm/*

python -m pip wheel --wheel-dir "$BUNDLE/python" \
  "$ROOT/packages/python/prefetchguard_core" \
  "$ROOT/packages/python/prefetchguard_policy" \
  "$ROOT/packages/python/prefetchguard_provenance" \
  "$ROOT/packages/python/prefetchguard_privacy" \
  "$ROOT/packages/python/prefetchguard_metrics" \
  "$ROOT/packages/python/prefetchguard_otel[test]" \
  "$ROOT/packages/python/prefetchguard_audit" \
  "$ROOT/packages/python/prefetchguard_alerts" \
  "$ROOT/services/collector[test]"

for package in \
  "$ROOT/packages/typescript/prefetchguard-core" \
  "$ROOT/packages/adapters/typescript/mcp"; do
  (
    cd "$package"
    npm ci --no-audit --no-fund
    npm run build
  )
done

(
  cd "$ROOT/packages/typescript/prefetchguard-core"
  npm pack --pack-destination "$BUNDLE/npm"
)
npm pack typescript@5.9.3 --pack-destination "$BUNDLE/npm"

python "$ROOT/scripts/offline/bundle_manifest.py" create \
  --root "$BUNDLE" \
  --source-commit "$(git -C "$ROOT" rev-parse HEAD 2>/dev/null || printf 'unspecified')" \
  --python-version "$(python --version 2>&1 | awk '{print $2}')" \
  --node-version "$(node --version)" \
  --output "$BUNDLE/manifest.json"

tar -C "$ROOT/deploy/offline" -czf "$ROOT/deploy/offline/prefetchguard-offline-bundle.tar.gz" bundle
printf 'Offline bundle created: %s\n' "$ROOT/deploy/offline/prefetchguard-offline-bundle.tar.gz"
