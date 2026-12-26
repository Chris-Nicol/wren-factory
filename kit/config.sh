#!/usr/bin/env bash
# Reads an app's kit settings from .github/factory.yml and prints them as
# key=value lines (multi-line values use the GITHUB_OUTPUT heredoc form).
# When GITHUB_OUTPUT is set, the lines are appended there too.
#
#   kit/config.sh [path/to/factory.yml]
#
# Needs yq v4 (on every GitHub-hosted Ubuntu runner).
set -euo pipefail

FILE=${1:-.github/factory.yml}
if [ ! -f "$FILE" ]; then
  echo "No $FILE: an app joins the kit by adding one (see the kit's docs)." >&2
  exit 1
fi

get() { yq e "$1" "$FILE"; }

app=$(get '.app // ""')
if [ -z "$app" ]; then
  echo "$FILE must name the app (app: ...)." >&2
  exit 1
fi
director=$(get '.director // ""')
director=${director:-${GITHUB_REPOSITORY_OWNER:-}}
if [ -z "$director" ]; then
  echo "$FILE must name the director (director: <GitHub login>)." >&2
  exit 1
fi

# Protected paths are regular expressions matched from the start of each path.
protected=$(get '(.gate.protected // []) | join("|")')
protected=${protected:+^($protected)}
# Test paths are regular expressions matched anywhere in each path; empty
# keeps tests.sh's default.
tests=$(get '(.gate.tests // []) | join("|")')
# Paths that always wait for the director, on top of ask.sh's own.
ask=$(get '(.gate.ask // []) | join("|")')
ask=${ask:+^($ask)}
self_merge=$(get '.gate.self_merge // "small"')
case "$self_merge" in
  small|medium) ;;
  *) echo "$FILE: gate.self_merge must be small or medium, not '$self_merge'." >&2; exit 1 ;;
esac
# Who judges a change to an existing test. The reviewer can only stand in for
# the director where it runs and where a PR it passes may merge itself.
changed_tests=$(get '.gate.changed_tests // "director"')
case "$changed_tests" in
  director) ;;
  reviewer)
    if [ "$self_merge" != medium ] || [ -z "$(get '.review.serve // ""')" ]; then
      echo "$FILE: gate.changed_tests: reviewer needs gate.self_merge: medium and review.serve." >&2
      exit 1
    fi ;;
  *) echo "$FILE: gate.changed_tests must be director or reviewer, not '$changed_tests'." >&2; exit 1 ;;
esac

out=$(
  echo "app=$app"
  echo "director=$director"
  echo "needs_label=$(get '.needs_label // "needs-director"')"
  echo "bots=$(get '(.bots // ["claude[bot]"]) | join(",")')"
  echo "max_files=$(get '.gate.max_files // 5')"
  echo "max_lines=$(get '.gate.max_lines // 300')"
  echo "protected=$protected"
  echo "tests=$tests"
  echo "ask=$ask"
  echo "self_merge=$self_merge"
  echo "changed_tests=$changed_tests"
  echo "big_files=$(get '.gate.big_files // 20')"
  echo "big_lines=$(get '.gate.big_lines // 1000')"
  echo "node=$(get '.build.node // ""')"
  echo "node_dir=$(get '.build.node_dir // "."')"
  echo "deno=$(get '.build.deno // false')"
  echo "skip_labels=$(get '(.build.skip_labels // ["roadmap"]) | join(",")')"
  echo "tools=$(get '(.build.tools // ["Bash(npm:*)", "Bash(npx:*)"]) | join(",")')"
  echo "mock_url=$(get '.mock_check.url // "http://localhost:4173"')"
  echo "mock_wait=$(get '.mock_check.wait // 180')"
  echo "mock_serve=$(get '.mock_check.serve // ""')"
  echo "review_serve=$(get '.review.serve // ""')"
  echo "review_url=$(get '.review.url // "http://localhost:4173"')"
  echo "review_wait=$(get '.review.wait // 180')"
  echo "review_stub=$(get '.review.stub // "http://127.0.0.1:54321"')"
  echo "review_types=$(get '.review.types // ""')"
  echo "review_design=$(get '.review.design // ""')"
  echo "review_env<<WREN_EOF"
  get '(.review.env // {}) | to_entries | .[] | .key + "=" + (.value | tostring)'
  echo "WREN_EOF"
  for key in setup check rules; do
    echo "$key<<WREN_EOF"
    get ".build.$key // \"\""
    echo "WREN_EOF"
  done
)

echo "$out"
if [ -n "${GITHUB_OUTPUT:-}" ]; then
  echo "$out" >> "$GITHUB_OUTPUT"
fi
