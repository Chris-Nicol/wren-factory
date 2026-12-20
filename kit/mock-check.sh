#!/usr/bin/env bash
# Photographs a signed-off mock beside the built app, for the build loop and
# the mock check. Starts the app in sample-data mode, takes the pictures and
# stops it again.
#
#   kit/mock-check.sh <mock.html> [out-dir]
#
# Environment: SERVE (the app's command that serves it from the sample data in
# $WREN_FIXTURE), URL (where it serves, default http://localhost:4173), WAIT
# (seconds to wait for it, default 180), PLAYWRIGHT_VERSION (default 1.49.1).
# Writes out-dir (default .wren-mock): fixture.json, mock-*.png, build-*.png,
# artboards.json and serve.log.
set -euo pipefail

MOCK=${1:?path to the mock file}
OUT=${2:-.wren-mock}
SERVE=${SERVE:?set SERVE to the mock_check.serve command}
URL=${URL:-http://localhost:4173}
WAIT=${WAIT:-180}
PW=${PLAYWRIGHT_VERSION:-1.49.1}
KIT=$(cd "$(dirname "$0")" && pwd)

mkdir -p "$OUT"
OUT=$(cd "$OUT" && pwd)

# Playwright: use one that's already there, else install it beside the output.
if ! node -e "require('playwright')" >/dev/null 2>&1; then
  npm install --silent --no-save --no-package-lock --prefix "$OUT/.pw" "playwright@$PW" >/dev/null
  export NODE_PATH="$OUT/.pw/node_modules${NODE_PATH:+:$NODE_PATH}"
  (cd "$OUT/.pw" && npx playwright install --with-deps chromium >/dev/null)
fi

node "$KIT/mock-shoot.cjs" extract "$MOCK" "$OUT/fixture.json" >/dev/null
export WREN_FIXTURE="$OUT/fixture.json"

setsid bash -c "$SERVE" > "$OUT/serve.log" 2>&1 &
server=$!
stop() { kill -- -"$server" 2>/dev/null || kill "$server" 2>/dev/null || true; }
trap stop EXIT

for _ in $(seq "$WAIT"); do
  if curl -fsS -o /dev/null "$URL"; then break; fi
  if ! kill -0 "$server" 2>/dev/null; then
    echo "The app stopped before serving. Last lines of $OUT/serve.log:" >&2
    tail -20 "$OUT/serve.log" >&2
    exit 1
  fi
  sleep 1
done
if ! curl -fsS -o /dev/null "$URL"; then
  echo "The app didn't answer at $URL within ${WAIT}s." >&2
  exit 1
fi

node "$KIT/mock-shoot.cjs" shoot "$MOCK" "$URL" "$OUT"
