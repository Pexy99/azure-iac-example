#!/usr/bin/env bash
set -euo pipefail

if [ "${1:-}" = "" ]; then
  echo "Usage: scripts/publish-function.sh <function-app-name>"
  exit 1
fi

cd function_app
func azure functionapp publish "$1" --python
