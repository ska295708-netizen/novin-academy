#!/usr/bin/env bash
set -e
cd "$(dirname "$0")"

if [ -x ".venv/bin/python" ]; then
  PY=".venv/bin/python"
elif command -v python3 >/dev/null 2>&1; then
  PY="python3"
elif command -v python >/dev/null 2>&1; then
  PY="python"
else
  echo "[ERROR] Python 3.10+ is not installed."
  exit 1
fi

if ! "$PY" -c "import onnxruntime, numpy" >/dev/null 2>&1; then
  echo "First-time setup: installing required packages..."
  "$PY" -m pip install -r requirements.txt
fi

echo "Starting Novin Academy and opening browser..."
"$PY" web/server.py --open
