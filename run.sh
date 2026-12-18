#!/usr/bin/env bash
set -e

cd "$(dirname "$(readlink -f "$0")")"

# 1. Already have .venv with PySide6 -> launch app immediately
if [ -x ".venv/bin/python" ] && .venv/bin/python -c "import PySide6.QtWidgets" >/dev/null 2>&1; then
    exec .venv/bin/python main.py "$@"
fi

# 2. Machine already has PySide6 in current env -> run directly, no need to create .venv
if python3 -c "import PySide6.QtWidgets" >/dev/null 2>&1; then
    exec python3 main.py "$@"
fi

# 3. Need to create .venv and install dependencies
echo "Creating virtual environment and installing dependencies..."
python3 -m venv .venv
.venv/bin/pip install --upgrade pip
.venv/bin/pip install -r requirements.txt

exec .venv/bin/python main.py "$@"
