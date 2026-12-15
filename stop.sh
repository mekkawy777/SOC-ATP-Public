#!/bin/bash
set -euo pipefail
ROOT="$(cd -- "$(dirname "${BASH_SOURCE[0]}")" && pwd -P)"
cd "$ROOT"
STATE=".runtime/server.pid"
if [[ ! -s "$STATE" ]]; then
  echo "No SentinelAI server started by ./start.sh is running."
  exit 0
fi
if [[ "${1:-}" != --with-lifecycle-lock && -x .venv/bin/python ]]; then
  exec .venv/bin/python scripts/lifecycle_lock.py stop
fi
read -r PID PORT < "$STATE" || true
if [[ "$PID" =~ ^[0-9]+$ ]] && kill -0 "$PID" 2>/dev/null; then
  if [[ "$(ps -p "$PID" -o command=)" == *"$ROOT/app/main.py"* ]]; then
    kill -TERM "$PID"
    for ((attempt=0; attempt<40; attempt++)); do
      if ! kill -0 "$PID" 2>/dev/null || [[ "$(ps -p "$PID" -o stat=)" == *Z* ]]; then break; fi
      sleep 0.25
    done
    if curl -fsS --max-time 1 "http://127.0.0.1:$PORT/_stcore/health" >/dev/null 2>&1; then
      echo "Server is still responding. No forced termination was attempted." >&2
      exit 1
    fi
  fi
fi
: > "$STATE"
echo "SentinelAI stopped. Project data remains in place."
