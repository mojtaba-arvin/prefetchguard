#!/bin/sh
set -eu

repo_root=$(CDPATH= cd -- "$(dirname "$0")/.." && pwd)
git_dir=$(git -C "$repo_root" rev-parse --git-dir)
case "$git_dir" in
  /*) ;;
  *) git_dir="$repo_root/$git_dir" ;;
esac
hooks_dir="$git_dir/hooks"
mkdir -p "$hooks_dir"

# Preflight every target before writing anything, so a conflict cannot leave a
# partially installed hook set.
for name in pre-commit pre-push; do
  source="$repo_root/.githooks/$name"
  target="$hooks_dir/$name"
  marker="prefetchguard managed $name hook"
  [ -f "$source" ] || { echo "missing hook source: $source" >&2; exit 1; }
  if [ -e "$target" ] && ! grep -Fq "$marker" "$target"; then
    echo "refusing to overwrite existing $name hook: $target" >&2
    echo "merge the invocation of .githooks/$name into the existing hook manually" >&2
    exit 1
  fi
done

for name in pre-commit pre-push; do
  source="$repo_root/.githooks/$name"
  target="$hooks_dir/$name"
  marker="prefetchguard managed $name hook"
  if [ -e "$target" ]; then
    echo "$name hook already installed"
  else
    cp "$source" "$target"
    chmod +x "$target"
    echo "installed $name hook at $target"
  fi
done
