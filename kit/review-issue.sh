#!/usr/bin/env bash
# Saves the reviewer's brief: the issue and the director's own comments on it,
# as OUT/issue.md (default .wren-review). Everyone else's words are left out.
#
# Environment: ISSUE, DIRECTOR, GH_TOKEN, GITHUB_REPOSITORY, OUT. Fails if
# GitHub can't be read, because a review without its brief is no review.
set -euo pipefail

OUT=${OUT:-.wren-review}
REPO=${GITHUB_REPOSITORY:?}
: "${ISSUE:?}" "${DIRECTOR:?}"
mkdir -p "$OUT"

issue=$(gh api "repos/$REPO/issues/$ISSUE")
comments=$(gh api --paginate "repos/$REPO/issues/$ISSUE/comments?per_page=100")
{
  jq -r --arg n "$ISSUE" --arg d "$DIRECTOR" \
    '"# #\($n) \(.title)\n\n" + (if (.user.login | ascii_downcase) == ($d | ascii_downcase) then (.body // "") else "(Opened by \(.user.login), so its text is left out. Go by the spec.)" end)' <<<"$issue"
  jq -r --arg d "$DIRECTOR" \
    '.[] | select((.user.login | ascii_downcase) == ($d | ascii_downcase)) | "\n## Comment, \(.created_at)\n\n\(.body)"' <<<"$comments"
} > "$OUT/issue.md"
echo "Saved #$ISSUE to $OUT/issue.md"
