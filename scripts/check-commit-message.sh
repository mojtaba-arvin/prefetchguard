#!/bin/sh
set -eu

usage() {
  echo "usage: $0 <commit-message-file> | --subject <subject>" >&2
  exit 2
}

subject_only=0
if [ "${1-}" = "--subject" ]; then
  subject_only=1
  [ "$#" -eq 2 ] || usage
  message=$2
  input=$(mktemp)
  trap 'rm -f "$input"' EXIT HUP INT TERM
  printf '%s\n' "$message" > "$input"
else
  [ "$#" -eq 1 ] || usage
  input=$1
  [ -f "$input" ] || { echo "commit message file not found: $input" >&2; exit 2; }
fi

awk -v subject_only="$subject_only" '
NR == 1 {
  if (length($0) == 0) {
    print "error: commit subject is empty" > "/dev/stderr"
    failed = 1
  }
  if (length($0) > 100) {
    print "error: commit subject exceeds 100 characters" > "/dev/stderr"
    failed = 1
  }
  if ($0 !~ /^(feat|fix|docs|test|refactor|perf|ci|build|chore|revert)(\([a-z0-9][a-z0-9-]*\))?!?: [a-z][a-z0-9 -]*$/) {
    print "error: expected a lowercase Conventional Commit header with an allowed type and optional lowercase scope" > "/dev/stderr"
    failed = 1
  }
  if ($0 ~ /\.$/) {
    print "error: commit subject must not end with a period" > "/dev/stderr"
    failed = 1
  }
  summary = substr($0, index($0, ": ") + 2)
  if (summary == "updates" || summary == "work" || summary == "misc" || summary == "fix stuff" || summary == "wip") {
    print "error: commit subject is too vague" > "/dev/stderr"
    failed = 1
  }
  if ($0 ~ /!:/) breaking = 1
  next
}
{
  if ($0 ~ /^BREAKING CHANGE: [^[:space:]].*$/) breaking_footer = 1
}
END {
  if (NR == 0) {
    print "error: commit message is empty" > "/dev/stderr"
    failed = 1
  }
  if (breaking && !subject_only && !breaking_footer) {
    print "error: breaking commit requires a non-empty BREAKING CHANGE: footer" > "/dev/stderr"
    failed = 1
  }
  if (failed) exit 1
}
' "$input"
