#!/bin/bash
set -euo pipefail
ROOT="$(cd -- "$(dirname "${BASH_SOURCE[0]}")" && pwd -P)"
cd "$ROOT"
PYTHON="$ROOT/.venv/bin/python"
PORT="${SENTINELAI_PORT:-8501}"
if [[ ! -x "$PYTHON" ]]; then
  echo "Run ./setup.sh first." >&2
  exit 1
fi
if [[ "${1:-}" != --with-lifecycle-lock ]]; then
  exec "$PYTHON" scripts/lifecycle_lock.py start
fi
if [[ ! "$PORT" =~ ^[0-9]{1,5}$ ]] || (( 10#$PORT < 1 || 10#$PORT > 65535 )); then
  echo "SENTINELAI_PORT must be an integer between 1 and 65535." >&2
  exit 1
fi
PORT=$((10#$PORT))
if ! PYTHONPATH="$ROOT/src" "$PYTHON" scripts/check_deployment.py; then
  echo "Startup checks failed. See README.md for setup and artifact recovery." >&2
  exit 1
fi
mkdir -p .runtime
STATE=".runtime/server.pid"
LOG=".runtime/streamlit.log"
URL="http://127.0.0.1:$PORT"
open_browser() {
  if [[ "${SENTINELAI_NO_BROWSER:-0}" != 1 ]]; then
    open "$URL" || echo "Open $URL in your browser."
  fi
}
if [[ -s "$STATE" ]]; then
  read -r PID SAVED_PORT < "$STATE" || true
  if [[ "$PID" =~ ^[0-9]+$ ]] && [[ "$SAVED_PORT" =~ ^[0-9]{1,5}$ ]] && kill -0 "$PID" 2>/dev/null; then
    if [[ "$(ps -p "$PID" -o command=)" != *"$ROOT/app/main.py"* ]]; then
      echo "The PID file points to another process. Run ./stop.sh to clear it." >&2
      exit 1
    fi
    URL="http://127.0.0.1:$SAVED_PORT"
    if ! curl -fsS --max-time 1 "$URL/_stcore/health" >/dev/null 2>&1; then
      echo "The recorded SentinelAI server is unresponsive. Run ./stop.sh before retrying." >&2
      exit 1
    fi
    echo "SentinelAI is already running at $URL"
    open_browser
    exit 0
  fi
fi
"$PYTHON" -c 'import socket,sys; s=socket.socket(); s.bind(("127.0.0.1",int(sys.argv[1]))); s.close()' "$PORT"
PID="$(PYTHONPATH="$ROOT/src" "$PYTHON" - "$ROOT" "$PORT" "$LOG" <<'PYTHON_CODE'
import subprocess
import sys
from pathlib import Path

root, port, log = sys.argv[1:]
with open(log, "wb") as stream:
    process = subprocess.Popen(
        [sys.executable, "-m", "streamlit", "run", str(Path(root) / "app/main.py"),
         "--server.headless", "true", "--server.address", "127.0.0.1",
         "--server.port", port, "--browser.gatherUsageStats", "false"],
        stdin=subprocess.DEVNULL, stdout=stream, stderr=subprocess.STDOUT,
        cwd=root, start_new_session=True,
    )
print(process.pid)
PYTHON_CODE
)"
printf '%s %s\n' "$PID" "$PORT" > "$STATE"
for ((attempt=0; attempt<60; attempt++)); do
  if ! kill -0 "$PID" 2>/dev/null; then break; fi
  if curl -fsS --max-time 1 "$URL/_stcore/health" >/dev/null 2>&1; then
    echo "SentinelAI is running at $URL"
    open_browser
    exit 0
  fi
  sleep 0.25
done
kill "$PID" 2>/dev/null || true
echo "The server did not become healthy. See $LOG." >&2
exit 1
