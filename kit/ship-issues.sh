#!/usr/bin/env bash
# Closes the issues a release ships and labels them `stage: shipped`.
#
#   kit/ship-issues.sh BASE_SHA HEAD_SHA [--dry-run]
#
# GitHub's "Closes #n" only fires when a PR merges into the default branch, and build
# PRs merge into `next`. So the Release workflow runs this after main fast-forwards:
# it finds every PR merged into `next` with a commit in BASE..HEAD, reads the issues
# its body closes (close/closes/closed, fix/fixes/fixed, resolve/resolves/resolved),
# swaps any `stage: …` label for `stage: shipped`, comments, and closes the issue.
# "Refs #n" is not a closing keyword, so spec PRs leave their issue open. A `roadmap`
# parent is never closed by a PR that names it: ship-parents.sh, run at the end, closes
# each parent whose last child has now shipped.
#
# Needs gh with a token that can write issues (GH_TOKEN), run inside the repo.
# Safe to re-run: issues already closed with `stage: shipped` are left alone, and an
# issue someone closed by hand only gets its label fixed.
set -euo pipefail

BASE=${1:?base sha}
HEAD=${2:?head sha}
DRY_RUN=${3:-}
REPO=${GITHUB_REPOSITORY:-$(gh repo view --json nameWithOwner -q .nameWithOwner)}
RELEASE_LINK=""
if [ -n "${GITHUB_RUN_ID:-}" ]; then
  RELEASE_LINK=" ([release run](${GITHUB_SERVER_URL}/${REPO}/actions/runs/${GITHUB_RUN_ID}))"
fi

run() {
  if [ "$DRY_RUN" = "--dry-run" ]; then echo "  would run: $*"; else "$@" >/dev/null; fi
}

# PRs merged into next that have a commit in the release.
prs=$(
  for sha in $(git rev-list "$BASE..$HEAD"); do
    gh api "repos/$REPO/commits/$sha/pulls" \
      -q '.[] | select(.merged_at != null and .base.ref == "next") | .number'
  done | sort -un
)

# Issues those PRs close, with the PR that closes each.
declare -A closed_by=()
for pr in $prs; do
  body=$(gh api "repos/$REPO/pulls/$pr" -q '.body // ""')
  for n in $(grep -oiE '\b(close[sd]?|fix(e[sd])?|resolve[sd]?):?[[:space:]]+#[0-9]+' <<<"$body" | grep -oE '[0-9]+$' || true); do
    closed_by[$n]=${closed_by[$n]:-$pr}
  done
done

shipped=()
for n in $(printf '%s\n' "${!closed_by[@]}" | sort -n); do
  pr=${closed_by[$n]}
  IFS=$'\t' read -r state is_pr labels < <(gh api "repos/$REPO/issues/$n" \
    -q '[.state, (.pull_request != null), ([.labels[].name] | join("|"))] | @tsv')
  if [ "$is_pr" = "true" ]; then continue; fi
  if [[ "|$labels|" == *"|roadmap|"* ]]; then
    echo "#$n is a roadmap parent: it closes with its last build issue, not with a PR"
    continue
  fi
  if [ "$state" = "closed" ] && [[ "|$labels|" == *"|stage: shipped|"* ]]; then
    echo "#$n already shipped"
    continue
  fi
  echo "#$n shipped by #$pr"
  IFS='|' read -ra names <<<"$labels"
  for label in "${names[@]}"; do
    if [[ "$label" == "stage: "* && "$label" != "stage: shipped" ]]; then
      run gh api -X DELETE "repos/$REPO/issues/$n/labels/$(jq -rn --arg l "$label" '$l|@uri')"
    fi
  done
  run gh api "repos/$REPO/issues/$n/labels" -f "labels[]=stage: shipped"
  if [ "$state" = "open" ]; then
    run gh api "repos/$REPO/issues/$n/comments" -f "body=Shipped: #$pr is live on main${RELEASE_LINK}."
    run gh api -X PATCH "repos/$REPO/issues/$n" -f state=closed -f state_reason=completed
  fi
  shipped+=("#$n")
done

if [ -n "${GITHUB_STEP_SUMMARY:-}" ]; then
  if [ ${#shipped[@]} -gt 0 ]; then
    echo "**Issues shipped and closed:** ${shipped[*]}" >>"$GITHUB_STEP_SUMMARY"
  else
    echo "No issues to close in this release." >>"$GITHUB_STEP_SUMMARY"
  fi
fi

# main has already moved, so a parent that can't be closed never fails the release. The
# orchestrator's next sweep runs the same script.
if ! "$(dirname "$0")/ship-parents.sh" ${DRY_RUN:+--dry-run} "${shipped[@]#\#}"; then
  echo "::warning::Couldn't check the roadmap parents. The next sweep will."
fi
