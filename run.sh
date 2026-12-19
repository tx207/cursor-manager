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

# 3. Create a virtual environment only when one does not already exist. If an
# existing environment cannot load Qt, reinstalling it on every launch cannot
# fix missing system libraries (for example libGL.so.1) and can recurse through
# main.py's fallback. Fail clearly instead of repeatedly rebuilding the venv.
if [ -e ".venv/bin/python" ]; then
    echo "PySide6 in .venv could not be loaded; checking the underlying error:" >&2
    .venv/bin/python -c "import PySide6.QtWidgets" >&2 || true
    echo "Install the missing Python package or system library, then try again." >&2
    exit 1
fi

echo "Creating virtual environment and installing dependencies..."
python3 -m venv .venv
.venv/bin/pip install --upgrade pip
.venv/bin/pip install -r requirements.txt

exec .venv/bin/python main.py "$@"
