"""Windows-specific tests for Cursor Shuffle."""
from __future__ import annotations

import importlib
import os
import pkgutil
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import MagicMock, patch

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))


class TestWindowsBackend(unittest.TestCase):
    """Tests for Windows platform backend."""

    def setUp(self) -> None:
        # Mock Windows-only modules
        self.winreg_patcher = patch.dict(sys.modules, {
            "winreg": MagicMock(),
            "ctypes.wintypes": MagicMock(),
        })
        self.winreg_patcher.start()
        self.tempdir = tempfile.TemporaryDirectory()
        self.env_patcher = patch.dict(os.environ, {
            "LOCALAPPDATA": self.tempdir.name,
            "APPDATA": self.tempdir.name,
        })
        self.env_patcher.start()

    def tearDown(self) -> None:
        self.env_patcher.stop()
        self.tempdir.cleanup()
        self.winreg_patcher.stop()

    def test_windows_backend_import(self) -> None:
        """Test that Windows backend can be imported on non-Windows."""
        # This should work because we mock winreg
        from cursor_shuffle.windows.platform_backend import WindowsBackend
        backend = WindowsBackend()
        self.assertIsNotNone(backend)

    def test_windows_theme_dir(self) -> None:
        """Test Windows theme directory path."""
        from cursor_shuffle.windows.platform_backend import WindowsBackend
        with patch.dict("os.environ", {"LOCALAPPDATA": r"C:\Users\Test\AppData\Local"}):
            backend = object.__new__(WindowsBackend)
            theme_dir = backend._get_theme_dir()
            expected = Path(r"C:\Users\Test\AppData\Local") / "cursor-shuffle" / "themes"
            self.assertEqual(theme_dir, expected)

    def test_settings_dir(self) -> None:
        """Test Windows settings directory path."""
        from cursor_shuffle.windows.platform_backend import WindowsBackend
        with patch.dict("os.environ", {"APPDATA": r"C:\Users\Test\AppData\Roaming"}):
            backend = object.__new__(WindowsBackend)
            settings_dir = backend._get_settings_dir()
            expected = Path(r"C:\Users\Test\AppData\Roaming") / "cursor-shuffle"
            self.assertEqual(settings_dir, expected)

    def test_canonical_to_win_mapping(self) -> None:
        """Test canonical role to Windows registry name mapping."""
        from cursor_shuffle.windows.platform_backend import CANONICAL_TO_WIN
        self.assertEqual(CANONICAL_TO_WIN["default"], "Arrow")
        self.assertEqual(CANONICAL_TO_WIN["pointer"], "Hand")
        self.assertEqual(CANONICAL_TO_WIN["wait"], "Wait")
        self.assertEqual(CANONICAL_TO_WIN["text"], "IBeam")

    def test_win_cursor_map(self) -> None:
        """Test Windows registry name to canonical role mapping."""
        from cursor_shuffle.windows.platform_backend import WIN_CURSOR_MAP
        self.assertEqual(WIN_CURSOR_MAP["Arrow"], "default")
        self.assertEqual(WIN_CURSOR_MAP["Hand"], "pointer")
        self.assertEqual(WIN_CURSOR_MAP["Wait"], "wait")

    def test_apply_uses_shared_native_theme_layout(self) -> None:
        from cursor_shuffle.windows import platform_backend as module

        backend = module.WindowsBackend()
        theme = backend._get_theme_dir() / "Demo"
        cursors = theme / "cursors"
        cursors.mkdir(parents=True)
        (theme / "index.theme").write_text(
            "[Icon Theme]\nName=Demo\nPlatform=Windows\nCursorFormat=cur-ani\n",
            encoding="utf-8",
        )
        (cursors / "default.cur").write_bytes(b"cur")
        (cursors / "wait.ani").write_bytes(b"ani")
        registry = MagicMock()
        key = MagicMock()
        registry.CreateKey.return_value.__enter__.return_value = key
        backend._refresh_cursors = MagicMock()
        with patch.object(module, "winreg", registry):
            ok, errors = backend.apply_theme("Demo", 24)
        self.assertTrue(ok, errors)
        values = {call.args[1]: call.args[4] for call in registry.SetValueEx.call_args_list}
        self.assertTrue(values["Arrow"].endswith(str(Path("cursors") / "default.cur")))
        self.assertTrue(values["Wait"].endswith(str(Path("cursors") / "wait.ani")))


class TestWindowsCursorParsing(unittest.TestCase):
    """Tests for Windows cursor parsing (works on all platforms)."""

    def test_map_windows_filename(self) -> None:
        from cursor_shuffle.windows_cursor import map_windows_filename
        self.assertEqual(map_windows_filename("Arrow.cur"), "default")
        self.assertEqual(map_windows_filename("Wait.ani"), "wait")
        self.assertEqual(map_windows_filename("Hand.cur"), "pointer")
        self.assertEqual(map_windows_filename("IBeam.cur"), "text")
        self.assertEqual(map_windows_filename("No.cur"), "not-allowed")
        self.assertEqual(map_windows_filename("SizeNS.cur"), "size_ver")
        self.assertEqual(map_windows_filename("SizeWE.cur"), "size_hor")
        self.assertEqual(map_windows_filename("SizeNWSE.cur"), "size_fdiag")
        self.assertEqual(map_windows_filename("SizeNESW.cur"), "size_bdiag")
        self.assertEqual(map_windows_filename("Move.cur"), "fleur")
        self.assertEqual(map_windows_filename("UpArrow.cur"), "up-arrow")
        self.assertEqual(map_windows_filename("Help.cur"), "help")
        self.assertEqual(map_windows_filename("AppStarting.cur"), "progress")
        self.assertEqual(map_windows_filename("Crosshair.cur"), "crosshair")
        self.assertEqual(map_windows_filename("NWPen.cur"), "pencil")
        self.assertIsNone(map_windows_filename("Unknown.cur"))

    def test_parse_install_inf_simple(self) -> None:
        from cursor_shuffle.windows_cursor import parse_install_inf
        with tempfile.NamedTemporaryFile(mode="w", suffix=".inf", delete=False) as f:
            f.write("""
[Version]
Signature="$CHICAGO$"

[Default]
Name=Test Cursor Scheme

[Strings]
Arrow="arrow.cur"
Wait="wait.ani"
Hand="hand.cur"
""")
            inf_path = Path(f.name)

        try:
            display_name, roles = parse_install_inf(inf_path)
            self.assertEqual(display_name, "Test Cursor Scheme")
            self.assertEqual(roles.get("default"), "arrow.cur")
            self.assertEqual(roles.get("wait"), "wait.ani")
            self.assertEqual(roles.get("pointer"), "hand.cur")
        finally:
            inf_path.unlink()

    def test_normalise_key(self) -> None:
        from cursor_shuffle.windows_cursor import _normalise_key
        self.assertEqual(_normalise_key("Arrow (Working)"), "arrowworking")
        self.assertEqual(_normalise_key("Busy_Animated_Cursor"), "busyanimatedcursor")
        self.assertEqual(_normalise_key("normal_select"), "normalselect")


class TestStartupSmoke(unittest.TestCase):
    """Regression tests for CLI dispatch, module imports, and MainWindow startup."""

    def test_run_headless_cli_does_not_raise_unbound_local(self) -> None:
        from cursor_shuffle.app import run_headless_cli

        fake_backend = MagicMock()
        with patch("cursor_shuffle.app.get_backend", return_value=fake_backend):
            self.assertEqual(run_headless_cli(["--version"]), 0)
            self.assertEqual(run_headless_cli(["--list-triggers"]), 0)
            self.assertEqual(run_headless_cli([]), -1)

    def test_all_submodules_import_cleanly(self) -> None:
        import cursor_shuffle
        from cursor_shuffle import randomizer, xcursor

        self.assertEqual(xcursor.CANONICAL_ROLES, randomizer.CANONICAL_ROLES)
        for mod_info in pkgutil.walk_packages(cursor_shuffle.__path__, cursor_shuffle.__name__ + "."):
            mod = importlib.import_module(mod_info.name)
            self.assertIsNotNone(mod)

    def test_main_window_init_offscreen(self) -> None:
        os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
        from PySide6.QtWidgets import QApplication
        from cursor_shuffle import randomizer
        from cursor_shuffle.platform_factory import reset_backend_for_testing
        from cursor_shuffle.ui import MainWindow

        app = QApplication.instance() or QApplication([])
        with tempfile.TemporaryDirectory() as tmpdir:
            tmp_path = Path(tmpdir)
            local_dir = tmp_path / "local"
            roaming_dir = tmp_path / "roaming"
            cfg_dir = roaming_dir / "cursor-shuffle"
            cfg_file = cfg_dir / "settings.json"
            reset_backend_for_testing()
            try:
                with (
                    patch.dict(os.environ, {"LOCALAPPDATA": str(local_dir), "APPDATA": str(roaming_dir)}),
                    patch.object(randomizer, "WIN_CONFIG_DIR", cfg_dir),
                    patch.object(randomizer, "WIN_CONFIG_FILE", cfg_file),
                    patch.object(randomizer, "CONFIG_DIR", cfg_dir),
                    patch.object(randomizer, "CONFIG_FILE", cfg_file),
                ):
                    w = MainWindow(start_hidden=True)
                    try:
                        self.assertIsNotNone(w)
                    finally:
                        w.close()
                        app.processEvents()
            finally:
                reset_backend_for_testing()


if __name__ == "__main__":
    unittest.main()