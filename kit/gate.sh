#!/usr/bin/env bash
# Decides whether a pull request is small enough to merge into `next` without
# the director.
#
#   kit/gate.sh BASE HEAD
#
# Limits come from the environment: MAX_FILES (default 5), MAX_LINES (default
# 300) and PROTECTED, a regular expression for paths that always need the
# director. It also measures the PR's size: big over BIG_FILES files (default
# 20) or BIG_LINES lines (default 1000), counting tests but not lockfiles
# (LOCKFILES, a regular expression for their names); small when it is small;
# medium otherwise. Prints small=true|false, reason=..., files=N, lines=N,
# size=small|medium|big and size_reason=..., and writes them to GITHUB_OUTPUT
# when that is set. Always exits 0.
set -euo pipefail

BASE=${1:?base}
HEAD=${2:?head}
MAX_FILES=${MAX_FILES:-5}
MAX_LINES=${MAX_LINES:-300}
PROTECTED=${PROTECTED:-}
BIG_FILES=${BIG_FILES:-20}
BIG_LINES=${BIG_LINES:-1000}
LOCKFILES=${LOCKFILES:-'(^|/)(package-lock\.json|npm-shrinkwrap\.json|yarn\.lock|pnpm-lock\.yaml|bun\.lockb?|deno\.lock|Cargo\.lock|poetry\.lock|Gemfile\.lock|composer\.lock|go\.sum)$'}

reasons=()
files=0
lines=0
sized_lines=0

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
    if ! [[ "$path" =~ $LOCKFILES ]]; then
      sized_lines=$((sized_lines + added + deleted))
    fi
  fi
# Git quotes a path with a non-ASCII character unless told not to, and a quoted
# path matches no protected pattern.
done < <(git -c core.quotePath=false diff --numstat --no-renames "$BASE...$HEAD")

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

if [ "$files" -gt "$BIG_FILES" ] || [ "$sized_lines" -gt "$BIG_LINES" ]; then
  size=big
  size_reason="$files files, $sized_lines lines without lockfiles (big over $BIG_FILES files or $BIG_LINES lines)"
elif [ "$small" = true ]; then
  size=small
  size_reason=$reason
else
  size=medium
  size_reason="$files files, $sized_lines lines without lockfiles; not small: $reason"
fi

out=$(printf 'small=%s\nreason=%s\nfiles=%s\nlines=%s\nsize=%s\nsize_reason=%s\n' \
  "$small" "$reason" "$files" "$lines" "$size" "$size_reason")
echo "$out"
if [ -n "${GITHUB_OUTPUT:-}" ]; then
  echo "$out" >> "$GITHUB_OUTPUT"
fi
