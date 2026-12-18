"""Windows-mode UI smoke test (headless).

Boots ``MainWindow`` with ``sys.platform`` patched to ``win32`` and a
simulated (empty) Windows registry, verifies the Windows backend is
selected, then screenshots every tab to prove the Win UI renders.

Run from the repository root:

    QT_QPA_PLATFORM=offscreen python scripts/win_ui_smoke.py [out_dir]

No real Windows machine is required; Win32 ``ctypes.windll`` calls are
left unavailable so guarded code paths exercise their error branches.
"""
from __future__ import annotations

import json
import os
import sys
import tempfile
import time
import types
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
OUT_DIR = Path(sys.argv[1]) if len(sys.argv) > 1 else ROOT

BASE = Path(tempfile.mkdtemp(prefix="cursor-shuffle-winui-"))
for sub in ("Roaming", "Local", "xdgcfg", "xdgc"):
    (BASE / sub).mkdir(parents=True, exist_ok=True)

os.environ["APPDATA"] = str(BASE / "Roaming")
os.environ["LOCALAPPDATA"] = str(BASE / "Local")
os.environ["XDG_CONFIG_HOME"] = str(BASE / "xdgcfg")
os.environ["XDG_CACHE_HOME"] = str(BASE / "xdgc")
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

# Pre-seed settings: skip first-run BLZ guide, no triggers, no hotkey.
cfg_dir = BASE / "Roaming" / "cursor-shuffle"
cfg_dir.mkdir(parents=True, exist_ok=True)
(cfg_dir / "settings.json").write_text(
    json.dumps(
        {
            "blz_guide_seen": True,
            "language": "en",
            "shuffle_triggers": [],
            "hotkey": "",
            "size": 24,
        }
    ),
    encoding="utf-8",
)

sys.path.insert(0, str(ROOT))

# Import PySide6 FIRST while the platform is still the real host OS
# (PySide6 calls os.add_dll_directory when it sees sys.platform == "win32").
from PySide6.QtWidgets import QApplication  # noqa: E402

# Simulate the Windows platform BEFORE importing the app.
sys.platform = "win32"


# --- Simulated Windows registry (empty) -------------------------------------
class _FakeKey:
    def __enter__(self):
        return self

    def __exit__(self, *args):
        return False

    def Close(self):
        pass


fake_winreg = types.ModuleType("winreg")
fake_winreg.HKEY_CURRENT_USER = 0x80000001
fake_winreg.HKEY_LOCAL_MACHINE = 0x80000002
fake_winreg.REG_SZ = 1
fake_winreg.REG_DWORD = 4


def _open_key(*args, **kwargs):
    raise FileNotFoundError("simulated: no such registry key")


fake_winreg.OpenKey = _open_key
fake_winreg.QueryValueEx = lambda *a, **k: (_ for _ in ()).throw(FileNotFoundError())
fake_winreg.CreateKey = lambda *a, **k: _FakeKey()
fake_winreg.CreateKeyEx = lambda *a, **k: _FakeKey()
fake_winreg.SetValueEx = lambda *a, **k: None
fake_winreg.DeleteValue = lambda *a, **k: None
sys.modules["winreg"] = fake_winreg


def _sample_colors(pix) -> int:
    img = pix.toImage()
    colors = set()
    for y in range(0, img.height(), max(1, img.height() // 40)):
        for x in range(0, img.width(), max(1, img.width() // 40)):
            colors.add(img.pixelColor(x, y).rgba())
    return len(colors)


def main() -> int:
    app = QApplication(["cursor-shuffle"])

    from cursor_shuffle import ui as ui_module
    from cursor_shuffle.platform_factory import get_backend

    backend = get_backend()
    print("backend class :", type(backend).__name__)
    assert type(backend).__name__ == "WindowsBackend", "expected Windows backend"

    window = ui_module.MainWindow(start_hidden=False)
    window.show()

    deadline = time.time() + 1.5  # let the 600 ms single-shot timers fire
    while time.time() < deadline:
        app.processEvents()
        time.sleep(0.02)

    print("window title  :", window.windowTitle())
    print("window size   :", f"{window.width()}x{window.height()}")
    print("visible       :", window.isVisible())
    print("themes loaded :", len(window._themes))
    assert window.isVisible(), "window not visible"
    assert window.width() >= 1000 and window.height() >= 700, "window too small"

    from PySide6.QtWidgets import QTabWidget

    tabs = window.findChild(QTabWidget)
    assert tabs is not None, "tab widget not found"
    print("tabs          :", [tabs.tabText(i) for i in range(tabs.count())])

    failures = 0
    for i in range(tabs.count()):
        tabs.setCurrentIndex(i)
        for _ in range(10):
            app.processEvents()
            time.sleep(0.02)
        pix = window.grab()
        out = OUT_DIR / f"win_ui_smoke_tab{i}.png"
        saved = pix.save(str(out))
        colors = _sample_colors(pix)
        print(f"tab {i} '{tabs.tabText(i)}' :", "saved" if saved else "FAILED",
              f"{pix.width()}x{pix.height()}", "colors:", colors, "->", out)
        if not saved or pix.isNull() or colors <= 3:
            failures += 1

    window.close()
    app.processEvents()
    if failures:
        print(f"SMOKE FAILED ({failures} blank/missing tab screenshots)")
        return 1
    print("SMOKE OK")
    return 0


if __name__ == "__main__":
    sys.exit(main())
