#!/usr/bin/env bash
# Decides whether the pre-ask reviewer runs on a PR, and finds its issue and
# spec. Prints run=true|false, issue=<n>, spec=<path>, base_sha=<the commit the
# PR branched from> and reason=... (also to GITHUB_OUTPUT). The base is fixed here
# so the diff stays whole if the PR merges while the review runs.
#
# Run from the app's checkout. Environment: TRUSTED (from trust.sh merge),
# SERVE (the app's review.serve), SIZE (the gate's measured size, whatever the
# PR's `small` label says), TESTS_CHANGED (true when the reviewer has changed
# tests to judge, which a small PR needs too), BASE_REF, BODY (the PR body), HEAD_SHA and REVIEWED (the commit the reviewer last gave a verdict
# on; an unfinished review leaves it empty, so it runs again).
# Always exits 0.
set -euo pipefail

TRUSTED=${TRUSTED:-false}
SERVE=${SERVE:-}
SIZE=${SIZE:-}
BODY=${BODY:-}
HEAD_SHA=${HEAD_SHA:-}
REVIEWED=${REVIEWED:-}
BASE_REF=${BASE_REF:-}
TESTS_CHANGED=${TESTS_CHANGED:-}

run=false
spec=""
base_sha=""
if [ -n "$BASE_REF" ] && [ -n "$HEAD_SHA" ]; then
  base_sha=$(git merge-base "origin/$BASE_REF" "$HEAD_SHA" 2>/dev/null || true)
fi
reason=""
issue=$(grep -oiE '(close[sd]?|fix(e[sd])?|resolve[sd]?) #[0-9]+' <<<"$BODY" | head -1 | grep -oE '[0-9]+' || true)

if [ "$TRUSTED" != "true" ]; then
  reason="not a trusted PR"
elif [ -z "$SERVE" ]; then
  reason="the app has no review.serve setting"
elif [ "$SIZE" = "small" ] && [ "$TESTS_CHANGED" != "true" ]; then
  reason="small PRs skip the reviewer"
elif [ -z "$SIZE" ]; then
  reason="the gate didn't measure the PR"
elif [ -n "$REVIEWED" ] && [ -n "$HEAD_SHA" ] && [[ "$HEAD_SHA" == "$REVIEWED"* ]]; then
  reason="already reviewed at ${HEAD_SHA:0:7}"
elif [ -n "$base_sha" ] && [ "$base_sha" = "$HEAD_SHA" ]; then
  reason="already merged into $BASE_REF, so there is nothing left to check"
elif [ -z "$issue" ]; then
  reason="the PR closes no issue"
else
  spec=$(find docs/specs -maxdepth 1 -name "$issue-*.md" ! -name '*.mock.*' 2>/dev/null | sort | head -1 || true)
  run=true
  reason="reviewing #$issue against ${spec:-the issue (no spec file)}"
fi

echo "run=$run"
echo "issue=$issue"
echo "spec=$spec"
echo "base_sha=$base_sha"
echo "reason=$reason"
if [ -n "${GITHUB_OUTPUT:-}" ]; then
  {
    echo "run=$run"
    echo "issue=$issue"
    echo "spec=$spec"
    echo "base_sha=$base_sha"
    echo "reason=$reason"
  } >> "$GITHUB_OUTPUT"
fi
if [ -n "${GITHUB_STEP_SUMMARY:-}" ]; then
  echo "### Pre-ask reviewer: $reason" >> "$GITHUB_STEP_SUMMARY"
fi
