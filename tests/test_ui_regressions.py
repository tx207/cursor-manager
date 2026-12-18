"""Regression tests for tray and preview widget lifecycle."""
from __future__ import annotations

import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock

from PySide6.QtCore import QEvent, Qt
from PySide6.QtGui import QImage
from PySide6.QtWidgets import QApplication, QSystemTrayIcon

from cursor_shuffle.ui import CursorPreviewTile, CursorPreviewWidget, MainWindow


class UiRegressionTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.app = QApplication.instance() or QApplication([])

    def test_tray_activation_restores_window(self) -> None:
        restore = Mock()
        window = SimpleNamespace(_show_and_apply=restore)

        MainWindow._on_tray_activated(
            window, QSystemTrayIcon.ActivationReason.DoubleClick
        )
        restore.assert_called_once_with()

        MainWindow._on_tray_activated(window, object())
        restore.assert_called_once_with()

    def test_tile_animation_stops_and_clear_releases_frames(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            tile = CursorPreviewTile("default", Path(tmp), defer_load=True)
            tile.show()
            self.app.processEvents()
            image = QImage(16, 16, QImage.Format.Format_ARGB32)
            image.fill(Qt.GlobalColor.red)
            tile.set_frames([(image, 0, 0, 10), (image, 0, 0, 10)])

            tile.enterEvent(QEvent(QEvent.Type.Enter))
            self.assertTrue(tile._animation_timer.isActive())
            tile.leaveEvent(QEvent(QEvent.Type.Leave))
            self.assertFalse(tile._animation_timer.isActive())

            tile.enterEvent(QEvent(QEvent.Type.Enter))
            tile.clear_frames()
            self.assertFalse(tile._animation_timer.isActive())
            self.assertEqual(tile._frames, [])
            self.assertIsNone(tile._pixmap)
            tile.close()

    def test_preview_cancel_clears_loaded_state(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            theme = Path(tmp) / "Demo"
            (theme / "cursors").mkdir(parents=True)
            (theme / "index.theme").write_text("[Icon Theme]\nName=Demo\n", encoding="utf-8")
            preview = CursorPreviewWidget(inherit_enabled=False)
            preview.load_theme(theme, preferred_size=16, async_decode=False)
            self.assertTrue(preview._tiles)
            self.assertIsNotNone(preview._loaded_key)

            preview.cancel()
            self.assertEqual(preview._tiles, [])
            self.assertIsNone(preview._loaded_key)
            preview.close()


if __name__ == "__main__":
    unittest.main()
