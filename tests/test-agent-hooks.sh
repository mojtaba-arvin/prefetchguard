#!/bin/sh
set -eu

root=$(CDPATH= cd -- "$(dirname "$0")/.." && pwd)
tmp=$(mktemp -d)
trap 'rm -rf "$tmp"' EXIT HUP INT TERM

fail() { echo "FAIL: $1" >&2; exit 1; }
pass() { echo "PASS: $1"; }

# Validate shell syntax and the policy gates shipped in the hooks.
sh -n "$root/scripts/install-agent-hooks.sh" || fail "installer shell syntax"
sh -n "$root/.githooks/pre-commit" || fail "pre-commit shell syntax"
sh -n "$root/.githooks/pre-push" || fail "pre-push shell syntax"
grep -q 'unittest discover' "$root/.githooks/pre-commit" || fail "pre-commit must run Python tests"
grep -q 'test-commit-message-policy.sh' "$root/.githooks/pre-commit" || fail "pre-commit must run commit policy tests"
grep -q 'validate_branch_name.py' "$root/.githooks/pre-push" || fail "pre-push must validate branch"
grep -q 'refusing to overwrite existing' "$root/scripts/install-agent-hooks.sh" || fail "installer must protect existing hooks"
pass "hook syntax and required checks"

# Exercise the installer in an isolated temporary Git repository.
make_fixture_repo() {
  destination=$1
  mkdir -p "$destination"
  cp -R "$root/scripts" "$destination/"
  cp -R "$root/.githooks" "$destination/"
  git init -q "$destination"
}

clean_repo="$tmp/clean"
make_fixture_repo "$clean_repo"
sh "$clean_repo/scripts/install-agent-hooks.sh"
[ -x "$clean_repo/.git/hooks/pre-commit" ] || fail "pre-commit hook not installed executable"
[ -x "$clean_repo/.git/hooks/pre-push" ] || fail "pre-push hook not installed executable"
sh sh "$clean_repo/scripts/install-agent-hooks.sh" >/dev/null || fail "installer must be idempotent"
pass "clean install and idempotent reinstall"

# A user-owned hook must be preserved, and preflight must avoid partial writes.
conflict_repo="$tmp/conflict"
make_fixture_repo "$conflict_repo"
printf '%s\n' '#!/bin/sh' 'echo user-owned hook' > "$conflict_repo/.git/hooks/pre-push"
if sh "$conflict_repo/scripts/install-agent-hooks.sh" >/dev/null 2>&1; then
  fail "installer overwrote a pre-existing hook"
fi
grep -q 'user-owned hook' "$conflict_repo/.git/hooks/pre-push" || fail "existing hook content changed"
[ ! -e "$conflict_repo/.git/hooks/pre-commit" ] || fail "installer left a partial installation"
pass "pre-existing hook preservation and atomic preflight"

# Exercise the branch validator contract used by pre-push.
python3 "$root/scripts/validate_branch_name.py" --branch 'docs/issue-34-agent-engineering-governance'
if python3 "$root/scripts/validate_branch_name.py" --branch 'agent/issue-34-unapproved-branch'; then
  fail "invalid branch accepted"
fi
pass "pre-push branch policy fixtures"

echo "All agent hook tests passed."
