#!/usr/bin/env bash
# Fails when a PR changes what the plugin or the kit ships without raising the
# plugin's version, so the plugin's Update button never misses a change.
#
#   tests/plugin-version.sh BASE HEAD
#
# Shipped paths: skills/, kit/, templates/ and .claude-plugin/.
set -euo pipefail

BASE=${1:?base}
HEAD=${2:?head}
MANIFEST=.claude-plugin/plugin.json
SHIPPED='^(skills/|kit/|templates/|\.claude-plugin/)'

changed=$(git diff --name-only "$BASE...$HEAD" | grep -E "$SHIPPED" || true)
if [ -z "$changed" ]; then
  echo "Nothing the plugin ships changed."
  exit 0
fi

old=$(git show "$BASE:$MANIFEST" | jq -r .version)
new=$(git show "$HEAD:$MANIFEST" | jq -r .version)
if ! [[ "$new" =~ ^[0-9]+\.[0-9]+\.[0-9]+$ ]]; then
  echo "$MANIFEST version must be X.Y.Z, not '$new'."
  exit 1
fi
if [ "$old" = "$new" ] || [ "$(printf '%s\n%s\n' "$old" "$new" | sort -V | tail -1)" != "$new" ]; then
  echo "This PR changes what the plugin ships:"
  while IFS= read -r f; do echo "  $f"; done <<<"$changed"
  echo "Raise \"version\" in $MANIFEST above $old (patch for a fix, minor for a new rule or skill)."
  exit 1
fi
echo "Plugin version $old to $new."
