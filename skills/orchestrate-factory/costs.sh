#!/usr/bin/env bash
# Records what the factory costs: GitHub Actions minutes per issue and release,
# and Netlify credits per release.
#
#   costs.sh STATE_FILE OWNER/REPO...
#
# Detail goes to costs.json beside the state file, and a summary to the state
# file's `costs` key. It prints one line for each new warning and nothing else,
# and gives each warning once. Needs gh (REST only), jq and GNU date.
#
# - Minutes are GitHub's billed minutes: every job that ran, rounded up to a
#   whole minute, reruns included. A job skipped, or cancelled before a runner
#   picked it up, is free. So are public repos.
# - Every run keeps its jobs too, as [attempt, name, start, seconds] with the
#   start counted from the run's first job, for savings.py to work from.
# - Credits are 15 for each push to main that Netlify builds: the repo has a
#   netlify.toml and the push changed something its `ignore` line watches.
#   Traffic and functions also use credits, and only Netlify can see those.
# - Limits come from `costs.allowance` in the state file: actions_minutes and
#   netlify_credits, with actions_reset_day and netlify_reset_day (default 1).
# shellcheck disable=SC2016 # jq and bash -c programs, expanded by those
set -euo pipefail

STATE=${1:?state file}
shift
[ $# -gt 0 ] || { echo "usage: costs.sh STATE_FILE OWNER/REPO..." >&2; exit 2; }
DETAIL=$(dirname "$STATE")/costs.json
NOW=${COSTS_NOW:-$(date -u +%Y-%m-%dT%H:%M:%SZ)}
CREDITS=${NETLIFY_DEPLOY_CREDITS:-15}
WORK=$(mktemp -d)
trap 'rm -rf "$WORK"' EXIT

[ -s "$DETAIL" ] || echo '{"synced_at":null,"runs":{},"prs":{},"issues":{},"releases":{}}' > "$DETAIL"
cp "$DETAIL" "$WORK/detail.json"

# The first day of the billing period that NOW falls in.
period_start() { # reset day
  local month=${NOW:0:7} day=$1 last
  if [ "$((10#${NOW:8:2}))" -lt "$day" ]; then month=$(date -u -d "$month-01 -1 day" +%Y-%m); fi
  last=$(date -u -d "$month-01 +1 month -1 day" +%d)
  if [ "$day" -gt "$((10#$last))" ]; then day=$((10#$last)); fi
  printf '%s-%02d' "$month" "$day"
}
allowance() { jq -r --arg k "$1" '.costs.allowance[$k] // empty' "$STATE"; }
actions_day=$(allowance actions_reset_day)
netlify_day=$(allowance netlify_reset_day)
ACTIONS_START=$(period_start "${actions_day:-1}")
NETLIFY_START=$(period_start "${netlify_day:-1}")

# The first run reads back to the start of the period. Later ones overlap the
# last by two days, to catch runs that were still going and jobs run again.
synced=$(jq -r '.synced_at // empty' "$WORK/detail.json")
# A record kept from before jobs were stored is read again from the start, once.
read_from=$(jq -r 'if .jobs_kept or (.runs | length) == 0 then .synced_at // empty else empty end' "$WORK/detail.json")

# Every item of a list endpoint, one JSON object per line. gh's own --paginate
# can stop early without saying so.
pages() { # path (with a query string), jq filter for the items
  local page=1 out
  while :; do
    out=$(gh api "$1&per_page=100&page=$page")
    jq -c "$2 | .[]" <<<"$out"
    if [ "$(jq "$2 | length" <<<"$out")" -lt 100 ]; then break; fi
    page=$((page + 1))
  done
}

job_minutes() { # repo, run id, attempt
  pages "repos/$1/actions/runs/$2/jobs?filter=all" .jobs | jq -sc --arg key "$1#$2" --argjson attempt "$3" '
    [.[] | select(.conclusion != "skipped" and (.runner_id // 0) != 0 and .completed_at != null)
      | [.run_attempt // 1, .name, (.started_at | fromdate), ((.completed_at | fromdate) - (.started_at | fromdate))]] as $ran
    | ([$ran[][2]] | min) as $first
    | {key: $key, attempt: $attempt,
       minutes: ([$ran[][3] / 60 | ceil | if . < 1 then 1 else . end] | add // 0),
       jobs: [$ran[] | .[2] -= $first]}'
}

# Whether Netlify builds this push. True unless netlify.toml has an `ignore`
# line of the form `git diff ... -- paths` and the push touched none of them.
deploys() { # repo, before, after
  local toml ignore base paths files path
  toml=$(gh api "repos/$1/contents/netlify.toml?ref=$3" --jq .content 2>/dev/null | base64 -d 2>/dev/null) || true
  if [ -z "$toml" ]; then return 1; fi
  ignore=$(sed -nE 's/^[[:space:]]*ignore[[:space:]]*=[[:space:]]*"(.*)"[[:space:]]*$/\1/p' <<<"$toml" | head -1)
  if [[ "$ignore" != *"git diff"*" -- "* ]]; then return 0; fi
  base=$(sed -nE 's/^[[:space:]]*base[[:space:]]*=[[:space:]]*"([^"]*)".*$/\1/p' <<<"$toml" | head -1)
  # A comparison lists at most 300 files. One that long counts as a deploy.
  files=$(gh api "repos/$1/compare/$2...$3" --jq '.files[].filename') || return 0
  if [ "$(wc -l <<<"$files")" -ge 300 ]; then return 0; fi
  read -ra paths <<<"${ignore##* -- }"
  for path in "${paths[@]}"; do
    path=$(realpath -m --relative-to=/r "/r/$base/$path")
    if [ "$path" = . ]; then [ -n "$files" ] && return 0; continue; fi
    if awk -v p="$path" '$0 == p || index($0, p "/") == 1 { hit = 1 } END { exit !hit }' <<<"$files"; then return 0; fi
  done
  return 1
}

merge() { # jq filter over the detail ($in is the file of new lines, slurped)
  jq --slurpfile in "$1" "${@:3}" "$2" "$WORK/detail.json" > "$WORK/next.json"
  mv "$WORK/next.json" "$WORK/detail.json"
}

for repo in "$@"; do
  # A repo that has just joined is read from the start of the period too.
  since=$(printf '%s\n' "$ACTIONS_START" "$NETLIFY_START" | sort | head -1)
  if [ -n "$read_from" ] && jq -e --arg r "$repo" '.releases | has($r)' "$WORK/detail.json" >/dev/null; then
    since=$(date -u -d "$read_from -2 days" +%Y-%m-%d)
  fi
  private=$(gh api "repos/$repo" --jq .private)

  # Issues and pull requests touched since then, to say what each run was for.
  pages "repos/$repo/issues?state=all&since=${since}T00:00:00Z" . > "$WORK/issues"
  merge "$WORK/issues" '
    .issues += ([$in[] | select(.pull_request == null)
      | {key: "\($r)#\(.number)", value: {title}}] | from_entries)' --arg r "$repo"
  # One file each: replies this long would run together in a shared one.
  rm -rf "$WORK/pulls"; mkdir "$WORK/pulls"
  jq -r 'select(.pull_request != null) | .number' "$WORK/issues" |
    xargs -r -P 8 -I{} sh -c 'gh api "$1" > "$2"' _ "repos/$repo/pulls/{}" "$WORK/pulls/{}"
  find "$WORK/pulls" -type f -exec cat {} + > "$WORK/prs"
  merge "$WORK/prs" '
    .prs += ([$in[] | {key: "\($r)#\(.number)", value: {
      branch: .head.ref, opened: .created_at, closed: .closed_at, merged: .merged_at, into: .base.ref,
      issues: ([(.body // "") | scan("(?i)\\b(?:close[sd]?|fix(?:e[sd])?|resolve[sd]?|refs?):?\\s+#([0-9]+)") | .[0] | tonumber] | unique)
    }}] | from_entries)' --arg r "$repo"

  # Finished runs we haven't counted, or that were run again since.
  if [ "$private" = true ]; then
    pages "repos/$repo/actions/runs?created=>=$since" .workflow_runs |
      jq -c 'select(.status == "completed" and .conclusion != "skipped")' > "$WORK/runs"
    jq -r --arg r "$repo" --slurpfile d "$WORK/detail.json" '
      $d[0].runs["\($r)#\(.id)"] as $had
      | select($had.attempt != .run_attempt or $had.jobs == null) | "\($r) \(.id) \(.run_attempt)"' "$WORK/runs" > "$WORK/todo"
    export -f job_minutes pages
    xargs -r -P 8 -L 1 bash -euo pipefail -c 'job_minutes "$1" "$2" "$3"' _ < "$WORK/todo" > "$WORK/minutes"
    jq -c --arg r "$repo" --slurpfile m "$WORK/minutes" '
      "\($r)#\(.id)" as $k | ($m[] | select(.key == $k)) as $got
      | {key: $k, value: {workflow: .name, event, at: .created_at, ended: .updated_at, branch: .head_branch,
          title: .display_title, sha: .head_sha, conclusion, attempt: $got.attempt, minutes: $got.minutes, jobs: $got.jobs}}' "$WORK/runs" > "$WORK/new"
    merge "$WORK/new" '.runs += ($in | from_entries)'
  fi

  # Every push to main is a release. This list ignores page numbers, so read the
  # last 100 pushes only.
  gh api "repos/$repo/activity?ref=refs/heads/main&per_page=100" | jq -r --arg s "$since" '
    .[] | select(.timestamp >= $s and (.activity_type == "push" or .activity_type == "pr_merge" or .activity_type == "force_push"))
    | [.timestamp, .before, .after] | @tsv' > "$WORK/pushes"
  : > "$WORK/new"
  while IFS=$'\t' read -r at before after; do
    if jq -e --arg r "$repo" --arg a "$after" 'any(.releases[$r][]?; .head == $a)' "$WORK/detail.json" >/dev/null; then continue; fi
    credits=0
    if deploys "$repo" "$before" "$after"; then credits=$CREDITS; fi
    jq -nc --arg at "$at" --arg head "$after" --argjson c "$credits" '{at: $at, head: $head, credits: $c}' >> "$WORK/new"
  done < "$WORK/pushes"
  merge "$WORK/new" '.releases[$r] = ((.releases[$r] // []) + $in | sort_by(.at))' --arg r "$repo"
done

# Work out who each run was for, then what each release and issue cost.
jq -c --arg now "$NOW" --arg keep "$(date -u -d "$NOW -100 days" +%Y-%m-%d)" '
  def repo: split("#")[0];
  def num: split("#")[1] | tonumber;
  .synced_at = $now | .jobs_kept = true
  | .runs |= with_entries(select(.value.at >= $keep))
  | .releases |= map_values(map(select(.at >= $keep)))
  | (.prs | to_entries | group_by(.key | repo) | map({key: (.[0].key | repo), value: .}) | from_entries) as $prs
  | (.issues | to_entries | map({key: "\(.key | repo)\t\(.value.title)", value: (.key | num)}) | from_entries) as $titles
  | .runs |= with_entries((.key | repo) as $r | .value |= (
      . as $run
      # An issue run (the build loop) carries the issue title. Any other run
      # belongs to the PR open on its branch at the time.
      | if .event == "issues" then .pr = null | .issue = $titles["\($r)\t\(.title)"]
        else ([$prs[$r][]? | select(.value.branch == $run.branch and .value.opened <= $run.ended
                 and (.value.closed == null or .value.closed >= $run.at))] | last) as $p
          | .pr = (if $p then ($p.key | num) else null end)
          | .issue = ($p.value.issues[0] // null)
        end))
  | .runs as $runs
  | .releases |= with_entries(.key as $r | .value |= (
      . as $all
      | [range(length)] | map(. as $i | $all[$i] as $rel
        | ($all[$i - 1].at | if $i == 0 then "" else . end) as $after
        | [$runs | to_entries[] | select((.key | repo) == $r) | .value] as $mine
        | ([$mine[] | select(.event == "workflow_dispatch" and .at <= $rel.at and .ended >= $rel.at)] | first) as $run
        | [$prs[$r][]? | select(.value.merged != null and .value.into != "main"
            and .value.merged > $after and .value.merged <= ($run.at // $rel.at))] as $shipped
        | ([$shipped[].key | num]) as $nums
        | ([$shipped[].value.issues[]] | unique) as $issues
        | $rel + {
            prs: $nums, issues: $issues,
            run_minutes: ($run.minutes // 0),
            work_minutes: ([$mine[] | select((.pr != null and (.pr | IN($nums[])))
              or (.event == "issues" and .issue != null and .at > $after and (.issue | IN($issues[])))) | .minutes] | add // 0)
          }
        | .per_pr = (if ($nums | length) > 0 then ((.run_minutes + .work_minutes) / ($nums | length) | round) else null end))))
  | .by_issue = ([.runs | to_entries[] | select(.value.issue != null) | {k: "\(.key | repo)#\(.value.issue)", m: .value.minutes, b: (.value.event == "issues")}]
      | group_by(.k) | map({key: .[0].k, value: {minutes: (map(.m) | add), build_minutes: (map(select(.b).m) | add // 0)}}) | from_entries)
' "$WORK/detail.json" > "$WORK/done.json"

# The summary, and any warning not given before.
jq -n --arg now "$NOW" --arg first "${synced:-}" --arg as "$ACTIONS_START" --arg ns "$NETLIFY_START" \
  --slurpfile d "$WORK/done.json" --slurpfile s "$STATE" '
  def median: sort | if length == 0 then null elif length % 2 == 1 then .[length / 2 | floor] else (.[length / 2 - 1] + .[length / 2]) / 2 end;
  def repo: split("#")[0];
  $d[0] as $d | ($s[0].costs // {}) as $old
  | ($old.allowance // {actions_minutes: null, netlify_credits: null}) as $limit
  | [$d.runs | to_entries[] | select(.value.at >= $as) | {repo: (.key | repo), m: .value.minutes, at: .value.at}] as $runs
  | [$d.releases | to_entries[] | .key as $r | .value[] | select(.at >= $ns) | . + {repo: $r}] as $rel
  | {actions_minutes: ([$runs[].m] | add // 0), netlify_credits: ([$rel[].credits] | add // 0)} as $used
  | def warn($what; $unit; $start; $recent):
      ($limit[$what] // 0) as $max
      | if $max <= 0 then empty else
          ($used[$what] / $max * 100) as $pct
          | (if $pct >= 100 then 100 elif $pct >= 90 then 90 elif $pct >= 75 then 75 else empty end) as $step
          | ($recent / 7) as $daily
          | {key: "\($what):\($start):\($step)", at: $now, text: ("\($unit): \($used[$what]) of \($max) used since \($start) (\($pct | floor)%)"
              + (if $step == 100 then ". Over the limit."
                 elif $daily > 0 then ". At this week'"'"'s pace it runs out in about \((($max - $used[$what]) / $daily) | ceil) days."
                 else "." end))}
        end;
  ($now | fromdate - 7 * 86400 | todate) as $week
  | [ warn("actions_minutes"; "GitHub Actions minutes"; $as; ([$runs[] | select(.at >= $week).m] | add // 0)),
      warn("netlify_credits"; "Netlify credits"; $ns; ([$rel[] | select(.at >= $week).credits] | add // 0)),
      # A dear release: over twice the usual minutes per PR, judged against the
      # ten before it. Releases from before the first sync are only history.
      (if $first == "" then empty else
        $d.releases | to_entries[] | .key as $r | .value as $all | range($all | length) as $i | $all[$i]
        | select(.at > $first and .per_pr != null)
        | ([$all[:$i][] | .per_pr | select(. != null)] | .[-10:]) as $before
        | select(($before | length) >= 5) | ($before | median) as $usual
        | (.run_minutes + .work_minutes) as $total
        | select($total >= 30 and .per_pr > 2 * $usual)
        | {key: "release:\($r):\(.head[0:8])", at: $now,
           text: "\($r) release of \(.at[0:10]): \(.per_pr) minutes a PR against a usual \($usual | round) (\($total) minutes, PRs \([.prs[] | "#\(.)"] | join(", ")))."}
       end)
    ] as $all
  | ($old.flags // []) as $given
  | [$all[] | select(.key as $k | all($given[]; .key != $k))] as $new
  | {
      costs: {
        since: {actions_minutes: $as, netlify_credits: $ns}, synced_at: $now, allowance: $limit, used: $used,
        by_repo: ($d.releases | keys | map(. as $r | {key: $r, value: {
          minutes: ([$runs[] | select(.repo == $r).m] | add // 0),
          credits: ([$rel[] | select(.repo == $r).credits] | add // 0),
          releases: ([$rel[] | select(.repo == $r)] | length)}}) | from_entries),
        flags: (($given + $new)[-50:])
      },
      lines: [$new[].text]
    }' > "$WORK/summary.json"

# Written last, and only this key, so a sweep's own changes are kept.
cp "$WORK/done.json" "$DETAIL"
jq --slurpfile s "$WORK/summary.json" '.costs = $s[0].costs' "$STATE" > "$WORK/state.json"
cp "$WORK/state.json" "$STATE"
jq -r '.lines[]' "$WORK/summary.json"
