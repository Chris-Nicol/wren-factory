#!/usr/bin/env bash
# Puts the gate's findings together: is the PR small, and may it merge itself
# once the app's checks (and the reviewer, where it's on) pass?
#
# Environment: MEASURED_SMALL, SIZE and SIZE_REASON (gate.sh), TRUSTED and
# TRUST_REASON (trust.sh), NEW (the PR adds the settings), KIT_BUMP and
# KIT_REASON (pin.sh), TESTS_CHANGED, TESTS_JUDGE and TESTS_REASON (tests.sh),
# ASKS and ASKS_REASON (ask.sh), LABELS (the PR's labels, comma list) and SELF_MERGE
# (gate.self_merge: small or medium). Prints, and writes to GITHUB_OUTPUT when
# set: small=true|false, merges=true|false and reason. Always exits 0.
#
# merges: a kit bump, or a small PR labelled `small`; with SELF_MERGE=medium,
# any PR that measures small or medium. Never one that is untrusted, adds the
# settings, or changes the factory's rules and checks, or changes existing tests
# that the director judges. Where the reviewer judges them the PR is still never
# small, so automerge asks for the reviewer's pass.
set -euo pipefail

small=${MEASURED_SMALL:-false}
reason=${SIZE_REASON:-}
held=false
hold() { small=false; held=true; reason="$1; $reason"; }

if [ "${KIT_BUMP:-}" = "true" ]; then small=true; reason=${KIT_REASON:-kit bump}; fi
if [ "${ASKS:-}" = "true" ]; then hold "${ASKS_REASON:-}"; fi
if [ "${TESTS_CHANGED:-}" = "true" ]; then
  if [ "${TESTS_JUDGE:-}" = "reviewer" ]; then
    small=false
    reason="${TESTS_REASON:-}; $reason"
  else
    hold "${TESTS_REASON:-}"
  fi
fi
if [ "${NEW:-}" = "true" ]; then hold "adds the kit settings"; fi
if [ "${TRUSTED:-}" != "true" ]; then hold "${TRUST_REASON:-not trusted}"; fi

merges=false
if [ "$held" = false ]; then
  if [ "${KIT_BUMP:-}" = "true" ]; then
    merges=true
  elif [ "$small" = true ] && [[ ",${LABELS:-}," == *",small,"* ]]; then
    merges=true
  elif [ "${SELF_MERGE:-small}" = "medium" ]; then
    case "${SIZE:-}" in small|medium) merges=true ;; esac
  fi
fi

out=$(printf 'small=%s\nmerges=%s\nreason=%s\n' "$small" "$merges" "$reason")
echo "$out"
if [ -n "${GITHUB_OUTPUT:-}" ]; then
  echo "$out" >> "$GITHUB_OUTPUT"
fi
if [ -n "${GITHUB_STEP_SUMMARY:-}" ]; then
  {
    echo "### Small-change gate"
    echo "small: **$small**, merges itself once checks pass: **$merges** ($reason)"
  } >> "$GITHUB_STEP_SUMMARY"
fi
