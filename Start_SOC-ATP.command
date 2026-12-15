#!/bin/bash
set -eu
cd "$(dirname "$0")"
if [[ ! -x .venv/bin/python || ! -d cloud/web/node_modules || ! -f cloud/web/.next/BUILD_ID ]]; then
  ./setup.sh
fi
exec .venv/bin/python scripts/local_services.py start
