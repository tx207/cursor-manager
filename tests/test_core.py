"""Cursor Shuffle core tests."""
from __future__ import annotations

import hashlib
import io
import json
import os
import struct
import tarfile
import tempfile
import unittest
import zipfile
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

from PySide6.QtCore import QPoint, Qt
from PySide6.QtGui import QPixmap
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication

ROOT = Path(__file__).resolve().parent.parent
import sys
sys.path.insert(0, str(ROOT))

from cursor_shuffle import APP_NAME, APP_VERSION
from cursor_shuffle.cursor_customization import generate_mixed_cursor_theme
from cursor_shuffle.i18n import Translator
from cursor_shuffle.randomizer import (
    CANONICAL_ROLES,
    default_settings,
    detect_conflicts,
    load_settings_file,
    migrate_legacy_config,
    parse_schedule_times,
    plan_shuffle,
    record_shuffle_outcome,
    sanitize_pinned_roles,
    sanitize_triggers,
    save_settings_file,
)
from cursor_shuffle.xcursor import (
    _resolve_xdg_data_home,
    _windows_theme_dir,
    extract_preview_frames,
    get_system_theme_dirs,
    get_user_theme_dirs,
    load_theme_info,
    parse_xcursor,
    resolve_theme_inheritance_chain,
    scan_themes,
    USER_THEMES,
    validate_internal_symlinks,
)
from cursor_shuffle.archive_safe import extract_themes_safely, export_theme_zip


def make_synthetic_xcursor(path: Path, size: int = 16) -> None:
    # Header: magic(4), header_size(16), version(0x10000), ntoc(1)
    header = struct.pack("<4sIII", b"Xcur", 16, 0x10000, 1)
    toc_pos = 16 + 12
    toc = struct.pack("<III", 0xFFFD0002, size, toc_pos)
    chunk_hdr = struct.pack("<IIIIIIIII", 36, 0xFFFD0002, size, 1, size, size, 2, 2, 50)
    pixels = b"\x00\x80\xff\xff" * (size * size)
    path.write_bytes(header + toc + chunk_hdr + pixels)


def _symlink(target, link) -> None:
    """Create a symlink or skip the test where the OS refuses to."""
    try:
        os.symlink(target, link)
    except (OSError, NotImplementedError) as exc:  # pragma: no cover - Windows
        raise unittest.SkipTest(f"symlinks unavailable: {exc}")


class TestCursorShuffle(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.app = QApplication.instance() or QApplication([])

    def test_library_checkbox_toggles_with_custom_delegate(self) -> None:
        from PySide6.QtWidgets import QListWidgetItem

        from cursor_shuffle.ui import ThemeItemDelegate, ThemeLibraryList

        view = ThemeLibraryList()
        view.setItemDelegate(ThemeItemDelegate())
        view.resize(320, 120)
        view.show()
        self.app.processEvents()
        try:
            specs = [
                ("theme1", "Theme 1", Qt.CheckState.Checked),
                ("theme2", "Theme 2", Qt.CheckState.Unchecked),
            ]
            for tid, name, state in specs:
                item = QListWidgetItem(name)
                item.setFlags(item.flags() | Qt.ItemFlag.ItemIsUserCheckable)
                item.setData(Qt.ItemDataRole.UserRole, tid)
                item.setCheckState(state)
                view.addItem(item)

            def checked_ids() -> set[str]:
                return {
                    view.item(row).data(Qt.ItemDataRole.UserRole)
                    for row in range(view.count())
                    if view.item(row).checkState() == Qt.CheckState.Checked
                }

            self.assertEqual(checked_ids(), {"theme1"})

            # The delegate's checkbox hit-area toggles the pool membership.
            rect = view.visualItemRect(view.item(1))
            cb = ThemeItemDelegate._checkbox_rect(view.itemDelegate(), rect)
            checkbox_point = cb.center()
            QTest.mouseClick(view.viewport(), Qt.MouseButton.LeftButton, pos=checkbox_point)
            self.app.processEvents()
            self.assertEqual(view.item(1).checkState(), Qt.CheckState.Checked)
            self.assertEqual(checked_ids(), {"theme1", "theme2"})

            # Clicking elsewhere in the row must not toggle anything.
            QTest.mouseClick(
                view.viewport(),
                Qt.MouseButton.LeftButton,
                pos=QPoint(rect.right() - 4, rect.center().y()),
            )
            self.app.processEvents()
            self.assertEqual(checked_ids(), {"theme1", "theme2"})

            # Direct state changes are the API every toggle path funnels through.
            view.item(0).setCheckState(Qt.CheckState.Unchecked)
            self.assertEqual(checked_ids(), {"theme2"})
        finally:
            view.close()
            view.deleteLater()

    def test_xcursor_binary_parse(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            cfile = Path(tmp) / "left_ptr"
            make_synthetic_xcursor(cfile, size=24)
            frames = parse_xcursor(cfile, preferred_size=24)
            self.assertEqual(len(frames), 1)
            pix, xhot, yhot, delay = frames[0]
            self.assertEqual((pix.width(), pix.height(), xhot, yhot, delay), (24, 24, 2, 2, 50))

    def test_cursor_preview_shows_all_files_and_scrolls(self) -> None:
        from cursor_shuffle.ui import CursorPreviewWidget

        with tempfile.TemporaryDirectory() as tmp:
            theme = Path(tmp) / "Demo"
            cursors = theme / "cursors"
            cursors.mkdir(parents=True)
            (theme / "index.theme").write_text("[Icon Theme]\nName=Demo\n")
            for idx in range(30):
                make_synthetic_xcursor(cursors / f"cursor-{idx:02d}", size=16)
            _symlink("cursor-00", cursors / "arrow")
            _symlink("cursor-00", cursors / "left_ptr")

            # The widget must list every file in cursors/ as its own tile.
            expected_roles = {path.name for path in cursors.iterdir()}
            preview = CursorPreviewWidget(Translator("en"), inherit_enabled=False)
            preview.resize(500, 400)
            try:
                preview.load_theme(theme, preferred_size=16, blocking=True)
                self.assertEqual(len(preview._tiles), len(expected_roles))
                self.assertEqual(set(preview._tile_cursor_names), expected_roles)
                self.assertTrue(all(canvas._pixmap is not None for canvas, _label in preview._tiles))
                # 6 tiles per row, wrapped in a scroll area.
                self.assertIsNotNone(preview._preview_scroll.widget())
                self.assertEqual(preview._preview_grid.count(), len(expected_roles))
                ordered = sorted(expected_roles, key=str.lower)
                for position, (canvas, _label) in enumerate(preview._tiles):
                    self.assertEqual(preview._tile_cursor_names[position], ordered[position])
                    placed = preview._preview_grid.itemAtPosition(position // 6, position % 6)
                    self.assertIsNotNone(placed, preview._tile_cursor_names[position])
                    self.assertIs(placed.widget().layout().itemAt(0).widget(), canvas)
            finally:
                preview.close()
                preview.deleteLater()

    def test_custom_cursor_theme_keeps_original_and_saves_default_backup(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            theme = root / "Demo"
            cursors = theme / "cursors"
            cursors.mkdir(parents=True)
            (theme / "index.theme").write_text("[Icon Theme]\nName=Demo\n")
            original_default = b"original default cursor"
            replacement = b"replacement cursor"
            (cursors / "default").write_bytes(original_default)
            (cursors / "pointer").write_bytes(replacement)
            _symlink("default", cursors / "left_ptr")

            custom_id, custom_path = generate_mixed_cursor_theme(
                "Demo",
                {"default": "Demo", "pointer": "Demo"},
                root / "icons",
            )

            self.assertTrue(custom_id.startswith("CursorShuffle-"))
            self.assertEqual((custom_path / "cursors" / "default").read_bytes(), original_default)
            self.assertEqual((custom_path / "cursors" / "left_ptr").read_bytes(), original_default)
            self.assertEqual((custom_path / "cursors" / "pointer").read_bytes(), replacement)
            self.assertEqual((cursors / "default").read_bytes(), original_default)

    def test_shuffle_bag_non_repeating(self) -> None:
        themes = [{"id": f"t{i}", "user": True} for i in range(4)]
        settings = {
            "random_pool_mode": "all",
            "active_theme": "",
            "shuffle_bag": [],
        }
        seen = []
        for _ in range(4):
            plan = plan_shuffle(themes, settings, trigger="manual")
            self.assertTrue(plan["triggered"])
            self.assertIsNotNone(plan["choice"])
            seen.append(plan["choice"]["id"])
            settings["active_theme"] = plan["choice"]["id"]
            settings["shuffle_bag"] = plan["shuffle_bag"]
        self.assertEqual(len(set(seen)), 4)

    def test_selected_random_pool_never_fallback_to_unchecked_pack(self) -> None:
        themes = [
            {"id": "checked", "user": True},
            {"id": "unchecked", "user": True},
        ]
        settings = {
            "random_pool_mode": "selected",
            "random_included": ["checked"],
            "active_theme": "",
            "shuffle_bag": [],
        }

        plan = plan_shuffle(themes, settings, trigger="manual")
        self.assertEqual(plan["choice"]["id"], "checked")

        settings["random_included"] = []
        plan = plan_shuffle(themes, settings, trigger="manual")
        self.assertIsNone(plan["choice"])

    def test_atomic_settings_roundtrip(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            cfg_file = Path(tmp) / "settings.json"
            data = {"active_theme": "Miku-Cursor", "size": 32}
            save_settings_file(data, cfg_file)
            loaded = load_settings_file(cfg_file)
            self.assertEqual(loaded["active_theme"], "Miku-Cursor")
            self.assertEqual(loaded["size"], 32)

    def test_symlink_escape_rejected(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            theme_dir = Path(tmp) / "evil-theme"
            (theme_dir / "cursors").mkdir(parents=True)
            (theme_dir / "index.theme").write_text("[Icon Theme]\nName=Evil\n")
            _symlink("/etc/passwd", theme_dir / "cursors" / "left_ptr")
            with self.assertRaises(ValueError):
                validate_internal_symlinks(theme_dir)

    def test_theme_root_symlink_rejected(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            tmp_p = Path(tmp)
            theme_dir = tmp_p / "theme"
            theme_dir.mkdir()
            theme_link = tmp_p / "theme-link"
            _symlink(theme_dir, theme_link)

            with self.assertRaises(ValueError):
                validate_internal_symlinks(theme_link)

    def test_xdg_data_home_respects_absolute_override_and_defaults(self) -> None:
        home = Path("/home/alice")
        self.assertEqual(
            _resolve_xdg_data_home(home, "/mnt/data", False),
            Path("/mnt/data"),
        )
        self.assertEqual(
            _resolve_xdg_data_home(home, "relative/data", False),
            home / ".local" / "share",
        )
        self.assertEqual(
            _resolve_xdg_data_home(home, None, False),
            home / ".local" / "share",
        )
        self.assertEqual(
            _resolve_xdg_data_home(home, None, True),
            home / ".var" / "app" / "io.github.tx207.cursor-shuffle" / "data",
        )

    def test_windows_theme_root_uses_local_app_data(self) -> None:
        with (
            patch.dict(os.environ, {"LOCALAPPDATA": "C:/Users/Alice/AppData/Local"}),
            patch("cursor_shuffle.xcursor.IS_FLATPAK", False),
            patch("cursor_shuffle.xcursor.sys.platform", "win32"),
        ):
            expected = Path("C:/Users/Alice/AppData/Local/cursor-shuffle/themes")
            self.assertEqual(_windows_theme_dir(), expected)
            self.assertEqual(get_user_theme_dirs(), (expected,))

    def test_user_theme_write_root_matches_first_discovery_root(self) -> None:
        self.assertEqual(USER_THEMES, get_user_theme_dirs()[0])

    def test_flatpak_theme_dirs_only_include_host_icons(self) -> None:
        with patch("cursor_shuffle.xcursor.IS_FLATPAK", True):
            self.assertEqual(
                get_system_theme_dirs(),
                (Path("/run/host/share/icons"), Path("/run/host/user-share/icons")),
            )

    def test_flatpak_user_themes_use_shared_xdg_icons_directory(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            icons_dir = Path(tmp) / "share" / "icons"
            theme = icons_dir / "Demo"
            (theme / "cursors").mkdir(parents=True)
            (theme / "index.theme").write_text("[Icon Theme]\nName=Demo\n")
            with (
                patch("cursor_shuffle.xcursor.IS_FLATPAK", True),
                patch("cursor_shuffle.xcursor.USER_THEMES", icons_dir),
                patch("cursor_shuffle.xcursor.LOCAL_SHARE_THEMES", icons_dir),
                patch("cursor_shuffle.xcursor.LEGACY_USER_THEMES", Path(tmp) / ".icons"),
                patch("cursor_shuffle.xcursor.get_system_theme_dirs", return_value=()),
            ):
                self.assertEqual(get_user_theme_dirs(), (icons_dir,))
                themes = scan_themes()

            self.assertEqual([theme["id"] for theme in themes], ["Demo"])
            self.assertEqual(themes[0]["path"], str(theme))
            self.assertIsInstance(themes[0]["path"], str)

    def test_archive_extraction_valid(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            tmp_p = Path(tmp)
            zpath = tmp_p / "pack.zip"
            with zipfile.ZipFile(zpath, "w") as z:
                z.writestr("DemoPack/index.theme", "[Icon Theme]\nName=Demo\n")
                z.writestr("DemoPack/cursors/left_ptr", b"dummy")
            found = extract_themes_safely(zpath, tmp_p / "stage")
            self.assertEqual(len(found), 1)
            self.assertEqual(found[0].name, "DemoPack")

    def test_tar_links_rejected_without_safe_filter(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            tmp_p = Path(tmp)
            archive = tmp_p / "unsafe.tar"
            outside = tmp_p / "outside"
            with tarfile.open(archive, "w") as tar:
                link = tarfile.TarInfo("DemoPack/cursors")
                link.type = tarfile.SYMTYPE
                link.linkname = str(outside)
                tar.addfile(link)
                payload = b"should not be extracted"
                member = tarfile.TarInfo("DemoPack/cursors/payload")
                member.size = len(payload)
                tar.addfile(member, io.BytesIO(payload))

            with patch("cursor_shuffle.archive_safe.tarfile.data_filter", None, create=True):
                with self.assertRaises(ValueError):
                    extract_themes_safely(archive, tmp_p / "stage")
            self.assertFalse(outside.exists())

    def test_export_rejects_symlink_to_external_file(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            tmp_p = Path(tmp)
            theme = tmp_p / "DemoPack"
            (theme / "cursors").mkdir(parents=True)
            (theme / "index.theme").write_text("[Icon Theme]\nName=Demo\n")
            secret = tmp_p / "secret"
            secret.write_text("private data")
            _symlink(secret, theme / "cursors" / "left_ptr")
            archive = tmp_p / "export.zip"

            with self.assertRaises(ValueError):
                export_theme_zip(theme, archive)
            self.assertFalse(archive.exists())


if __name__ == "__main__":
    unittest.main()
