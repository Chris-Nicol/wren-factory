#!/usr/bin/env bash
# Lists the issues a pull request closes, one number per line, in the order its
# body names them. The body comes on stdin. This is the kit's one closing
# pattern: close/closes/closed, fix/fixes/fixed or resolve/resolves/resolved,
# with or without a colon, then #n. Everything that asks "which issue does this
# PR close?" reads it from here, so the release, the merge check, the reviewer
# and the changed-tests check can never disagree.
#
#   kit/closes.sh < body
#
# Always exits 0; prints nothing when the body closes no issue.
set -euo pipefail

grep -oiE '\b(close[sd]?|fix(e[sd])?|resolve[sd]?):?[[:space:]]+#[0-9]+' \
  | grep -oE '[0-9]+$' | awk '!seen[$0]++' || true
