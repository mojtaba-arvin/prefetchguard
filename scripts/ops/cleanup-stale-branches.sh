#!/usr/bin/env bash
set -euo pipefail

repo="mojtaba-arvin/prefetchguard"
manifest="docs/operations/branch-cleanup-manifest-2026-12-01.json"

for command in gh jq; do
  command -v "$command" >/dev/null 2>&1 || {
    printf 'Missing required command: %s\n' "$command" >&2
    exit 1
  }
done

gh auth status >/dev/null
test -f "$manifest" || {
  printf 'Manifest not found: %s\n' "$manifest" >&2
  exit 1
}

open_prs="$(gh api "repos/$repo/pulls?state=open&per_page=100" --jq 'length')"
if [[ "$open_prs" != "0" ]]; then
  printf 'STOP: %s open pull request(s); preserve active work and re-audit first.\n' "$open_prs" >&2
  exit 1
fi

expected_before="$(
  {
    jq -r '.candidates[].ref, .supersededBranches[].ref, .preserve[]' "$manifest"
    printf '%s\n' main
  } | LC_ALL=C sort
)"
actual_before="$(gh api "repos/$repo/branches?per_page=100" --jq '.[].name' | LC_ALL=C sort)"
if [[ "$actual_before" != "$expected_before" ]]; then
  diff -u <(printf '%s\n' "$expected_before") <(printf '%s\n' "$actual_before") || true
  printf 'STOP: live branch inventory differs from manifest; no refs deleted.\n' >&2
  exit 1
fi

target_count="$(jq '[.candidates[], .supersededBranches[]] | length' "$manifest")"
preserve_count="$(jq '.preserve | length' "$manifest")"
main_before="$(gh api "repos/$repo/git/ref/heads/main" --jq '.object.sha')"

while IFS=$'\t' read -r tag expected; do
  actual="$(gh api "repos/$repo/git/ref/tags/$tag" --jq '.object.sha')"
  if [[ "$actual" != "$expected" ]]; then
    printf 'STOP: release tag %s moved (expected %s, got %s).\n' "$tag" "$expected" "$actual" >&2
    exit 1
  fi
done < <(jq -r '.releaseTags | to_entries[] | [.key, .value] | @tsv' "$manifest")

while IFS=$'\t' read -r branch expected; do
  actual="$(gh api "repos/$repo/git/ref/heads/$branch" --jq '.object.sha')"
  if [[ "$actual" != "$expected" ]]; then
    printf 'STOP: %s moved (expected %s, got %s); no deletion started.\n' "$branch" "$expected" "$actual" >&2
    exit 1
  fi
done < <(jq -r '.candidates[], .supersededBranches[] | [.ref, .expectedSha] | @tsv' "$manifest")

printf 'Preflight passed: %s exact-SHA targets; %s preserved branches; main=%s\n' "$target_count" "$preserve_count" "$main_before"
read -r -p "Type DELETE to remove exactly these $target_count refs: " confirmation
if [[ "$confirmation" != "DELETE" ]]; then
  printf 'Cancelled; no refs deleted.\n'
  exit 0
fi

while IFS=$'\t' read -r branch expected; do
  actual="$(gh api "repos/$repo/git/ref/heads/$branch" --jq '.object.sha')"
  if [[ "$actual" != "$expected" ]]; then
    printf 'STOP: %s moved immediately before deletion (expected %s, got %s).\n' "$branch" "$expected" "$actual" >&2
    exit 1
  fi
  gh api --method DELETE "repos/$repo/git/refs/heads/$branch"
done < <(jq -r '.candidates[], .supersededBranches[] | [.ref, .expectedSha] | @tsv' "$manifest")

expected_after="$(
  {
    jq -r '.preserve[]' "$manifest"
    printf '%s\n' main
  } | LC_ALL=C sort
)"
actual_after="$(gh api "repos/$repo/branches?per_page=100" --jq '.[].name' | LC_ALL=C sort)"
if [[ "$actual_after" != "$expected_after" ]]; then
  diff -u <(printf '%s\n' "$expected_after") <(printf '%s\n' "$actual_after") || true
  printf 'POSTCONDITION FAILED: branch inventory is not exactly %s preserved refs + main.\n' "$preserve_count" >&2
  exit 1
fi

main_after="$(gh api "repos/$repo/git/ref/heads/main" --jq '.object.sha')"
if [[ "$main_before" != "$main_after" ]]; then
  printf 'POSTCONDITION FAILED: main moved from %s to %s.\n' "$main_before" "$main_after" >&2
  exit 1
fi
while IFS=$'\t' read -r tag expected; do
  actual="$(gh api "repos/$repo/git/ref/tags/$tag" --jq '.object.sha')"
  if [[ "$actual" != "$expected" ]]; then
    printf 'POSTCONDITION FAILED: release tag %s moved.\n' "$tag" >&2
    exit 1
  fi
done < <(jq -r '.releaseTags | to_entries[] | [.key, .value] | @tsv' "$manifest")

printf 'Verified: exactly %s preserved branches + main remain; main and release tags unchanged.\n' "$preserve_count"
