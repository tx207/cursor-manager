"""Regression tests for tray and preview widget lifecycle (release UI)."""
from __future__ import annotations

import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock, patch

from PySide6.QtCore import QEvent, Qt
from PySide6.QtGui import QIcon, QImage, QPixmap
from PySide6.QtWidgets import QApplication, QSystemTrayIcon

from cursor_shuffle.i18n import Translator
from cursor_shuffle.ui import CursorPreviewWidget, MainWindow


class UiRegressionTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.app = QApplication.instance() or QApplication([])

    def test_tray_activation_toggles_window(self) -> None:
        # Release UI: Trigger/DoubleClick hide a visible window, otherwise restore it.
        hidden = SimpleNamespace(
            isVisible=Mock(return_value=False),
            isMinimized=Mock(return_value=False),
            hide=Mock(),
            _restore_from_tray=Mock(),
        )
        MainWindow._on_tray_activated(hidden, QSystemTrayIcon.ActivationReason.DoubleClick)
        hidden._restore_from_tray.assert_called_once_with()
        hidden.hide.assert_not_called()

        visible = SimpleNamespace(
            isVisible=Mock(return_value=True),
            isMinimized=Mock(return_value=False),
            hide=Mock(),
            _restore_from_tray=Mock(),
        )
        MainWindow._on_tray_activated(visible, QSystemTrayIcon.ActivationReason.Trigger)
        visible.hide.assert_called_once_with()
        visible._restore_from_tray.assert_not_called()

        # Other activation reasons do nothing.
        MainWindow._on_tray_activated(visible, QSystemTrayIcon.ActivationReason.MiddleClick)
        visible.hide.assert_called_once_with()
        visible._restore_from_tray.assert_not_called()

    def test_tray_icon_converts_xcursor_image_to_pixmap(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            cursor = Path(tmp) / "Demo" / "cursors" / "left_ptr"
            cursor.parent.mkdir(parents=True)
            cursor.write_bytes(b"synthetic cursor placeholder")

            image = QImage(32, 32, QImage.Format.Format_ARGB32)
            image.fill(Qt.GlobalColor.white)
            window_stub = SimpleNamespace(current_id="Demo")
            frame = (image, 0, 0, 0)
            with (
                patch("cursor_shuffle.ui.get_user_theme_dirs", return_value=(Path(tmp),)),
                patch("cursor_shuffle.ui.get_system_theme_dirs", return_value=()),
                patch("cursor_shuffle.ui.parse_xcursor", return_value=[frame]),
            ):
                icon = MainWindow._build_tray_icon(window_stub)

        self.assertIsInstance(icon, QIcon)
        self.assertFalse(icon.isNull())

    def test_preview_animation_lifecycle(self) -> None:
        preview = CursorPreviewWidget(Translator("en"), inherit_enabled=False)
        image = QImage(16, 16, QImage.Format.Format_ARGB32)
        image.fill(Qt.GlobalColor.red)
        frame = (QPixmap.fromImage(image), 0, 0, 10)

        preview._animations = [(0, [frame])]
        preview._restart_animation()
        self.assertTrue(preview._anim_timer.isActive())

        preview.clear_preview()
        self.assertFalse(preview._anim_timer.isActive())
        self.assertEqual(preview._animations, [])
        self.assertEqual(preview._tiles, [])
        preview.close()

    def test_generated_packs_hidden_from_library(self) -> None:
        from unittest.mock import patch

        from cursor_shuffle.ui import MainWindow

        stub_settings = {"random_included_initialized": True, "language": "en", "hotkey": ""}
        with patch("cursor_shuffle.ui.load_settings_file", return_value=dict(stub_settings)):
            window = MainWindow(start_hidden=False)
        try:
            ghosts = [
                {"id": "breeze", "name": "Breeze", "user": False, "count": 10, "path": "/x/breeze"},
                {
                    "id": "CursorShuffleMixed-abc123",
                    "name": "Cursor Shuffle - Mixed",
                    "user": True,
                    "count": 5,
                    "path": "/x/CursorShuffleMixed-abc123",
                },
                {
                    "id": "CursorShuffle-abc123",
                    "name": "Cursor Shuffle - Pinned",
                    "user": True,
                    "count": 5,
                    "path": "/x/CursorShuffle-abc123",
                },
            ]

            # Generated packs are hidden; only the real pack is listed.
            window.current_id = ""
            window._populate_themes(list(ghosts))
            self.assertEqual([t["id"] for t in window.themes], ["breeze"])

            # The currently applied generated pack stays visible (Active badge).
            window.current_id = "CursorShuffle-abc123"
            window._populate_themes(list(ghosts))
            self.assertEqual(
                [t["id"] for t in window.themes],
                ["breeze", "CursorShuffle-abc123"],
            )
        finally:
            window.close()
            window.deleteLater()

    def test_preview_load_populates_tiles_and_clear_releases(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            theme = Path(tmp) / "Demo"
            (theme / "cursors").mkdir(parents=True)
            (theme / "index.theme").write_text("[Icon Theme]\nName=Demo\n", encoding="utf-8")
            (theme / "cursors" / "default").write_bytes(b"not a real cursor")
            (theme / "cursors" / "left_ptr").write_bytes(b"not a real cursor")

            preview = CursorPreviewWidget(Translator("en"), inherit_enabled=False)
            preview.resize(500, 400)
            preview.load_theme(theme, preferred_size=16, blocking=True)
            self.assertEqual(len(preview._tiles), 2)
            self.assertIsNotNone(preview._preview_scroll.widget())
            self.assertEqual(preview._preview_grid.count(), 2)

            preview.clear_preview()
            self.assertEqual(preview._tiles, [])
            self.assertEqual(preview._preview_grid.count(), 0)
            self.assertFalse(preview._anim_timer.isActive())
            preview.close()


if __name__ == "__main__":
    unittest.main()
