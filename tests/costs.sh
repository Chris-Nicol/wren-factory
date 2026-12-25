#!/usr/bin/env bash
# Tests for the orchestrator's cost script. Needs bash, jq and GNU date.
#
#   tests/costs.sh
# shellcheck disable=SC2016 # jq programs, expanded by jq
set -uo pipefail

COSTS=$(cd "$(dirname "$0")/../skills/orchestrate-factory" && pwd)/costs.sh
WORK=$(mktemp -d)
trap 'rm -rf "$WORK"' EXIT
pass=0
fail=0

check() { # name, wanted, actual
  if [ "$2" = "$3" ]; then
    pass=$((pass + 1))
  else
    fail=$((fail + 1))
    printf 'FAIL %s\n  wanted: %s\n  got:    %s\n' "$1" "$2" "$3"
  fi
}

# A fake gh that answers from $FIX, one file per endpoint, and logs each call.
mkdir -p "$WORK/bin"
export FIX="$WORK/fix"
cat > "$WORK/bin/gh" <<'SH'
#!/usr/bin/env bash
echo "$2" >> "$FIX/calls"
path=${2%%\?*}
file="$FIX/$(tr '/' '_' <<<"${path#repos/}")"
[ -f "$file" ] || { echo "no fixture for $path" >&2; exit 1; }
if [ "${3:-}" = --jq ]; then jq -r "$4" "$file"; else cat "$file"; fi
SH
chmod +x "$WORK/bin/gh"
export PATH="$WORK/bin:$PATH"

toml() { jq -n --arg c "$(printf '%s\n' "$@" | base64 -w0)" '{content: $c}'; }
run() { # id, name, event, branch, title, created, ended
  jq -nc '$ARGS.positional as $a | {id: ($a[0] | tonumber), name: $a[1], event: $a[2], head_branch: $a[3], display_title: $a[4],
    created_at: $a[5], updated_at: $a[6], status: "completed", conclusion: "success", run_attempt: 1, head_sha: "sha\($a[0])"}' --args "$@"
}
jobs() { # seconds for each job, "skip", or "queued" for one cancelled before it got a runner
  jq -nc '{jobs: [$ARGS.positional | to_entries[] | .key as $i | .value as $s | {name: "job\($i)", run_attempt: 1, conclusion: (if $s == "skip" then "skipped" elif $s == "queued" then "cancelled" else "success" end),
    runner_id: (if $s == "skip" or $s == "queued" then 0 else 9 end),
    started_at: "2026-03-02T10:00:00Z",
    completed_at: ("2026-03-02T10:00:00Z" | fromdate + (if $s == "skip" or $s == "queued" then 0 else ($s | tonumber) end) | todate)}]}' --args "$@"
}

# One app: issue 5 is built, PR 7 ships it, and two pushes reach main. The
# second only touches docs, which Netlify's ignore line leaves out.
fixtures() {
  rm -rf "$FIX"; mkdir -p "$FIX"
  echo '{"private": true}' > "$FIX/o_app"
  echo '[{"number": 5, "title": "Add a thing"}, {"number": 7, "title": "PR", "pull_request": {}}]' > "$FIX/o_app_issues"
  jq -n '{number: 7, head: {ref: "feat/5"}, base: {ref: "next"}, created_at: "2026-03-02T10:10:00Z",
    closed_at: "2026-03-02T11:00:00Z", merged_at: "2026-03-02T11:00:00Z", body: "Closes #5"}' > "$FIX/o_app_pulls_7"
  {
    run 1 Build issues main "Add a thing" 2026-03-02T10:00:00Z 2026-03-02T10:09:00Z
    run 2 CI pull_request feat/5 PR 2026-03-02T10:10:00Z 2026-03-02T10:20:00Z
    run 3 Release workflow_dispatch next Release 2026-03-02T12:00:00Z 2026-03-02T12:05:00Z
  } | jq -s '{workflow_runs: .}' > "$FIX/o_app_actions_runs"
  jobs 5 541 skip queued > "$FIX/o_app_actions_runs_1_jobs"
  jobs 60 61 10 > "$FIX/o_app_actions_runs_2_jobs"
  jobs 30 > "$FIX/o_app_actions_runs_3_jobs"
  echo '[{"timestamp": "2026-03-03T09:00:00Z", "activity_type": "push", "before": "bbb", "after": "ccc"},
    {"timestamp": "2026-03-02T12:04:00Z", "activity_type": "push", "before": "aaa", "after": "bbb"},
    {"timestamp": "2026-02-02T12:04:00Z", "activity_type": "push", "before": "zzz", "after": "aaa"}]' > "$FIX/o_app_activity"
  toml '[build]' '  base = "web"' '  ignore = "git diff --quiet $A $B -- . ../netlify.toml"' > "$FIX/o_app_contents_netlify.toml"
  echo '{"files": [{"filename": "web/src/a.ts"}]}' > "$FIX/o_app_compare_aaa...bbb"
  echo '{"files": [{"filename": "docs/web.md"}, {"filename": "website/a.ts"}]}' > "$FIX/o_app_compare_bbb...ccc"
}
sync() { COSTS_NOW=${1:-2026-03-03T10:00:00Z} "$COSTS" "$WORK/state.json" o/app; }
fresh() { rm -f "$WORK/costs.json"; echo "$1" > "$WORK/state.json"; }
state() { jq -c "$1" "$WORK/state.json"; }
detail() { jq -c "$1" "$WORK/costs.json"; }

fixtures
fresh '{"repos": {"o/app": {"next": "abc"}}}'
out=$(sync)
check "quiet with no limits set" "" "$out"
check "each job rounds up, skipped and never-started jobs are free" 11 "$(detail '.runs["o/app#1"].minutes')"
check "a run keeps its jobs, and only those that ran" '[[1,"job0",0,5],[1,"job1",0,541]]' "$(detail '.runs["o/app#1"].jobs')"
check "a run keeps its commit and how it ended" '["sha2","success"]' "$(detail '.runs["o/app#2"] | [.sha, .conclusion]')"
check "a build run finds its issue by title" 5 "$(detail '.runs["o/app#1"].issue')"
check "a CI run finds its PR and issue" '[7,5]' "$(detail '.runs["o/app#2"] | [.pr, .issue]')"
check "issue total" '{"minutes":15,"build_minutes":11}' "$(detail '.by_issue["o/app#5"]')"
check "pushes since the period began are releases" 2 "$(detail '.releases["o/app"] | length')"
check "a release that changes the app costs a deploy" 15 "$(detail '.releases["o/app"][0].credits')"
check "a release that Netlify skips costs nothing" 0 "$(detail '.releases["o/app"][1].credits')"
check "a release counts its own run and its work" '[1,15,16,[7]]' "$(detail '.releases["o/app"][0] | [.run_minutes, .work_minutes, .per_pr, .prs]')"
check "summary" '{"actions_minutes":16,"netlify_credits":15}' "$(state .costs.used)"
check "summary by repo" '{"minutes":16,"credits":15,"releases":2}' "$(state '.costs.by_repo["o/app"]')"
check "the rest of the state file is kept" '{"o/app":{"next":"abc"}}' "$(state .repos)"

: > "$FIX/calls"
sync > /dev/null
check "a second sync counts nothing twice" '{"actions_minutes":16,"netlify_credits":15}' "$(state .costs.used)"
check "a second sync reads no jobs again" 0 "$(grep -c '/jobs' "$FIX/calls")"
jq 'del(.jobs_kept) | del(.runs[].jobs)' "$WORK/costs.json" > "$WORK/x"; mv "$WORK/x" "$WORK/costs.json"
: > "$FIX/calls"
sync > /dev/null
check "a record from before jobs were kept is read again" 3 "$(grep -c '/jobs' "$FIX/calls")"
check "from the start of the period" 1 "$(grep -c 'created=>=2026-03-01' "$FIX/calls")"
check "and counts the same" 16 "$(state .costs.used.actions_minutes)"
jq '.workflow_runs[1].run_attempt = 2' "$FIX/o_app_actions_runs" > "$FIX/x"; mv "$FIX/x" "$FIX/o_app_actions_runs"
jobs 60 61 10 600 > "$FIX/o_app_actions_runs_2_jobs"
sync > /dev/null
check "a rerun is counted again in full" 14 "$(detail '.runs["o/app#2"].minutes')"

fixtures
echo '{"private": false}' > "$FIX/o_app"
fresh '{}'
sync > /dev/null
check "public repos use no minutes" 0 "$(state .costs.used.actions_minutes)"

# Limits.
fixtures
fresh '{"costs": {"allowance": {"actions_minutes": 20, "netlify_credits": 100}}}'
out=$(sync)
check "one warning at 80%" "GitHub Actions minutes: 16 of 20 used since 2026-03-01 (80%). At this week's pace it runs out in about 2 days." "$out"
check "a warning is given once" "" "$(sync)"
check "limits are kept" '{"actions_minutes":20,"netlify_credits":100}' "$(state .costs.allowance)"
jq '.costs.allowance.actions_minutes = 16' "$WORK/state.json" > "$WORK/x"; mv "$WORK/x" "$WORK/state.json"
check "a higher step warns again" "GitHub Actions minutes: 16 of 16 used since 2026-03-01 (100%). Over the limit." "$(sync)"
fresh '{"costs": {"allowance": {"actions_minutes": 20, "actions_reset_day": 3}}}'
sync > /dev/null
check "a reset day starts a new period" '["2026-03-03",0]' "$(state '[.costs.since.actions_minutes, .costs.used.actions_minutes]')"
fresh '{"costs": {"allowance": {"netlify_reset_day": 31}}}'
sync > /dev/null
check "a reset day past the month's end falls on its last day" '"2026-02-28"' "$(state .costs.since.netlify_credits)"

# A dear release: five ordinary ones on record, then one PR that took 40 minutes.
fixtures
fresh '{}'
sync > /dev/null
jq '.synced_at = "2026-03-02T11:30:00Z" | .releases["o/app"] = [range(5) | {at: "2026-03-01T0\(.):00:00Z", head: "h\(.)", credits: 15}]
  | .prs += ([range(5) | {key: "o/app#\(. + 20)", value: {branch: "b\(.)", opened: "2026-02-28T00:00:00Z", closed: "2026-03-01T0\(.):00:00Z",
      merged: "2026-03-01T0\(.):00:00Z", into: "next", issues: []}}] | from_entries)
  | .runs += ([range(5) | {key: "o/app#\(. + 90)", value: {workflow: "CI", event: "pull_request", at: "2026-02-28T01:00:00Z", ended: "2026-02-28T02:00:00Z",
      branch: "b\(.)", title: "x", attempt: 1, minutes: 10}}] | from_entries)
  | .runs["o/app#2"].attempt = 0' "$WORK/costs.json" > "$WORK/x"; mv "$WORK/x" "$WORK/costs.json"
jobs 1740 > "$FIX/o_app_actions_runs_2_jobs"
check "a release at over twice the usual is flagged" \
  "o/app release of 2026-03-02: 41 minutes a PR against a usual 10 (41 minutes, PRs #7)." "$(sync)"
check "and only once" "" "$(sync)"

echo "$pass passed, $fail failed"
[ "$fail" -eq 0 ]
