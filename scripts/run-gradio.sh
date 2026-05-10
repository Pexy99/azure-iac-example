#!/usr/bin/env bash
set -euo pipefail

cd gradio_app

if [ ! -x .venv/bin/python ]; then
  python3 -m venv .venv
  .venv/bin/python -m pip install -r requirements.txt
fi

if [ -f .env ]; then
  set -a
  . ./.env
  set +a
fi

export GRADIO_SERVER_PORT="${GRADIO_SERVER_PORT:-8008}"

.venv/bin/python app.py
