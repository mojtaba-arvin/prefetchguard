#!/bin/sh
set -eu

repo_root=$(CDPATH= cd -- "$(dirname "$0")/.." && pwd)
hook_path=$(git -C "$repo_root" rev-parse --git-path hooks/commit-msg)
case "$hook_path" in
  /*) ;;
  *) hook_path="$repo_root/$hook_path" ;;
esac

mkdir -p "$(dirname "$hook_path")"
if [ -f "$hook_path" ]; then
  if grep -q "prefetchguard commit-message hook" "$hook_path"; then
    echo "prefetchguard commit-msg hook is already installed"
    exit 0
  fi
  echo "refusing to overwrite an existing commit-msg hook: $hook_path" >&2
  echo "merge the invocation of scripts/check-commit-message.sh into the existing hook manually" >&2
  exit 1
fi

cat > "$hook_path" <<'HOOK'
#!/bin/sh
# prefetchguard commit-message hook
repo_root=$(git rev-parse --show-toplevel) || exit 1
exec "$repo_root/scripts/check-commit-message.sh" "$1"
HOOK
chmod +x "$hook_path"
echo "installed prefetchguard commit-msg hook at $hook_path"
