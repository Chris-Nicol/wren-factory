#!/usr/bin/env bash
# Finds changes to the factory's own rules and checks, which always wait for
# the director, whatever the PR's size: .github/, any CLAUDE.md, the `scripts`
# in a package.json (they are what the checks run), and the app's gate.ask
# paths.
#
#   kit/ask.sh BASE HEAD
#
# Environment: ASK, a regular expression for the app's extra paths (may be
# empty); KIT_BUMP, true when the PR only moves the kit pins (never asks);
# LABELS, the PR's labels as a comma list; DIRECTOR. Prints, and writes to
# GITHUB_OUTPUT when set: asks=true|false, reason, and comment (empty unless
# the director needs telling, which is once: while the PR has no
# `settings changed` label). Always exits 0.
set -euo pipefail

BASE=${1:?base}
HEAD=${2:?head}
ASK=${ASK:-}
KIT_BUMP=${KIT_BUMP:-false}
LABELS=${LABELS:-}
DIRECTOR=${DIRECTOR:-the director}
ALWAYS='^\.github/|(^|/)CLAUDE\.md$'

scripts_at() { # commit, path; unreadable JSON never equals anything
  git show "$1:$2" 2>/dev/null | jq -cS '.scripts // {}' 2>/dev/null || echo "unreadable at $1"
}

found=()
if [ "$KIT_BUMP" != "true" ]; then
  from=$(git merge-base "$BASE" "$HEAD")
  while IFS= read -r path; do
    [ -z "$path" ] && continue
    if [[ "$path" =~ $ALWAYS ]] || { [ -n "$ASK" ] && [[ "$path" =~ $ASK ]]; }; then
      found+=("$path")
    elif [[ "$path" =~ (^|/)package\.json$ ]] && [ "$(scripts_at "$from" "$path")" != "$(scripts_at "$HEAD" "$path")" ]; then
      found+=("$path (scripts)")
    fi
  done < <(git -c core.quotePath=false diff --name-only --no-renames "$BASE...$HEAD")
fi

asks=false
reason=""
comment=""
if [ ${#found[@]} -gt 0 ]; then
  asks=true
  list=$(printf '%s, ' "${found[@]}")
  list=${list%, }
  reason="changes the factory's rules or checks: $list"
  if [[ ",$LABELS," != *",settings changed,"* ]]; then
    comment="This PR changes the factory's own rules or checks: $list. That always waits for $DIRECTOR, whatever the size."
  fi
fi

out=$(printf 'asks=%s\nreason=%s\ncomment=%s\n' "$asks" "$reason" "$comment")
echo "$out"
if [ -n "${GITHUB_OUTPUT:-}" ]; then
  echo "$out" >> "$GITHUB_OUTPUT"
fi
