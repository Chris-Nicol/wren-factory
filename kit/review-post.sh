#!/usr/bin/env bash
# Posts the pre-ask reviewer's report: saves its screenshots to the app repo's
# wren-shots branch, shows them inline in one PR comment (replacing the
# reviewer's earlier one), and puts any question for the director on the issue
# with the director's label. Prints verdict=... (also to GITHUB_OUTPUT).
#
# Environment: PR, ISSUE, NEEDS (the director's label), HEAD_SHA, RUN_URL,
# GH_TOKEN, GITHUB_REPOSITORY; CHANGED_TESTS (existing tests the review had to
# judge, comma list), START_SHA (the commit it started from), BASE_SHA (the
# commit the PR branched from) and TESTS (the app's test paths). A review that
# leaves out the changed tests, or whose own fixes change a test already on the
# base, didn't finish. Reads OUT (default .wren-review): report.md,
# whose first line is `verdict: ready|fixed|asks`, shots/*.png and, when the
# verdict is asks, question.md. DRY_RUN=1 prints instead of posting.
set -euo pipefail

OUT=${OUT:-.wren-review}
REPORT="$OUT/report.md"
QUESTION="$OUT/question.md"
MARK='<!-- wren-review -->'
REPO=${GITHUB_REPOSITORY:-owner/app}
HEAD_SHA=${HEAD_SHA:-}
PR=${PR:-0}
HERE=$(cd "$(dirname "$0")" && pwd)

if [ -s "$REPORT" ]; then
  verdict=$(head -1 "$REPORT" | sed -nE 's/^verdict: *(ready|fixed|asks).*/\1/p')
  details=$(tail -n +2 "$REPORT")
else
  verdict=""
  details="The reviewer wrote no report. See the [run](${RUN_URL:-}) for what happened."
fi
if [ "$verdict" = "asks" ] && [ ! -s "$QUESTION" ]; then
  verdict=""
  details="$details

The reviewer said it has a question but didn't write it. See the [run](${RUN_URL:-})."
fi

if [ -n "$verdict" ] && [ -n "${CHANGED_TESTS:-}" ] && ! grep -q '^## Changed tests' <<<"$details"; then
  verdict=""
  details="$details

The reviewer didn't say whether the changed tests are what the spec asks for: ${CHANGED_TESTS//,/, }."
fi
if [ -n "$verdict" ] && [ -n "${START_SHA:-}" ] && [ -n "${BASE_SHA:-}" ] && [ "$START_SHA" != "$HEAD_SHA" ]; then
  if [ -z "${TESTS:-}" ]; then unset TESTS; fi
  touched=$(GITHUB_OUTPUT='' "$HERE/tests.sh" "$START_SHA" "$HEAD_SHA" | sed -n 's/^tests=//p')
  while IFS= read -r f; do
    if [ -n "$f" ] && git cat-file -e "$BASE_SHA:$f" 2>/dev/null; then
      verdict=""
      details="$details

The reviewer's own fix changed a test that was already there: $f. A fresh review has to check it."
    fi
  done < <(tr ',' '\n' <<<"$touched")
fi

case "$verdict" in
  ready) headline="**Review: passed.** What to check on the preview, if anything, is marked below." ;;
  fixed) headline="**Review: passed, after fixes.** The reviewer fixed what it found and checked again." ;;
  asks) headline="**Review: one question first.** It's on #${ISSUE:-?} with the \`${NEEDS:-needs-director}\` label." ;;
  *) headline="**Review: didn't finish.** Treat this PR as unreviewed." ;;
esac

# Screenshots go to the wren-shots branch, one folder per PR, so the comment
# can show them inline. Only the latest review's pictures are kept.
shots=()
if [ -d "$OUT/shots" ]; then
  while IFS= read -r f; do shots+=("$f"); done < <(find "$OUT/shots" -maxdepth 1 -name '*.png' -printf '%f\n' | sort)
fi
base_url=""
if [ "${#shots[@]}" -gt 0 ]; then
  if [ "${DRY_RUN:-}" = 1 ]; then
    base_url="https://github.com/$REPO/blob/SHOTS/pr-$PR"
  else
    : "${GH_TOKEN:?}"
    work=$(mktemp -d)
    git -C "$work" init -q
    git -C "$work" remote add origin "https://x-access-token:$GH_TOKEN@github.com/$REPO.git"
    pushed=""
    for _ in 1 2 3; do
      if git -C "$work" fetch -q --depth 1 origin wren-shots 2>/dev/null; then
        git -C "$work" checkout -q -f -B wren-shots FETCH_HEAD
      else
        git -C "$work" checkout -q -f --orphan wren-shots
        git -C "$work" rm -rq --cached . 2>/dev/null || true
        printf '# wren-shots\n\nScreenshots from the pre-ask reviewer, one folder per pull request. Nothing here ships.\n' > "$work/README.md"
      fi
      rm -rf "$work/pr-$PR"
      mkdir -p "$work/pr-$PR"
      cp "$OUT/shots/"*.png "$work/pr-$PR/"
      git -C "$work" add -A
      git -C "$work" -c user.name="wren-review" -c user.email="wren-review@users.noreply.github.com" \
        commit -q -m "Screenshots for #$PR at ${HEAD_SHA:0:7}" || true
      if git -C "$work" push -q origin wren-shots 2>/dev/null; then pushed=yes; break; fi
      sleep 2
    done
    if [ -n "$pushed" ]; then
      base_url="https://github.com/$REPO/blob/$(git -C "$work" rev-parse HEAD)/pr-$PR"
    else
      echo "Couldn't push the screenshots to wren-shots." >&2
    fi
    rm -rf "$work"
  fi
fi
# Every screenshot shows inline: a plain link to a shot, or a bare
# shots/<file>.png in the text, becomes an image.
details=$(perl -pe 's#(?<!\]\()(?<![/\w.-])shots/([\w.-]+)\.png#![$1](shots/$1.png)#g; s#(?<!!)\[([^\]]*)\]\(shots/#![$1](shots/#g' <<<"$details")
if [ -n "$base_url" ]; then
  details=$(sed -E "s#\]\(shots/([A-Za-z0-9._-]+\.png)\)#](${base_url//#/\\#}/\1?raw=true)#g" <<<"$details")
else
  details=$(sed -E 's#!\[([^]]*)\]\(shots/[^)]*\)#(\1: screenshot not saved)#g' <<<"$details")
fi

# The second line is what kit/review-read.sh reads: the verdict and the exact
# commit. An unfinished review has none, so it never counts as a pass.
stamp=""
if [ -n "$verdict" ]; then stamp="<!-- wren-review-verdict: $verdict $HEAD_SHA -->"; fi
body="$MARK
$stamp
$headline

Checked at ${HEAD_SHA:0:7} by a fresh reviewer, not the builder. [Run](${RUN_URL:-}).

$details"

echo "verdict=$verdict"
if [ -n "${GITHUB_OUTPUT:-}" ]; then echo "verdict=$verdict" >> "$GITHUB_OUTPUT"; fi

if [ "${DRY_RUN:-}" = 1 ]; then
  printf '%s\n' "$body"
  if [ "$verdict" = "asks" ]; then printf -- '--- question for #%s:\n%s\n' "${ISSUE:-?}" "$(cat "$QUESTION")"; fi
  exit 0
fi

: "${GITHUB_REPOSITORY:?}" "${PR:?}"
# The reviewer's own newest comment, however many comments the PR has.
old=$(gh api --paginate "repos/$REPO/issues/$PR/comments?per_page=100" \
  --jq ".[] | select(.user.login == \"github-actions[bot]\" and (.body | startswith(\"$MARK\"))) | .id" | tail -1)
if [ -n "$old" ]; then
  gh api -X PATCH "repos/$REPO/issues/comments/$old" -f body="$body" >/dev/null
else
  gh api "repos/$REPO/issues/$PR/comments" -f body="$body" >/dev/null
fi

if [ "$verdict" = "asks" ] && [ -n "${ISSUE:-}" ]; then
  gh api "repos/$REPO/issues/$ISSUE/comments" -F body=@"$QUESTION" >/dev/null
  gh api "repos/$REPO/issues/$ISSUE/labels" -f "labels[]=${NEEDS:?}" >/dev/null
fi
