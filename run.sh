#!/usr/bin/env bash
# Career Quest - one-click start for macOS / Linux.
set -euo pipefail
cd "$(dirname "$0")"

PY=${PYTHON:-python3}

if [ ! -d ".venv" ]; then
  echo "[1/3] Creating virtual environment..."
  "$PY" -m venv .venv
fi

echo "[2/3] Installing dependencies..."
./.venv/bin/python -m pip install --upgrade pip --quiet
./.venv/bin/python -m pip install -r requirements.txt --quiet

echo "[3/3] Starting Career Quest on http://127.0.0.1:8000"
exec ./.venv/bin/python -m uvicorn backend.app:app --host 127.0.0.1 --port 8000
