#!/bin/bash
set -euo pipefail
cd "$(dirname "${BASH_SOURCE[0]}")"
if [[ ! -x .venv/bin/python ]]; then
  python3.12 -m venv .venv
fi
.venv/bin/python -c 'import sys; assert sys.version_info[:2] == (3, 12), "Python 3.12 required"'
.venv/bin/python -m pip install -r requirements-dev.txt
.venv/bin/python -m pip check
.venv/bin/python -m pip install -r cloud/api/requirements.txt
(cd cloud/web && npm ci && NEXT_TELEMETRY_DISABLED=1 npm run build)
echo "Setup complete. Run ./start.sh."
