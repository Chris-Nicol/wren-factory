#!/usr/bin/env bash
# Posts the mock check's findings as one comment on the PR, replacing the
# check's earlier comment, and prints differences=N (also to GITHUB_OUTPUT).
#
# Environment: PR, MOCK, RUN_URL, GH_TOKEN, GITHUB_REPOSITORY. Reads
# .wren-mock/findings.md (or FINDINGS). DRY_RUN=1 prints the comment instead.
set -euo pipefail

FINDINGS=${FINDINGS:-.wren-mock/findings.md}
MARK='<!-- wren-mock-check -->'

if [ -s "$FINDINGS" ]; then
  differences=$(head -1 "$FINDINGS" | grep -oE '[0-9]+' | head -1 || true)
  details=$(tail -n +2 "$FINDINGS")
else
  differences=""
  details="The comparison wrote no findings. See the run for the pictures."
fi

if [ "$differences" = "0" ]; then
  headline="**Mock check: matches the signed-off mock.**"
elif [ -n "$differences" ]; then
  headline="**Mock check: $differences differences from the signed-off mock.**"
else
  headline="**Mock check: couldn't count the differences.**"
fi

body="$MARK
$headline

Mock: \`${MOCK:-unknown}\`. Pictures of both are in the [run's mock-check artifact](${RUN_URL:-}).

$details"

echo "differences=$differences"
if [ -n "${GITHUB_OUTPUT:-}" ]; then echo "differences=$differences" >> "$GITHUB_OUTPUT"; fi

if [ "${DRY_RUN:-}" = 1 ]; then
  printf '%s\n' "$body"
  exit 0
fi

: "${PR:?}" "${GITHUB_REPOSITORY:?}"
old=$(gh api "repos/$GITHUB_REPOSITORY/issues/$PR/comments?per_page=100" \
  --jq "[.[] | select(.body | startswith(\"$MARK\"))][0].id // empty")
if [ -n "$old" ]; then
  gh api -X PATCH "repos/$GITHUB_REPOSITORY/issues/comments/$old" -f body="$body" >/dev/null
else
  gh api "repos/$GITHUB_REPOSITORY/issues/$PR/comments" -f body="$body" >/dev/null
fi
