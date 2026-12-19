#!/usr/bin/env bash
# Decides whether a pull request is small enough to merge into `next` without
# the director.
#
#   kit/gate.sh BASE HEAD
#
# Limits come from the environment: MAX_FILES (default 5), MAX_LINES (default
# 300) and PROTECTED, a regular expression for paths that always need the
# director. Prints small=true|false, reason=..., files=N and lines=N, and
# writes them to GITHUB_OUTPUT when that is set. Always exits 0.
set -euo pipefail

BASE=${1:?base}
HEAD=${2:?head}
MAX_FILES=${MAX_FILES:-5}
MAX_LINES=${MAX_LINES:-300}
PROTECTED=${PROTECTED:-}

reasons=()
files=0
lines=0

while IFS=$'\t' read -r added deleted path; do
  [ -z "${path:-}" ] && continue
  files=$((files + 1))
  if [ -n "$PROTECTED" ] && [[ "$path" =~ $PROTECTED ]]; then
    reasons+=("touches $path")
  fi
  if [ "$added" = "-" ]; then
    reasons+=("binary file $path")
  else
    lines=$((lines + added + deleted))
  fi
done < <(git diff --numstat --no-renames "$BASE...$HEAD")

if [ "$files" -eq 0 ]; then
  reasons+=("no changes")
fi
if [ "$files" -gt "$MAX_FILES" ]; then
  reasons+=("$files files changed (limit $MAX_FILES)")
fi
if [ "$lines" -gt "$MAX_LINES" ]; then
  reasons+=("$lines lines changed (limit $MAX_LINES)")
fi

if [ ${#reasons[@]} -eq 0 ]; then
  small=true
  reason="$files files, $lines lines, nothing protected"
else
  small=false
  reason=$(printf '%s; ' "${reasons[@]}")
  reason=${reason%; }
fi

out=$(printf 'small=%s\nreason=%s\nfiles=%s\nlines=%s\n' "$small" "$reason" "$files" "$lines")
echo "$out"
if [ -n "${GITHUB_OUTPUT:-}" ]; then
  echo "$out" >> "$GITHUB_OUTPUT"
fi
