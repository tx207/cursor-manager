"""Shared test bootstrap: headless Qt plus the project root on sys.path."""

from __future__ import annotations

import os
import sys
from pathlib import Path

# Qt must stay headless on CI and on developer machines without a display.
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

# Make ``import cursor_shuffle`` work regardless of how pytest was invoked
# (``pytest`` vs ``python -m pytest``), where it was invoked from, and which
# test module happens to be collected first.
PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))
