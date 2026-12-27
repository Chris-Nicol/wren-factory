#!/usr/bin/env bash
# Checks that a build which pushed work also opened its PR, and moves the issue
# from `stage: ready` to `stage: review` if the build didn't.
#
#   kit/finish.sh [--final]
#
# The loop is told to do both itself, but an agent can finish without them.
# It must open the PR with the Claude app's token (a PR opened with the
# workflow's own token starts no CI), so this never opens one. It prints
# missing=true, and the workflow sends an agent back to open it. With --final
# a PR that is still missing fails the build.
#
# Environment: NUMBER (the issue), BRANCH (the build's branch, may be empty),
# GH_TOKEN and GITHUB_REPOSITORY. Prints missing=true|false, also to
# GITHUB_OUTPUT.
set -euo pipefail

: "${NUMBER:?}" "${GITHUB_REPOSITORY:?}"
BRANCH=${BRANCH:-}
REPO=$GITHUB_REPOSITORY

finish() { # missing, line for the summary
  echo "missing=$1"
  if [ -n "${GITHUB_OUTPUT:-}" ]; then echo "missing=$1" >> "$GITHUB_OUTPUT"; fi
  echo "$2"
  if [ -n "${GITHUB_STEP_SUMMARY:-}" ]; then echo "$2" >> "$GITHUB_STEP_SUMMARY"; fi
}

# A build that stopped to ask pushes nothing, and the action removes its branch.
ahead=0
if [ -n "$BRANCH" ]; then
  if ! ahead=$(gh api "repos/$REPO/compare/next...$BRANCH" --jq .ahead_by 2>&1); then
    if [[ "$ahead" != *"HTTP 404"* ]]; then echo "$ahead" >&2; exit 1; fi
    ahead=0
  fi
fi
if [ "$ahead" -eq 0 ]; then
  finish false "Nothing was pushed for #$NUMBER, so there is no PR to open."
  exit 0
fi

pr=$(gh api "repos/$REPO/pulls?state=all&head=${REPO%%/*}:$BRANCH" --jq '.[0].number // empty')
if [ -z "$pr" ]; then
  finish true "The build for #$NUMBER is pushed to $BRANCH but has no PR."
  if [ "${1:-}" = "--final" ]; then
    echo "::error::The build is finished and pushed to $BRANCH, but its PR wasn't opened. Open it by hand; don't rerun the build."
    exit 1
  fi
  exit 0
fi

labels=$(gh api "repos/$REPO/issues/$NUMBER" --jq '[.labels[].name] | join("|")')
if [[ "|$labels|" == *"|stage: ready|"* ]]; then
  gh api "repos/$REPO/issues/$NUMBER/labels" -f "labels[]=stage: review" >/dev/null
  gh api -X DELETE "repos/$REPO/issues/$NUMBER/labels/stage%3A%20ready" >/dev/null
fi
finish false "#$NUMBER is built in PR #$pr."
