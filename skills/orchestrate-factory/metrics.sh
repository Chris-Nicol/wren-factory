#!/usr/bin/env bash
# Crew metrics: how long each issue spent in each phase, its builds, and what
# was reworked. Everything is read from GitHub's own history, so a missed run
# loses nothing.
#
#   metrics.sh METRICS_FILE STATE_FILE OWNER/REPO...
#
# Writes one record per issue to METRICS_FILE, sets the `metrics` key of
# STATE_FILE to this week's and last week's summary, and prints that summary.
# The first run reads every issue; later runs read open work and whatever
# changed. An issue GitHub would not serve keeps its old record, is named on
# stderr, and is read again next time; the exit code is then 1.
#
# Needs gh and jq. NOW (an ISO time in UTC) overrides the clock for tests.
set -euo pipefail

# One issue's record. Input: {repo, issue, timeline, prs, runs, now}.
# shellcheck disable=SC2016
RECORD='
def ts: if . == null then null else fromdate end;
def hours($a; $b): if $a == null or $b == null or $b < $a then null else (($b - $a) / 36 | round / 100) end;
def times($e; $name): [.timeline[] | select(.event == $e and .label.name == $name) | .created_at | ts];
(.now | ts) as $now
| [.issue.labels[].name] as $labels
| (times("labeled"; "stage: defining") | min) as $defining
| (times("labeled"; "stage: ready") | min) as $ready
| (times("labeled"; "stage: shipped") | max) as $shipped
| [.prs[].created_at | ts] as $prs
| ($prs | min) as $opened
| (if any(.prs[]; .state == "open") then null else ([.prs[].merged_at | ts] | max) end) as $merged
| (.issue.closed_at | ts // $now) as $end
| ([.timeline[] | select((.event == "labeled" or .event == "unlabeled") and (.label.name // "" | startswith("needs-")))]
   | reduce .[] as $e ({from: null, spans: []};
       if $e.event == "labeled" then .from //= ($e.created_at | ts)
       elif .from != null then .spans += [[.from, ($e.created_at | ts)]] | .from = null
       else . end)
   | .spans + (if .from then [[.from, $end]] else [] end)) as $needs
# Time an open question held the build is the answer taking its time, not the crew.
| (if $ready == null or $opened == null or $opened < $ready then null
   else [$needs[] | ([.[1], $opened] | min) - ([.[0], $ready] | max) | select(. > 0)] | add // 0 end) as $answering
| [.prs[] | (.created_at | ts) as $pr
    # The build run that opened the PR can still be pushing to it.
    | ([.run_end | ts, $pr] | max) as $from
    | .commits[] | {at: .commit.committer.date, parents: (.parents | length), message: .commit.message}
    | select((.at | ts) > $from)] as $later
| {
    title: .issue.title,
    lane: ([$labels[] | select(startswith("lane: ")) | ltrimstr("lane: ")][0]),
    size: ([$labels[] | select(. == "small" or . == "big")][0] // "medium"),
    # A shipped issue can still carry an earlier label.
    stage: ([("shipped", "review", "building", "ready", "defining") | select("stage: " + . | IN($labels[]))][0]),
    shipped_at: (if $shipped then $shipped | todate else null end),
    hours: {
      defining: hours($defining; $ready),
      building: (if $answering == null then null else hours($ready + $answering; $opened) end),
      answering: (if $answering == null then null else hours(0; $answering) end),
      review: hours($opened; $merged),
      release: hours($merged; $shipped)
    },
    needs_director_hours: hours(0; [$needs[] | .[1] - .[0] | select(. > 0)] | add // 0),
    builds: [.runs[] as $r | $r | {
      run: .id, at: .created_at,
      minutes: (if .status == "completed" then ((.updated_at | ts) - (.run_started_at | ts)) / 6 | round / 10 else null end),
      result: (if .status != "completed" then "running"
               elif .conclusion == "cancelled" then "cancelled"
               elif .conclusion != "success" then "failed"
               elif any($prs[]; . >= ($r.run_started_at | ts) and . <= ($r.updated_at | ts)) then "ok"
               elif any($needs[]; .[0] >= ($r.run_started_at | ts) and .[0] <= ($r.updated_at | ts)) then "asked"
               else "nothing" end)}],
    rework_at: [$later[] | select(.parents < 2 and (.message | test("Wren-Review: fix") | not)) | .at],
    clashes_at: [$later[] | select(.parents > 1) | .at],
    prs: [.prs[].number]
  }'

# The two weekly summaries. Input: the metrics file.
# shellcheck disable=SC2016
SUMMARY='
def median: sort | if length == 0 then null
  elif length % 2 == 1 then .[(length - 1) / 2]
  else ((.[length / 2 - 1] + .[length / 2]) * 50 | round / 100) end;
def week($from; $to):
  def within: . != null and (fromdate > $from and fromdate <= $to);
  (.issues | to_entries) as $all
  | [$all[] | select(.value.shipped_at | within)] as $done
  | (["defining", "building", "answering", "review", "release"]
     | map({key: ., value: (. as $p | [$done[].value.hours[$p] | values])}) | from_entries) as $spent
  | ($spent | map_values(add // 0 | . * 100 | round / 100)) as $total
  | {
      shipped: ($done | length),
      median_hours: ($spent | map_values(median)),
      total_hours: $total,
      slowest: (if ($done | length) == 0 then null else $total | to_entries | max_by(.value) | .key end),
      longest: ([$done[] | .key as $i | .value.hours | to_entries[] | select(.value != null)
                 | {issue: $i, phase: .key, hours: .value}] | max_by(.hours)),
      needs_director_hours: ([$done[].value.needs_director_hours] | add // 0 | . * 100 | round / 100),
      builds: ([$all[].value.builds[] | select(.at | within)] | length),
      builds_with_nothing_to_do: ([$all[].value.builds[] | select(.result == "nothing" and (.at | within))] | length),
      questions: [$all[] | .key as $i | .value.builds[] | select(.result == "asked" and (.at | within)) | $i],
      failed_builds: [$all[] | .key as $i | .value.builds[] | select(.result == "failed" and (.at | within)) | $i],
      reworked: [$all[] | select(any(.value.rework_at[]; within)) | .key],
      clashed: ([$all[] | select(any(.value.clashes_at[]; within))] | length)
    };
($now | fromdate) as $t
| {updated_at: $now, this_week: week($t - 604800; $t), last_week: week($t - 1209600; $t - 604800)}'

# Every page of a list, as one array.
pages() { # path with a query string
  local n=1 got
  while :; do
    got=$(gh api "$1&per_page=100&page=$n") || return 1
    jq -c '.[]' <<<"$got"
    [ "$(jq length <<<"$got")" -eq 100 ] || break
    n=$((n + 1))
  done | jq -s .
}

# The Build runs an issue's "stage: ready" labels started, with every attempt.
runs_for() { # repo, title, timeline file
  local at to got run id attempt
  jq -r '.[] | select(.event == "labeled" and .label.name == "stage: ready") | .created_at' "$3" |
    while IFS= read -r at; do
      to=$(jq -rn --arg at "$at" '$at | fromdate + 120 | todate')
      got=$(gh api "repos/$1/actions/workflows/build.yml/runs?created=$at..$to&per_page=100") || return 1
      # Runs carry the issue's title, not its number. A renamed issue matches
      # only when nothing else was built in the same two minutes.
      run=$(jq -c --arg title "$2" '
        [.workflow_runs[] | select(.conclusion != "skipped")]
        | ([.[] | select(.display_title == $title)] | sort_by(.created_at)[0]) // (if length == 1 then .[0] else empty end)' <<<"$got")
      [ -n "$run" ] || continue
      id=$(jq -r .id <<<"$run")
      for ((attempt = 1; attempt < $(jq -r .run_attempt <<<"$run"); attempt++)); do
        gh api "repos/$1/actions/runs/$id/attempts/$attempt" || return 1
      done
      printf '%s\n' "$run"
    done | jq -s 'unique_by([.id, .run_attempt])'
}

one() { # repo, issue number, output dir
  local repo=$1 n=$2 dir=$3 tmp title pr
  tmp=$(mktemp -d "$dir/tmp.XXXXXX")
  gh api "repos/$repo/issues/$n" > "$tmp/issue"
  pages "repos/$repo/issues/$n/timeline?" > "$tmp/timeline"
  title=$(jq -r .title "$tmp/issue")
  runs_for "$repo" "$title" "$tmp/timeline" > "$tmp/runs"
  : > "$tmp/prs"
  for pr in $(jq -r --arg repo "$repo" --arg n "$n" '
      [.[] | select(.event == "cross-referenced") | .source.issue
       | select(.pull_request and .repository.full_name == $repo)
       | select(.body // "" | test("\\b(close[sd]?|fix(e[sd])?|resolve[sd]?):?\\s+#" + $n + "\\b"; "i"))
       | .number] | unique[]' "$tmp/timeline"); do
    gh api "repos/$repo/pulls/$pr" > "$tmp/pr"
    # A closed PR that never merged isn't how the work landed, and a fork's PR
    # isn't the crew's.
    jq -e --arg repo "$repo" '(.merged_at or .state == "open") and .head.repo.full_name == $repo' "$tmp/pr" > /dev/null || continue
    pages "repos/$repo/pulls/$pr/commits?" > "$tmp/commits"
    jq -c --slurpfile commits "$tmp/commits" --slurpfile runs "$tmp/runs" '
      .created_at as $at
      | {number, state, created_at, merged_at, commits: $commits[0],
         run_end: ([$runs[0][] | select(.status == "completed" and .run_started_at <= $at and .updated_at >= $at) | .updated_at] | max)}' \
      "$tmp/pr" >> "$tmp/prs"
  done
  jq -n --arg repo "$repo" --arg now "$NOW" --slurpfile issue "$tmp/issue" --slurpfile timeline "$tmp/timeline" \
    --slurpfile runs "$tmp/runs" --slurpfile prs "$tmp/prs" \
    '{repo: $repo, now: $now, issue: $issue[0], timeline: $timeline[0], runs: $runs[0], prs: $prs}' |
    jq --arg key "$repo#$n" "{(\$key): ($RECORD)}" > "$tmp/record"
  mv "$tmp/record" "$dir/${repo//\//_}_$n.json"
}

if [ "${1:-}" = "--one" ]; then
  shift
  one "$@"
  exit
fi

METRICS=${1:?metrics file}
STATE=${2:?state file}
shift 2
[ $# -gt 0 ] || { echo "Name at least one repo." >&2; exit 2; }
NOW=${NOW:-$(date -u +%Y-%m-%dT%H:%M:%SZ)}
export NOW
WORK=$(mktemp -d)
trap 'rm -rf "$WORK"' EXIT

if [ -s "$METRICS" ]; then cp "$METRICS" "$WORK/old"; else echo '{"issues":{}}' > "$WORK/old"; fi
jq -e '.issues | type == "object"' "$WORK/old" > /dev/null
since=$(jq -r 'if .updated_at then .updated_at | fromdate - 3600 | todate else "" end' "$WORK/old")

for repo in "$@"; do
  # Only work that went through the stages counts. A roadmap parent isn't
  # built, and an idea hasn't started.
  pages "repos/$repo/issues?state=all" > "$WORK/issues"
  jq -r --arg repo "$repo" --arg since "$since" '
    .[] | select(.pull_request | not)
    | [.labels[].name] as $l
    | select(any($l[]; startswith("stage: ")) and ($l | index("stage: idea") | not) and ($l | index("roadmap") | not))
    | select(.state == "open" or ($l | index("stage: shipped")))
    | "\($repo) \(.number) \(if .state == "open" or $since == "" or .updated_at >= $since then "read" else "keep" end)"' \
    "$WORK/issues" >> "$WORK/list"
done
touch "$WORK/list"

mkdir "$WORK/out"
awk '$3 == "read" { print $1, $2 }' "$WORK/list" > "$WORK/read"
# shellcheck disable=SC2016
xargs -r -P 10 -L 1 bash -c '"$0" --one "$2" "$3" "$1" || echo "Not read: $2#$3" >&2' "$0" "$WORK/out" < "$WORK/read"

find "$WORK/out" -maxdepth 1 -name '*.json' -exec cat {} + | jq -s 'add // {}' > "$WORK/new"
jq -Rn '[inputs | split(" ") | "\(.[0])#\(.[1])"]' "$WORK/list" > "$WORK/keys"
missed=$(($(wc -l < "$WORK/read") - $(jq length "$WORK/new")))

# Repos not named this time keep their records. After a miss, updated_at stays
# where it was, so the next run looks again from there.
jq --slurpfile new "$WORK/new" --slurpfile keys "$WORK/keys" --arg now "$NOW" --argjson missed "$missed" \
  --args '
  ($ARGS.positional | map({key: ., value: true}) | from_entries) as $repos
  | ($keys[0] | map({key: ., value: true}) | from_entries) as $live
  | .updated_at = (if $missed > 0 then .updated_at else $now end)
  | .issues = ((.issues | with_entries(select(($repos[.key | split("#")[0]] | not) or $live[.key]))) + $new[0])' \
  "$@" < "$WORK/old" > "$WORK/metrics"
jq -e '.issues' "$WORK/metrics" > /dev/null
jq --arg now "$NOW" "$SUMMARY" "$WORK/metrics" > "$WORK/summary"

# Write beside the target, then swap, so a reader never sees half a file.
put() { # source, target
  cp "$1" "$2.tmp.$$"
  mv "$2.tmp.$$" "$2"
}
put "$WORK/metrics" "$METRICS"
jq --slurpfile m "$WORK/summary" '.metrics = $m[0]' "$STATE" > "$WORK/state"
put "$WORK/state" "$STATE"
cat "$WORK/summary"
[ "$missed" -eq 0 ]
