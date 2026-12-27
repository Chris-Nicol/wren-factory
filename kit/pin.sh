#!/usr/bin/env bash
# Decides whether a pull request only moves the app to a published kit release,
# so it may merge itself even though it touches .github/.
#
#   kit/pin.sh BASE HEAD
#
# A kit bump changes nothing but workflow files under .github/workflows/, and
# every line it changes is a `uses: KIT_REPO/.github/workflows/NAME.yml@vX.Y.Z`
# line whose tag moves up to one new version, with the rest of the line as it
# was, and no kit workflow is left behind on another version. That version must be a published, non-draft, non-prerelease release of
# KIT_REPO, and when KIT_SHA is set (the commit the kit runs from) the release
# must point at it, so the release being moved to is the one judging the move.
#
# Environment: KIT_REPO (owner/name), KIT_SHA (optional), and GH_TOKEN for the
# release lookup. RELEASE_LOOKUP names a command that prints a tag's commit,
# or nothing if the tag is not a published release (tests use it; the default
# asks GitHub). Prints kit_bump=true|false, kit_reason=..., kit_from=...,
# kit_to=..., and writes them to GITHUB_OUTPUT when that is set. Always exits 0.
set -euo pipefail

BASE=${1:?base}
HEAD=${2:?head}
KIT_REPO=${KIT_REPO:?kit repo, owner/name}
KIT_SHA=${KIT_SHA:-}

lookup() {
  if [ -n "${RELEASE_LOOKUP:-}" ]; then
    "$RELEASE_LOOKUP" "$1"
    return
  fi
  local published
  published=$(gh api "repos/$KIT_REPO/releases/tags/$1" \
    --jq 'select(.draft == false and .prerelease == false) | .tag_name' 2>/dev/null || true)
  [ "$published" = "$1" ] || return 0
  gh api "repos/$KIT_REPO/commits/$1" --jq .sha 2>/dev/null || true
}

repo_re=$(sed 's/[][\.*^$+?(){}|/]/\\&/g' <<<"$KIT_REPO")
# Group 1: everything before the tag; group 2: the tag; group 3: the rest.
uses_re="^([[:space:]]*(-[[:space:]]+)?uses:[[:space:]]*[\"']?${repo_re}/\.github/workflows/[A-Za-z0-9._-]+\.ya?ml@)(v[0-9]+\.[0-9]+\.[0-9]+)([\"']?[[:space:]]*(#.*)?)$"

reasons=()
from=()
to=()
files=0

while IFS= read -r path; do
  [ -z "$path" ] && continue
  files=$((files + 1))
  if ! [[ "$path" =~ ^\.github/workflows/[^/]+\.ya?ml$ ]]; then
    reasons+=("changes $path")
    continue
  fi
  old=()
  new=()
  while IFS= read -r line; do
    case "$line" in
      ---*|+++*) ;;
      -*) old+=("${line:1}") ;;
      +*) new+=("${line:1}") ;;
    esac
  done < <(git -c core.quotePath=false diff -U0 --no-renames "$BASE...$HEAD" -- "$path")
  if [ ${#old[@]} -ne ${#new[@]} ]; then
    reasons+=("$path adds or removes lines")
    continue
  fi
  for i in "${!old[@]}"; do
    if ! [[ "${old[$i]}" =~ $uses_re ]]; then
      reasons+=("$path changes a line that isn't a kit pin")
      break
    fi
    old_pre=${BASH_REMATCH[1]} old_tag=${BASH_REMATCH[3]} old_post=${BASH_REMATCH[4]}
    if ! [[ "${new[$i]}" =~ $uses_re ]]; then
      reasons+=("$path changes a line that isn't a kit pin")
      break
    fi
    new_pre=${BASH_REMATCH[1]} new_tag=${BASH_REMATCH[3]} new_post=${BASH_REMATCH[4]}
    if [ "$old_pre" != "$new_pre" ] || [ "$old_post" != "$new_post" ]; then
      reasons+=("$path changes more than the tag")
      break
    fi
    from+=("$old_tag")
    to+=("$new_tag")
  done
done < <(git -c core.quotePath=false diff --name-only --no-renames "$BASE...$HEAD")

if [ "$files" -eq 0 ]; then
  reasons+=("no changes")
fi

target=""
if [ ${#reasons[@]} -eq 0 ]; then
  if [ ${#to[@]} -eq 0 ]; then
    reasons+=("no kit pin moves")
  else
    target=$(printf '%s\n' "${to[@]}" | sort -u)
    if [ "$(wc -l <<<"$target")" -ne 1 ]; then
      reasons+=("moves to more than one kit version: $(tr '\n' ' ' <<<"$target")")
      target=""
    fi
  fi
fi

if [ -n "$target" ]; then
  for t in "${from[@]}"; do
    if [ "$t" = "$target" ] || [ "$(printf '%s\n%s\n' "$t" "$target" | sort -V | tail -1)" != "$target" ]; then
      reasons+=("$t to $target is not a move up")
      break
    fi
  done
fi

# Every kit workflow the app calls must end up on that one version, the ones
# this PR didn't touch included: an app never runs two kits at once.
if [ -n "$target" ] && [ ${#reasons[@]} -eq 0 ]; then
  others=$(git grep -hoE "${repo_re}/\.github/workflows/[A-Za-z0-9._-]+\.ya?ml@v[0-9]+\.[0-9]+\.[0-9]+" "$HEAD" -- .github/workflows \
    | sed 's/.*@//' | sort -u | grep -vxF "$target" | tr '\n' ' ' || true)
  if [ -n "$others" ]; then
    reasons+=("leaves other kit workflows on ${others% }")
  fi
fi

if [ -n "$target" ] && [ ${#reasons[@]} -eq 0 ]; then
  sha=$(lookup "$target")
  if [ -z "$sha" ]; then
    reasons+=("$target is not a published kit release")
  elif [ -n "$KIT_SHA" ] && [ "$sha" != "$KIT_SHA" ]; then
    reasons+=("$target is $sha but the kit judging this PR runs from $KIT_SHA")
  fi
fi

from_list=$(printf '%s\n' "${from[@]:-}" | sort -uV | tr '\n' ' ')
from_list=${from_list% }
if [ ${#reasons[@]} -eq 0 ]; then
  bump=true
  reason="kit bump $from_list to $target, nothing else changed"
else
  bump=false
  reason=$(printf '%s; ' "${reasons[@]}")
  reason=${reason%; }
fi

out=$(printf 'kit_bump=%s\nkit_reason=%s\nkit_from=%s\nkit_to=%s\n' "$bump" "$reason" "$from_list" "$target")
echo "$out"
if [ -n "${GITHUB_OUTPUT:-}" ]; then
  echo "$out" >> "$GITHUB_OUTPUT"
fi
