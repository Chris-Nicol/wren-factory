#!/usr/bin/env bash
# Decides whether the pre-ask reviewer runs on a PR, and finds its issue and
# spec. Prints run=true|false, issue=<n>, spec=<path> and reason=... (also to
# GITHUB_OUTPUT).
#
# Run from the app's checkout. Environment: TRUSTED (from trust.sh merge),
# SERVE (the app's review.serve), SIZE (the gate's measured size), LABELS
# (comma list), BODY (the PR body), HEAD_MESSAGE (the head commit's message),
# HEAD_SHA and REVIEWED (the short commit the reviewer's comment last checked).
# Always exits 0.
set -euo pipefail

TRUSTED=${TRUSTED:-false}
SERVE=${SERVE:-}
SIZE=${SIZE:-}
LABELS=${LABELS:-}
BODY=${BODY:-}
HEAD_MESSAGE=${HEAD_MESSAGE:-}
HEAD_SHA=${HEAD_SHA:-}
REVIEWED=${REVIEWED:-}

run=false
spec=""
reason=""
issue=$(grep -oiE '(close[sd]?|fix(e[sd])?|resolve[sd]?) #[0-9]+' <<<"$BODY" | head -1 | grep -oE '[0-9]+' || true)

if [ "$TRUSTED" != "true" ]; then
  reason="not a trusted PR"
elif [ -z "$SERVE" ]; then
  reason="the app has no review.serve setting"
elif [ "$SIZE" = "small" ] || [[ ",$LABELS," == *",small,"* ]]; then
  reason="small PRs skip the reviewer"
elif [ -z "$SIZE" ]; then
  reason="the gate didn't measure the PR"
elif grep -qiE '^Wren-Review: ' <<<"$HEAD_MESSAGE"; then
  reason="the head commit is the reviewer's own fix"
elif [ -n "$REVIEWED" ] && [ -n "$HEAD_SHA" ] && [[ "$HEAD_SHA" == "$REVIEWED"* ]]; then
  reason="already reviewed at ${HEAD_SHA:0:7}"
elif [ -z "$issue" ]; then
  reason="the PR closes no issue"
else
  spec=$(find docs/specs -maxdepth 1 -name "$issue-*.md" ! -name '*.mock.*' 2>/dev/null | sort | head -1)
  run=true
  reason="reviewing #$issue against ${spec:-the issue (no spec file)}"
fi

echo "run=$run"
echo "issue=$issue"
echo "spec=$spec"
echo "reason=$reason"
if [ -n "${GITHUB_OUTPUT:-}" ]; then
  {
    echo "run=$run"
    echo "issue=$issue"
    echo "spec=$spec"
    echo "reason=$reason"
  } >> "$GITHUB_OUTPUT"
fi
if [ -n "${GITHUB_STEP_SUMMARY:-}" ]; then
  echo "### Pre-ask reviewer: $reason" >> "$GITHUB_STEP_SUMMARY"
fi
