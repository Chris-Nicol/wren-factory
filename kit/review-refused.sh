#!/usr/bin/env bash
# Prints the commands the pre-ask reviewer was refused, so a review that didn't
# finish says why. The action hides its full output; this shows only the tool
# and the first 200 characters of each command or path.
#
#   kit/review-refused.sh EXECUTION_FILE
set -euo pipefail

file=${1:-}
if [ ! -s "$file" ]; then
  echo "No record of the review to read."
  exit 0
fi
refused=$(jq -r '
  [.. | objects | .permission_denials? // empty | arrays | .[]]
  | unique_by(.tool_use_id) | .[]
  | "- " + (.tool_name // "?") + ": "
    + ((.tool_input.command // .tool_input.file_path // "") | gsub("[\\n\\r]+"; " ") | .[0:200])' "$file")
if [ -n "$refused" ]; then
  printf 'The reviewer was refused:\n%s\n' "$refused"
else
  echo "The reviewer was refused nothing."
fi
