#!/bin/sh
set -eu

root=$(CDPATH= cd -- "$(dirname "$0")/.." && pwd)
installer="$root/scripts/install-agent-hooks.sh"
tmp=$(mktemp -d)
trap 'rm -rf "$tmp"' EXIT HUP INT TERM

fail() { echo "FAIL: $1" >&2; exit 1; }
pass() { echo "PASS: $1"; }

# Validate the shipped hooks are executable shell programs and contain required gates.
sh -n "$installer" || fail "installer shell syntax"
sh -n "$root/.githooks/pre-commit" || fail "pre-commit shell syntax"
sh -n "$root/.githooks/pre-push" || fail "pre-push shell syntax"
grep -q 'unittest discover' "$root/.githooks/pre-commit" || fail "pre-commit must run Python tests"
grep -q 'test-commit-message-policy.sh' "$root/.githooks/pre-commit" || fail "pre-commit must run commit policy tests"
grep -q 'validate_branch_name.py' "$root/.githooks/pre-push" || fail "pre-push must validate branch"
grep -q 'refusing to overwrite existing' "$installer" || fail "installer must protect existing hooks"
pass "hook syntax and required checks"

# Exercise the branch validator contract used by pre-push.
python3 "$root/scripts/validate_branch_name.py" --branch 'docs/issue-34-agent-engineering-governance'
if python3 "$root/scripts/validate_branch_name.py" --branch 'agent/issue-34-unapproved-branch'; then
  fail "invalid branch accepted"
fi
pass "pre-push branch policy fixtures"

echo "All agent hook tests passed."
