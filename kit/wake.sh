#!/usr/bin/env bash
# Decides whether a GitHub event should wake the Wren orchestrator, and prints
# its wake line, or nothing. The line is built only from the repo, the event
# kind and numbers, never from titles or comments, so nobody can write text
# that reaches the orchestrator through it.
#
#   kit/wake.sh EVENT_NAME EVENT_JSON_FILE
#
# Env: REPO (owner/name), DIRECTOR, BOTS (comma list), NEEDS_LABEL.
# When GITHUB_OUTPUT is set, also writes line=<the line> there.
#
# Wakes on:
#   issues.labeled         `stage: ready` or NEEDS_LABEL, added by the director
#                          or a bot              -> ready: / needs: REPO #n
#   issue_comment.created  the director comments on an issue or PR that has
#                          NEEDS_LABEL           -> answer: REPO #n
#   pull_request opened, reopened or ready_for_review, from a branch in REPO,
#                          by the director or a bot -> pr: REPO #n
#   workflow_run.completed Build that failed     -> build-failed: REPO run n
#                          Release, any result   -> release: REPO run n <result>
set -euo pipefail

EVENT=${1:?event name}
FILE=${2:?event json}
REPO=${REPO:?}
DIRECTOR=${DIRECTOR:?}
BOTS=${BOTS:-claude[bot]}
NEEDS_LABEL=${NEEDS_LABEL:-needs-director}

j() { jq -r "$1 // \"\"" "$FILE"; }
trusted() { # login
  [ "$1" = "$DIRECTOR" ] && return 0
  local IFS=,
  for bot in $BOTS; do [ "$1" = "$bot" ] && return 0; done
  return 1
}

line=""
action=$(j .action)
case "$EVENT" in
  issues)
    if [ "$action" = labeled ] && trusted "$(j .sender.login)"; then
      label=$(j .label.name)
      n=$(j .issue.number)
      if [ "$label" = "stage: ready" ]; then
        line="ready: $REPO #$n"
      elif [ "$label" = "$NEEDS_LABEL" ]; then
        line="needs: $REPO #$n"
      fi
    fi
    ;;
  issue_comment)
    if [ "$action" = created ] && [ "$(j .comment.user.login)" = "$DIRECTOR" ] \
      && jq -e --arg l "$NEEDS_LABEL" '.issue.labels // [] | map(.name) | index($l)' "$FILE" >/dev/null; then
      line="answer: $REPO #$(j .issue.number)"
    fi
    ;;
  pull_request)
    case "$action" in
      opened | reopened | ready_for_review)
        if [ "$(j .pull_request.head.repo.full_name)" = "$REPO" ] \
          && trusted "$(j .pull_request.user.login)"; then
          line="pr: $REPO #$(j .pull_request.number)"
        fi
        ;;
    esac
    ;;
  workflow_run)
    if [ "$action" = completed ]; then
      name=$(j .workflow_run.name)
      result=$(j .workflow_run.conclusion)
      run=$(j .workflow_run.id)
      if [ "$name" = Build ] && [ "$result" = failure ]; then
        line="build-failed: $REPO run $run"
      elif [ "$name" = Release ]; then
        line="release: $REPO run $run $result"
      fi
    fi
    ;;
esac

[ -n "$line" ] || exit 0
echo "$line"
if [ -n "${GITHUB_OUTPUT:-}" ]; then
  echo "line=$line" >> "$GITHUB_OUTPUT"
fi
