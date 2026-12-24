#!/usr/bin/env bash
# Closes each open `roadmap` parent whose build issues have all shipped.
#
#   kit/ship-parents.sh [--dry-run] [just-shipped issue numbers...]
#
# A build PR closes its own build issue, never the parent, so nothing else closes one.
# ship-issues.sh runs this at the end of a release and passes the issues it has just
# shipped. The orchestrator's sweep runs it too, for a parent whose last child shipped
# from another repo, which that repo's own release token can't close.
#
# A child is a native sub-issue, or an issue in this repo that a line of its body ties to
# the parent ("Part A of #12", "Part of #12", "Parent: #12", "Child of #12"). Only a
# release labels an issue `stage: shipped`, so a child merged into `next` holds the parent.
# A child closed as not planned was dropped and holds nothing.
#
# A parent stays open while the director has it: `stage: review` (they are testing it), an
# open `needs-` question, or reopened after it shipped.
#
# Needs gh with a token that can write issues (GH_TOKEN), run inside the repo or with
# GITHUB_REPOSITORY set. Safe to re-run. COMMENT_FOOTER, if set, ends each comment.
set -euo pipefail

DRY_RUN=""
if [ "${1:-}" = "--dry-run" ]; then DRY_RUN=1; shift; fi
JUST_SHIPPED=$(jq -cn '$ARGS.positional | map(tonumber)' --args -- "$@")
REPO=${GITHUB_REPOSITORY:-$(gh repo view --json nameWithOwner -q .nameWithOwner)}

run() {
  if [ -n "$DRY_RUN" ]; then echo "  would run: $*"; else "$@" >/dev/null; fi
}

WORK=$(mktemp -d)
trap 'rm -rf "$WORK"' EXIT

# Every issue in the repo, open and closed, without the pull requests.
: > "$WORK/pages"
page=1
while :; do
  gh api "repos/$REPO/issues?state=all&per_page=100&page=$page" > "$WORK/page"
  cat "$WORK/page" >> "$WORK/pages"
  if [ "$(jq length "$WORK/page")" -lt 100 ]; then break; fi
  page=$((page + 1))
done
jq -s 'add | map(select(.pull_request | not))' "$WORK/pages" > "$WORK/issues"

shipped=()
for n in $(jq -r '.[] | select(.state == "open" and any(.labels[]; .name == "roadmap")) | .number' "$WORK/issues" | sort -n); do
  jq --argjson n "$n" '.[] | select(.number == $n)' "$WORK/issues" > "$WORK/parent"

  echo '[]' > "$WORK/linked"
  if [ "$(jq '.sub_issues_summary.total // 0' "$WORK/parent")" -gt 0 ]; then
    gh api "repos/$REPO/issues/$n/sub_issues?per_page=100" > "$WORK/linked"
  fi

  # One line: the verdict, then the issues behind it.
  IFS=$'\t' read -r verdict detail < <(jq -rn --arg repo "$REPO" --argjson n "$n" --argjson just "$JUST_SHIPPED" \
    --slurpfile parent "$WORK/parent" --slurpfile linked "$WORK/linked" --slurpfile issues "$WORK/issues" '
    def names: [.labels[].name];
    def repo_of: .repository_url | sub("^.*/repos/"; "");
    def here: (repo_of | ascii_downcase) == ($repo | ascii_downcase);
    def ref: (if here then "" else repo_of end) + "#\(.number)";
    ($repo | gsub("(?<c>[.])"; "\\\(.c)")) as $r
    | ("(^|\n)[ \t*_>-]*(part( [a-z0-9]+)? of|child of|parent:)[ *_]*(" + $r + ")?#\($n)\\b") as $ties
    | $parent[0] as $p
    | ($p | names) as $labels
    | ($issues[0] | map(select(.number != $n
        and (.author_association | IN("OWNER", "MEMBER", "COLLABORATOR"))
        and ((.body // "") | test($ties; "i"))))) as $named
    | (($linked[0] + $named) | unique_by(ref) | map(select(.state_reason != "not_planned"))) as $children
    | ($children | map(select(
        ((.state == "closed" and any(names[]; . == "stage: shipped"))
          or (here and (.number as $c | any($just[]; . == $c)))) | not))) as $left
    | if ($children | length) == 0 then ["none", "-"]
      elif any($labels[]; . == "stage: review") then ["held", "the director is testing it (stage: review)"]
      elif any($labels[]; startswith("needs-")) then ["held", "it has an open question"]
      elif $p.state_reason == "reopened" and any($labels[]; . == "stage: shipped") then ["held", "the director reopened it"]
      elif ($p.sub_issues_summary.total // 0) > ($linked[0] | length) then ["held", "some of its sub-issues are out of reach of this token"]
      elif ($left | length) > 0 then ["held", "not shipped yet: " + ($left | map(ref) | join(", "))]
      else ["ship", ($children | map(ref) | join(", "))]
      end | @tsv')

  case "$verdict" in
    none) continue ;;
    held) echo "#$n stays open: $detail"; continue ;;
    ship) ;;
    *) echo "#$n: couldn't work out its children" >&2; exit 1 ;;
  esac

  echo "#$n shipped: every build issue is live ($detail)"
  while IFS= read -r label; do
    run gh api -X DELETE "repos/$REPO/issues/$n/labels/$(jq -rn --arg l "$label" '$l|@uri')"
  done < <(jq -r '.labels[].name | select(startswith("stage: ") and . != "stage: shipped")' "$WORK/parent")
  run gh api "repos/$REPO/issues/$n/labels" -f "labels[]=stage: shipped"
  run gh api "repos/$REPO/issues/$n/comments" \
    -f "body=Shipped: every build issue under this one is live ($detail). Reopen it if it isn't finished.${COMMENT_FOOTER:-}"
  run gh api -X PATCH "repos/$REPO/issues/$n" -f state=closed -f state_reason=completed
  shipped+=("#$n")
done

if [ -n "${GITHUB_STEP_SUMMARY:-}" ] && [ ${#shipped[@]} -gt 0 ]; then
  echo "**Roadmap parents shipped and closed:** ${shipped[*]}" >> "$GITHUB_STEP_SUMMARY"
fi
