#!/usr/bin/env bash
# Finds tests a pull request changes or deletes that were already on the base
# branch, so a build can't pass its own checks by rewriting them. New tests are
# fine; editing, renaming or deleting an existing one needs a judge: the
# director or, where the app sets gate.changed_tests: reviewer and the PR closes
# an issue the reviewer can check it against, the pre-ask reviewer.
#
#   kit/tests.sh BASE HEAD
#
# Environment: TESTS, a regular expression for test paths (the default covers
# __tests__/, tests/, test/, e2e/, spec/ folders and *.test.*, *.spec.*,
# *_test.* files); LABELS, the PR's labels as a comma list; DIRECTOR;
# CHANGED_TESTS, the app's setting; BODY, the PR body. Prints, and writes to
# GITHUB_OUTPUT when set: changed=true|false, judge=director|reviewer (empty
# when nothing changed), tests (comma list), reason, and comment (empty unless
# the director needs telling, which is once: while the PR has no `tests changed`
# label). Always exits 0.
set -euo pipefail

HERE=$(cd "$(dirname "$0")" && pwd)

BASE=${1:?base}
HEAD=${2:?head}
TESTS=${TESTS:-'(^|/)(__tests__|tests?|e2e|spec)/|\.(test|spec)\.[^/]+$|_test\.[^/]+$'}
LABELS=${LABELS:-}
DIRECTOR=${DIRECTOR:-the director}
CHANGED_TESTS=${CHANGED_TESTS:-director}
BODY=${BODY:-}

found=()
# Every entry but A (added) names a path that was on the base. A rename shows
# as a delete and an add, since renames are off.
while IFS=$'\t' read -r status path _; do
  [ -z "${path:-}" ] && continue
  case "$status" in A*) continue ;; esac
  if [[ "$path" =~ $TESTS ]]; then found+=("$path"); fi
# Unquoted, so a test with a non-ASCII name is still seen as a test.
done < <(git -c core.quotePath=false diff --name-status --no-renames "$BASE...$HEAD")

changed=false
judge=""
tests=""
reason=""
comment=""
if [ ${#found[@]} -gt 0 ]; then
  changed=true
  tests=$(IFS=,; echo "${found[*]}")
  list=$(printf '%s, ' "${found[@]}")
  list=${list%, }
  reason="changes existing tests: $list"
  judge=director
  if [ "$CHANGED_TESTS" = reviewer ] && [ -n "$("$HERE/closes.sh" <<<"$BODY")" ]; then
    judge=reviewer
    reason="$reason (the reviewer checks them)"
  elif [[ ",$LABELS," != *",tests changed,"* ]]; then
    comment="This PR changes or deletes tests that were already on the base branch: $list. A build mustn't pass its own checks by changing them, so this waits for $DIRECTOR to check each change is intended."
  fi
fi

out=$(printf 'changed=%s\njudge=%s\ntests=%s\nreason=%s\ncomment=%s\n' "$changed" "$judge" "$tests" "$reason" "$comment")
echo "$out"
if [ -n "${GITHUB_OUTPUT:-}" ]; then
  echo "$out" >> "$GITHUB_OUTPUT"
fi
