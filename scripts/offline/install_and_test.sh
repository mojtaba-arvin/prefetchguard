#!/usr/bin/env bash
set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)"
BUNDLE="$ROOT/deploy/offline/bundle"
MODE="${1:-all}"

if command -v python >/dev/null 2>&1; then
  python scripts/offline/bundle_manifest.py verify --root "$BUNDLE" --manifest "$BUNDLE/manifest.json"
fi

python_smoke() {
  python -m pip install --no-index --find-links "$BUNDLE/python" \
    prefetchguard-core prefetchguard-policy prefetchguard-provenance \
    prefetchguard-privacy prefetchguard-metrics "prefetchguard-otel[test]" \
    prefetchguard-audit prefetchguard-alerts "prefetchguard-collector[test]"
  python -m unittest discover -s "$ROOT/packages/python/prefetchguard_core/tests" -v
  python -m unittest discover -s "$ROOT/packages/python/prefetchguard_policy/tests" -v
  python -m unittest discover -s "$ROOT/packages/python/prefetchguard_provenance/tests" -v
  python -m unittest discover -s "$ROOT/packages/python/prefetchguard_privacy/tests" -v
  python -m unittest discover -s "$ROOT/packages/python/prefetchguard_metrics/tests" -v
  python -m unittest discover -s "$ROOT/packages/python/prefetchguard_otel/tests" -v
  python -m unittest discover -s "$ROOT/packages/python/prefetchguard_audit/tests" -v
  python -m unittest discover -s "$ROOT/packages/python/prefetchguard_alerts/tests" -v
  python -m unittest discover -s "$ROOT/services/collector/tests" -v
}

node_smoke() {
  TYPESCRIPT_TARBALL="$(find "$BUNDLE/npm" -maxdepth 1 -name 'typescript-5.9.3.tgz' -print -quit)"
  test -n "$TYPESCRIPT_TARBALL"
  TEMP_NODE_ROOT="$(mktemp -d)"
  npm install --offline --prefix "$TEMP_NODE_ROOT" --no-save --package-lock=false \
    "$BUNDLE/npm/prefetchguard-core-0.1.0.tgz" \
    "$BUNDLE/npm/prefetchguard-mcp-middleware-0.1.0.tgz"
  (
    cd "$TEMP_NODE_ROOT"
    node --input-type=module -e "await import('@prefetchguard/core'); await import('@prefetchguard/mcp-middleware')"
  )
  rm -rf "$TEMP_NODE_ROOT"
  for package in \
    "$ROOT/packages/typescript/prefetchguard-core" \
    "$ROOT/packages/adapters/typescript/mcp"; do
    (
      cd "$package"
      npm install --offline --no-save --package-lock=false "$TYPESCRIPT_TARBALL"
      npm test
    )
  done
  (
    cd "$ROOT/apps/dashboard"
    npm test
  )
}

case "$MODE" in
  python) python_smoke ;;
  node) node_smoke ;;
  all) python_smoke; node_smoke ;;
  *) echo "usage: $0 [python|node|all]" >&2; exit 2 ;;
esac
