#!/usr/bin/env bash
# The factory acts only on what the director started. Checks one event against
# that rule and prints ok=true|false and reason=... (also to GITHUB_OUTPUT).
#
#   kit/trust.sh build|merge|release
#
# Reads the event from GITHUB_EVENT_PATH and the director and bots from the
# environment (DIRECTOR, BOTS as a comma list). Always exits 0.
#
# build    the director opened the issue and added the label
# merge    the PR comes from a branch in this repo, opened by the director or a bot
# release  the director started the run
set -euo pipefail

KIND=${1:?build, merge or release}
EVENT=${GITHUB_EVENT_PATH:?event payload}
DIRECTOR=${DIRECTOR:?director login}
BOTS=${BOTS:-}

ev() { jq -r "$1 // \"\"" "$EVENT"; }
is_bot() { [[ ",$BOTS," == *",$1,"* ]]; }

ok=true
reason=""
fail() { ok=false; reason="${reason:+$reason; }$1"; }

case "$KIND" in
  build)
    sender=$(ev .sender.login)
    author=$(ev .issue.user.login)
    [ "$sender" = "$DIRECTOR" ] || fail "label added by ${sender:-nobody}, not $DIRECTOR"
    [ "$author" = "$DIRECTOR" ] || fail "issue opened by ${author:-nobody}, not $DIRECTOR"
    ;;
  merge)
    author=$(ev .pull_request.user.login)
    head_repo=$(ev .pull_request.head.repo.full_name)
    base_repo=$(ev .pull_request.base.repo.full_name)
    if [ "$author" != "$DIRECTOR" ] && ! is_bot "$author"; then
      fail "PR opened by ${author:-nobody}, not $DIRECTOR or the build loop"
    fi
    [ -n "$head_repo" ] && [ "$head_repo" = "$base_repo" ] || fail "PR comes from ${head_repo:-a deleted fork}"
    ;;
  release)
    actor=${GITHUB_TRIGGERING_ACTOR:-${GITHUB_ACTOR:-}}
    [ "$actor" = "$DIRECTOR" ] || fail "started by ${actor:-nobody}, not $DIRECTOR"
    ;;
  *)
    echo "Unknown check: $KIND" >&2
    exit 2
    ;;
esac

reason=${reason:-"$KIND trusted"}
echo "ok=$ok"
echo "reason=$reason"
if [ -n "${GITHUB_OUTPUT:-}" ]; then
  {
    echo "ok=$ok"
    echo "reason=$reason"
  } >> "$GITHUB_OUTPUT"
fi
