#!/bin/sh
set -eu

root=$(CDPATH= cd -- "$(dirname "$0")/.." && pwd)
validator="$root/scripts/check-commit-message.sh"
tmp=$(mktemp -d)
trap 'rm -rf "$tmp"' EXIT HUP INT TERM

pass() { echo "PASS: $1"; }
fail() { echo "FAIL: $1" >&2; exit 1; }

printf '%s\n' 'feat(core): add predictive prefetch guard' > "$tmp/valid"
"$validator" "$tmp/valid" && pass "valid commit subject" || fail "valid commit subject"

exact_summary=$(awk 'BEGIN { for (i=0; i<88; i++) printf "a" }')
printf 'feat(core): %s\n' "$exact_summary" > "$tmp/exact-limit"
"$validator" "$tmp/exact-limit" && pass "accept exactly 100 characters" || fail "accept exactly 100 characters"

printf '%s\n' 'chore: updates' > "$tmp/vague"
if "$validator" "$tmp/vague"; then fail "reject vague summary"; else pass "reject vague summary"; fi

printf '%s\n' 'fix: preserve request provenance' > "$tmp/no-scope"
"$validator" "$tmp/no-scope" && pass "scope is optional" || fail "scope is optional"

printf '%s\n' 'Feat(core): add predictive prefetch guard' > "$tmp/uppercase"
if "$validator" "$tmp/uppercase"; then fail "reject uppercase type"; else pass "reject uppercase type"; fi

printf '%s\n' 'feat(core): Add predictive prefetch guard' > "$tmp/uppercase-summary"
if "$validator" "$tmp/uppercase-summary"; then fail "reject uppercase summary"; else pass "reject uppercase summary"; fi

printf '%s\n' 'feat(core): add predictive prefetch guard.' > "$tmp/period"
if "$validator" "$tmp/period"; then fail "reject trailing period"; else pass "reject trailing period"; fi

long_subject="feat(core): $(awk 'BEGIN { for (i=0; i<100; i++) printf "a" }')"
printf '%s\n' "$long_subject" > "$tmp/long"
if "$validator" "$tmp/long"; then fail "reject subject over 100 characters"; else pass "reject subject over 100 characters"; fi

printf '%s\n' 'feat(api)!: remove the legacy response field' > "$tmp/breaking-no-footer"
if "$validator" "$tmp/breaking-no-footer"; then fail "require breaking footer"; else pass "require breaking footer"; fi

printf '%s\n' 'feat(api)!: remove the legacy response field' '' 'BREAKING CHANGE: clients must read the replacement field' > "$tmp/breaking"
"$validator" "$tmp/breaking" && pass "accept non-empty breaking footer" || fail "accept non-empty breaking footer"

"$validator" --subject 'fix(api): preserve request provenance' && pass "accept PR title" || fail "accept PR title"
if "$validator" --subject 'quick fix' ; then fail "reject invalid PR title"; else pass "reject invalid PR title"; fi

# Model a multi-commit PR: the second item is deliberately not the head.
printf '%s\n' 'feat(core): add request prefetch' > "$tmp/commit-1"
printf '%s\n' 'work in progress' > "$tmp/commit-2"
"$validator" "$tmp/commit-1" && pass "accept valid first PR commit" || fail "accept valid first PR commit"
if "$validator" "$tmp/commit-2"; then fail "reject invalid non-head PR commit"; else pass "reject invalid non-head PR commit"; fi

workflow="$root/.github/workflows/pr-gate.yml"
grep -q 'github.paginate' "$workflow" || fail "workflow must paginate all PR commits"
grep -q 'needs: \[commit-message-policy\]' "$workflow" || fail "aggregate gate must depend on commit-message-policy"
grep -q 'if: always()' "$workflow" || fail "aggregate gate must run to propagate failures"
grep -q 'PR_TITLE:' "$workflow" || fail "PR title must enter through an environment variable"
grep -q 'expectFailure' "$workflow" || fail "workflow must exercise negative fixtures"
grep -q 'invalid non-head commit' "$workflow" || fail "workflow must test a non-head commit failure"
pass "PR workflow pagination, safe title input, aggregate dependency, and negative fixtures"

echo "All commit-message policy tests passed."
