#!/usr/bin/env bash
# Starts or stops the app for the pre-ask reviewer. The app is built and served
# with the settings in REVIEW_ENV, which point its Supabase address at the stub
# (a dead local address), so nothing it does can reach the live database.
#
#   kit/review-serve.sh start|stop
#
# Environment: SERVE (the app's review.serve), URL (where it answers, default
# http://localhost:4173), WAIT (seconds, default 180), REVIEW_ENV (KEY=value
# lines), OUT (default .wren-review). Writes OUT/serve.log and OUT/serve.pid.
set -euo pipefail

CMD=${1:?start or stop}
OUT=${OUT:-.wren-review}
URL=${URL:-http://localhost:4173}
WAIT=${WAIT:-180}
mkdir -p "$OUT"
PID="$OUT/serve.pid"

stop() {
  if [ -f "$PID" ]; then
    pid=$(cat "$PID")
    kill -- -"$pid" 2>/dev/null || kill "$pid" 2>/dev/null || true
    for _ in $(seq 20); do kill -0 "$pid" 2>/dev/null || break; sleep 0.5; done
    rm -f "$PID"
  fi
}

case "$CMD" in
  stop)
    stop
    echo "stopped"
    ;;
  start)
    SERVE=${SERVE:?set SERVE to the review.serve command}
    stop
    while IFS= read -r line; do
      [ -n "$line" ] || continue
      key=${line%%=*}
      if [[ ! "$key" =~ ^[A-Za-z_][A-Za-z0-9_]*$ ]]; then
        echo "review.env has a bad name: $key" >&2
        exit 1
      fi
      export "$key=${line#*=}"
    done <<<"${REVIEW_ENV:-}"
    setsid bash -c "$SERVE" > "$OUT/serve.log" 2>&1 < /dev/null &
    echo $! > "$PID"
    for _ in $(seq "$WAIT"); do
      if curl -fs -o /dev/null "$URL"; then echo "serving at $URL"; exit 0; fi
      if ! kill -0 "$(cat "$PID")" 2>/dev/null; then
        echo "The app stopped before serving. Last lines of $OUT/serve.log:" >&2
        tail -20 "$OUT/serve.log" >&2
        rm -f "$PID"
        exit 1
      fi
      sleep 1
    done
    echo "The app didn't answer at $URL within ${WAIT}s." >&2
    stop
    exit 1
    ;;
  *)
    echo "usage: review-serve.sh start|stop" >&2
    exit 2
    ;;
esac
