#!/usr/bin/env bash
# Reads the reviewer's verdict on a PR from its newest review comment. An
# older pass never stands in for a newer review that didn't finish.
#
#   kit/review-read.sh PR
#
# Prints sha=<full commit> and verdict=ready|fixed|asks (also to
# GITHUB_OUTPUT); both empty when there is no review or it didn't finish. Only
# a comment by the workflow's own account counts, so a build can't write its
# own pass. Environment: GH_TOKEN, GITHUB_REPOSITORY. Exits 1 if GitHub can't
# be read.
set -euo pipefail

PR=${1:?pull request number}
bodies=$(gh api --paginate "repos/${GITHUB_REPOSITORY:?}/issues/$PR/comments?per_page=100" \
  --jq '.[] | select(.user.login == "github-actions[bot]" and (.body | startswith("<!-- wren-review -->"))) | "|" + (.body | split("\n")[1] // "")')
# Every line starts with a bar, so a newest review with no verdict line still
# counts as the newest.
line=$(tail -1 <<<"$bodies")
line=${line#|}

sha=""
verdict=""
if [[ "$line" =~ ^\<!--\ wren-review-verdict:\ (ready|fixed|asks)\ ([0-9a-f]{40})\ --\>$ ]]; then
  verdict=${BASH_REMATCH[1]}
  sha=${BASH_REMATCH[2]}
fi

out=$(printf 'sha=%s\nverdict=%s\n' "$sha" "$verdict")
echo "$out"
if [ -n "${GITHUB_OUTPUT:-}" ]; then
  echo "$out" >> "$GITHUB_OUTPUT"
fi
