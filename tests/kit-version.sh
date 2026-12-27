#!/usr/bin/env bash
# Fails when a PR changes the kit apps call without raising kit/VERSION. Apps
# pin a tag, and the Tag workflow only publishes one when the version moves, so
# a kit change without it would never reach them.
#
#   tests/kit-version.sh BASE HEAD
#
# The kit is kit/ and the shared workflows: the ones under .github/workflows/
# that are called with workflow_call, on either side of the change.
set -euo pipefail

BASE=${1:?base}
HEAD=${2:?head}
from=$(git merge-base "$BASE" "$HEAD")

shared() { # path: is it a workflow apps call?
  grep -qE '^[[:space:]]*workflow_call:' <<<"$(git show "$HEAD:$1" 2>/dev/null; git show "$from:$1" 2>/dev/null)"
}

changed=()
while IFS= read -r path; do
  case "$path" in
    kit/VERSION|"") ;;
    kit/*) changed+=("$path") ;;
    .github/workflows/*) if shared "$path"; then changed+=("$path"); fi ;;
  esac
done < <(git -c core.quotePath=false diff --name-only --no-renames "$BASE...$HEAD")

if [ ${#changed[@]} -eq 0 ]; then
  echo "Nothing in the kit changed."
  exit 0
fi

old=$(git show "$from:kit/VERSION")
new=$(git show "$HEAD:kit/VERSION")
if ! [[ "$new" =~ ^[0-9]+\.[0-9]+\.[0-9]+$ ]]; then
  echo "kit/VERSION must be X.Y.Z, not '$new'."
  exit 1
fi
if [ "$old" = "$new" ] || [ "$(printf '%s\n%s\n' "$old" "$new" | sort -V | tail -1)" != "$new" ]; then
  echo "This PR changes the kit:"
  printf '  %s\n' "${changed[@]}"
  echo "Raise kit/VERSION above $old (patch for a fix, minor for a new rule), or apps never get it."
  exit 1
fi
echo "Kit version $old to $new."
