#!/usr/bin/env bash
# Decides whether the mock check runs on a PR, and finds the mock. Prints
# run=true|false, mock=<path> and reason=... (also to GITHUB_OUTPUT).
#
# Run from the app's checkout. Environment: TRUSTED (from trust.sh merge),
# SERVE (the app's mock_check.serve), LABELS (comma list), BODY (the PR body).
# Always exits 0.
set -euo pipefail

TRUSTED=${TRUSTED:-false}
SERVE=${SERVE:-}
LABELS=${LABELS:-}
BODY=${BODY:-}

run=false
mock=""
reason=""
issue=$(grep -oiE '(close[sd]?|fix(e[sd])?|resolve[sd]?) #[0-9]+' <<<"$BODY" | head -1 | grep -oE '[0-9]+' || true)

if [ "$TRUSTED" != "true" ]; then
  reason="not a trusted PR"
elif [ -z "$SERVE" ]; then
  reason="the app has no mock_check.serve setting"
elif [[ ",$LABELS," == *",small,"* ]]; then
  reason="small PRs skip the mock check"
elif [ -z "$issue" ]; then
  reason="the PR closes no issue"
else
  mock=$(find docs/specs -maxdepth 1 -name "$issue-*.mock.html" 2>/dev/null | sort | head -1)
  if [ -z "$mock" ]; then
    reason="spec for #$issue has no mock file"
  else
    run=true
    reason="checking #$issue against $mock"
  fi
fi

echo "run=$run"
echo "mock=$mock"
echo "reason=$reason"
if [ -n "${GITHUB_OUTPUT:-}" ]; then
  {
    echo "run=$run"
    echo "mock=$mock"
    echo "reason=$reason"
  } >> "$GITHUB_OUTPUT"
fi
if [ -n "${GITHUB_STEP_SUMMARY:-}" ]; then
  echo "### Mock check: $reason" >> "$GITHUB_STEP_SUMMARY"
fi
