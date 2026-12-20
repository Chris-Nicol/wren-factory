#!/usr/bin/env bash
# Works out what the gate does with a PR's measured size: which `size:` label
# it carries, and whether it measured bigger than the size agreed in its spec
# (the PR's `small` or `big` label; neither means medium).
#
# Environment: SIZE (small|medium|big, from gate.sh), SIZE_REASON, LABELS (the
# PR's labels, comma list), DIRECTOR. Prints, and writes to GITHUB_OUTPUT when
# set: label (the size label to set), stale (other size labels to remove, comma
# list), over=true|false, drop_small=true|false, and comment (empty unless the
# director needs telling). Always exits 0.
set -euo pipefail

SIZE=${SIZE:?small, medium or big}
SIZE_REASON=${SIZE_REASON:-}
LABELS=${LABELS:-}
DIRECTOR=${DIRECTOR:?director login}

has() { [[ ",$LABELS," == *",$1,"* ]]; }
rank() { case "$1" in small) echo 1 ;; medium) echo 2 ;; big) echo 3 ;; esac; }

label="size: $SIZE"
stale=()
for s in small medium big; do
  if [ "$s" != "$SIZE" ] && has "size: $s"; then stale+=("size: $s"); fi
done

agreed=medium
if has big; then agreed=big; elif has small; then agreed=small; fi

over=false
drop_small=false
comment=""
if [ "$(rank "$SIZE")" -gt "$(rank "$agreed")" ]; then
  over=true
  has small && drop_small=true
  # Say so when the measure changes, or when a small label is still on.
  if ! has "$label" || [ "$drop_small" = true ]; then
    if [ "$SIZE" = big ]; then
      next="Treat it as big: it waits for $DIRECTOR to sign off the deploy preview against the spec's acceptance criteria."
    else
      next="Not small, so this waits for $DIRECTOR."
    fi
    comment="Measured **$SIZE**, agreed $agreed: $SIZE_REASON. $next"
  fi
fi

stale_list=$(IFS=,; echo "${stale[*]}")
out=$(printf 'label=%s\nstale=%s\nover=%s\ndrop_small=%s\ncomment=%s\n' \
  "$label" "$stale_list" "$over" "$drop_small" "$comment")
echo "$out"
if [ -n "${GITHUB_OUTPUT:-}" ]; then
  echo "$out" >> "$GITHUB_OUTPUT"
fi
