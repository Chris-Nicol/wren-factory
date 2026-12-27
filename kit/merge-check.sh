#!/usr/bin/env bash
# The last look before a PR merges itself, from the PR as it is now rather
# than as it was when the run started. Every PR gets it, a kit bump and a small
# PR labelled `small` included: the branch must still be at the commit the
# checks saw, the PR must not be a draft, and neither it nor any issue it
# closes may have a question open for the director. A PR that changes existing
# tests or the factory's rules never merges itself while it carries that label.
#
# After that a kit bump or a small PR labelled `small` goes through on the
# gate's word. Any other PR needs gate.self_merge: medium and, where the
# reviewer is on and it measures medium, a finished review of exactly this
# commit that passed. A PR that changes existing tests needs that review
# whatever its size. Anything missing or unreadable holds the PR; nothing here
# ever counts as a pass by default.
#
# Environment: PR, HEAD_SHA (the commit the checks ran on), SMALL and MERGES
# (the gate's outputs), SIZE (its measured size), TESTS_CHANGED (tests.sh),
# ASKS (ask.sh), KIT_BUMP, SELF_MERGE, REVIEW_ON (the app's review.serve, empty when off),
# NEEDS (the director's label), GH_TOKEN and GITHUB_REPOSITORY. The job needs
# issues: read. Prints ok=true|false and reason (also to GITHUB_OUTPUT).
# Always exits 0.
set -euo pipefail

HERE=$(cd "$(dirname "$0")" && pwd)
REPO=${GITHUB_REPOSITORY:?}
: "${PR:?}" "${HEAD_SHA:?}" "${NEEDS:?}"

finish() { # ok, reason
  printf 'ok=%s\nreason=%s\n' "$1" "$2"
  if [ -n "${GITHUB_OUTPUT:-}" ]; then printf 'ok=%s\nreason=%s\n' "$1" "$2" >> "$GITHUB_OUTPUT"; fi
  if [ -n "${GITHUB_STEP_SUMMARY:-}" ]; then printf '### Merges itself: %s\n%s\n' "$1" "$2" >> "$GITHUB_STEP_SUMMARY"; fi
  exit 0
}
has() { jq -e --arg l "$2" 'any(.labels[]; .name == $l)' <<<"$1" >/dev/null; }

pr=$(gh api "repos/$REPO/pulls/$PR" 2>/dev/null) || finish false "couldn't read the PR"
now=$(jq -r .head.sha <<<"$pr")
if [ "$now" != "$HEAD_SHA" ]; then
  finish false "the branch moved to ${now:0:7} after these checks ran; its checks must run first"
fi
if [ "$(jq -r .draft <<<"$pr")" != "false" ]; then finish false "the PR is a draft"; fi
for label in "$NEEDS" "tests changed" "settings changed"; do
  if has "$pr" "$label"; then finish false "the PR is labelled $label"; fi
done

issues=$(jq -r '.body // ""' <<<"$pr" | "$HERE/closes.sh")
for n in $issues; do
  issue=$(gh api "repos/$REPO/issues/$n" 2>/dev/null) \
    || finish false "couldn't read issue #$n (the app's automerge job needs issues: read)"
  if has "$issue" "$NEEDS"; then finish false "issue #$n has a question waiting for the director"; fi
done

if [ "${KIT_BUMP:-}" = "true" ]; then finish true "kit bump"; fi
# Measured again in this job, so a label the gate failed to apply can't let a
# change to the rules or to existing tests through.
if [ "${ASKS:-}" = "true" ]; then finish false "it changes the factory's rules or checks"; fi
if [ "${SMALL:-}" = "true" ] && [ "${TESTS_CHANGED:-}" != "true" ] && has "$pr" small; then finish true "small"; fi
if [ "${MERGES:-}" != "true" ] || [ "${SELF_MERGE:-}" != "medium" ]; then
  finish false "the gate says this one waits for the director"
fi

if [ "${TESTS_CHANGED:-}" = "true" ] && [ -z "${REVIEW_ON:-}" ]; then
  finish false "it changes existing tests and no reviewer checks them"
fi
if [ -n "${REVIEW_ON:-}" ] && { [ "${SIZE:-}" != "small" ] || [ "${TESTS_CHANGED:-}" = "true" ]; }; then
  review=$("$HERE/review-read.sh" "$PR" 2>/dev/null) || finish false "couldn't read the review"
  sha=$(sed -n 's/^sha=//p' <<<"$review")
  verdict=$(sed -n 's/^verdict=//p' <<<"$review")
  if [ "$sha" != "$HEAD_SHA" ]; then finish false "no finished review of ${HEAD_SHA:0:7}"; fi
  case "$verdict" in
    ready|fixed) ;;
    *) finish false "the reviewer has a question" ;;
  esac
  finish true "checks passed and the reviewer passed ${HEAD_SHA:0:7}"
fi
finish true "checks passed"
