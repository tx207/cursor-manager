"""Headless unit tests for Cursor Shuffle."""
from __future__ import annotations

import io
import hashlib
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

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PySide6.QtCore import QEvent, QPoint, QRect, Qt
from PySide6.QtGui import QImage, QPainter
from PySide6.QtSvg import QSvgRenderer
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication, QListWidget, QListWidgetItem

from cursor_shuffle.archive_safe import (
    export_theme_zip,
    extract_themes_safely,
    validate_internal_symlinks,
)
from cursor_shuffle.cursor_customization import generate_custom_cursor_theme
from cursor_shuffle.i18n import Translator
from cursor_shuffle.gnome_cursor_theme import ensure_scalable_cursor_theme
from cursor_shuffle.platform_backend import apply_theme, run as run_platform_command
from cursor_shuffle import ui as ui_module
from cursor_shuffle.randomizer import (
    compute_next_random,
    default_settings,
    load_settings_file,
    save_settings_file,
)
from cursor_shuffle.ui import (
    CursorPreviewWidget,
    MainWindow,
    ThemeItemDelegate,
    ThemeLibraryList,
)
from cursor_shuffle.xcursor import (
    get_system_theme_dirs,
    get_user_theme_dirs,
    load_theme_info,
    parse_xcursor,
    resolve_theme_inheritance_chain,
    scan_themes,
)


def make_synthetic_xcursor(path: Path, size: int = 16) -> None:
    # Header: magic(4), header_size(16), version(0x10000), ntoc(1)
    header = struct.pack("<4sIII", b"Xcur", 16, 0x10000, 1)
    toc_pos = 16 + 12
    toc = struct.pack("<III", 0xFFFD0002, size, toc_pos)
    chunk_hdr = struct.pack("<IIIIIIIII", 36, 0xFFFD0002, size, 1, size, size, 2, 2, 50)
    pixels = b"\x00\x80\xff\xff" * (size * size)
    path.write_bytes(header + toc + chunk_hdr + pixels)



class TestCursorShuffle(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.app = QApplication.instance() or QApplication([])

    def test_library_checkbox_toggles_with_custom_delegate(self) -> None:
        library = ThemeLibraryList()
        library.setItemDelegate(ThemeItemDelegate(library))
        library.resize(300, 80)
        item = QListWidgetItem("Demo")
        item.setFlags(item.flags() | Qt.ItemFlag.ItemIsUserCheckable)
        item.setCheckState(Qt.CheckState.Unchecked)
        library.addItem(item)
        library.show()
        self.app.processEvents()

        row_rect = library.visualItemRect(item)
        checkbox_pos = QPoint(row_rect.left() + 20, row_rect.center().y())
        QTest.mouseClick(library.viewport(), Qt.MouseButton.LeftButton, pos=checkbox_pos)
        self.app.processEvents()

        self.assertEqual(item.checkState(), Qt.CheckState.Checked)

        delegate = ThemeItemDelegate(library)
        checkbox_rect = delegate._checkbox_rect(row_rect.adjusted(2, 2, -2, -2))
        self.assertEqual(checkbox_rect.width(), 16)
        self.assertEqual(checkbox_rect.height(), 16)

        image = QImage(library.viewport().size(), QImage.Format.Format_ARGB32)
        image.fill(Qt.GlobalColor.transparent)
        painter = QPainter(image)
        library.viewport().render(painter, QPoint(0, 0))
        painter.end()
        blue_pixels = sum(
            image.pixelColor(x, y).name() == "#3584e4"
            for y in range(checkbox_rect.top(), checkbox_rect.bottom() + 1)
            for x in range(checkbox_rect.left(), checkbox_rect.right() + 1)
        )
        self.assertGreater(blue_pixels, 0, "checked state must be visible in the checkbox")
        library.close()

    def test_xcursor_binary_parse(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            cfile = Path(tmp) / "left_ptr"
            make_synthetic_xcursor(cfile, size=24)
            frames = parse_xcursor(cfile, preferred_size=24)
            self.assertEqual(len(frames), 1)
            pix, xhot, yhot, delay = frames[0]
            self.assertEqual((pix.width(), pix.height(), xhot, yhot, delay), (24, 24, 2, 2, 50))


    def test_cursor_preview_shows_all_files_and_scrolls(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            theme = Path(tmp) / "Demo"
            cursors = theme / "cursors"
            cursors.mkdir(parents=True)
            (theme / "index.theme").write_text("[Icon Theme]\nName=Demo\n")
            for idx in range(30):
                make_synthetic_xcursor(cursors / f"cursor-{idx:02d}", size=16)
            os.symlink("cursor-00", cursors / "arrow")
            os.symlink("cursor-00", cursors / "left_ptr")

            preview = CursorPreviewWidget(Translator("en"), inherit_enabled=False)
            preview.resize(500, 400)
            preview.load_theme(theme, preferred_size=16, blocking=True)
            preview.show()
            self.app.processEvents()

            self.assertEqual(len(preview._tile_cursor_names), 32)
            self.assertIn("arrow", preview._tile_cursor_names)
            self.assertIn("left_ptr", preview._tile_cursor_names)
            self.assertEqual(preview.target_selector.count(), 32)
            self.assertIsNot(preview.target_selector.parentWidget(), preview._preview_content)
            self.assertGreater(preview._preview_scroll.verticalScrollBar().maximum(), 0)

            self.assertTrue(preview.target_selector.isEditable())
            self.assertTrue(preview.source_selector.isEditable())
            self.assertLessEqual(preview.target_selector.maxVisibleItems(), 8)
            for selector in (preview.target_selector, preview.source_selector):
                selector.lineEdit().selectAll()
                QTest.keyClicks(selector.lineEdit(), "cursor-29")
            self.app.processEvents()
            self.assertEqual(preview.target_selector.completer().completionCount(), 1)
            self.assertEqual(preview.source_selector.completer().completionCount(), 1)
            self.assertEqual(len(preview._tiles), 32)
            self.assertTrue(
                all(canvas.isVisible() and label.isVisible() for canvas, label in preview._tiles)
            )
            self.assertEqual(preview._mappings, {})
            preview.close()

    def test_cursor_preview_mapping_updates_and_restores(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            theme = Path(tmp) / "Demo"
            cursors = theme / "cursors"
            cursors.mkdir(parents=True)
            (theme / "index.theme").write_text("[Icon Theme]\nName=Demo\n")
            make_synthetic_xcursor(cursors / "default", size=16)
            make_synthetic_xcursor(cursors / "pointer", size=16)

            preview = CursorPreviewWidget(Translator("en"), inherit_enabled=False)
            changes: list[tuple[str, str]] = []
            preview.mappingChanged.connect(lambda target, source: changes.append((target, source)))
            preview.load_theme(theme, preferred_size=16, blocking=True)
            self.assertTrue(preview.default_btn.isEnabled())
            preview.target_selector.setCurrentIndex(preview.target_selector.findData("default"))
            preview.source_selector.setCurrentIndex(preview.source_selector.findData("pointer"))
            self.assertEqual(preview._mappings, {"default": "pointer"})
            self.assertEqual(changes, [("default", "pointer")])
            preview_index = preview._tile_cursor_names.index("default")
            self.assertIn("uses Pointer (pointer)", preview._tiles[preview_index][0].toolTip())
            self.assertTrue(preview.default_btn.isEnabled())

            preview.target_selector.setCurrentIndex(preview.target_selector.findData("pointer"))
            preview.source_selector.setCurrentIndex(preview.source_selector.findData("default"))
            self.assertEqual(
                preview._mappings,
                {"default": "pointer", "pointer": "default"},
            )
            preview.default_btn.click()
            self.assertEqual(preview._mappings, {"default": "pointer"})
            self.assertEqual(preview.source_selector.currentData(), "pointer")

            preview.target_selector.setCurrentIndex(preview.target_selector.findData("default"))
            preview.default_btn.click()
            self.assertEqual(preview._mappings, {})
            self.assertEqual(preview.source_selector.currentData(), "default")
            self.assertTrue(preview.default_btn.isEnabled())
            self.assertEqual(changes[-1], ("default", "default"))

            preview.source_selector.setCurrentIndex(preview.source_selector.findData("pointer"))
            preview.restore_original()
            self.assertEqual(preview._mappings, {})
            self.assertEqual(preview.source_selector.currentData(), "default")
            preview.close()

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
            os.symlink("default", cursors / "left_ptr")

            custom_id, custom_path = generate_custom_cursor_theme(
                theme,
                {"default": "pointer", "left_ptr": "pointer"},
                root / "icons",
                root / "backups",
            )

            self.assertTrue(custom_id.startswith("CursorShuffle-"))
            self.assertEqual((custom_path / "cursors" / "default").read_bytes(), replacement)
            self.assertEqual((custom_path / "cursors" / "left_ptr").read_bytes(), replacement)
            self.assertEqual((cursors / "default").read_bytes(), original_default)
            backup = root / "backups" / hashlib.sha256(b"Demo").hexdigest()[:16] / "default"
            self.assertEqual(backup.read_bytes(), original_default)
            self.assertTrue(load_theme_info(custom_path)["customized"])

            (cursors / "default").write_bytes(b"changed later")
            regenerated_id, regenerated_path = generate_custom_cursor_theme(
                theme,
                {"default": "pointer"},
                root / "icons",
                root / "backups",
            )
            self.assertEqual(regenerated_id, custom_id)
            self.assertEqual(regenerated_path, custom_path)
            self.assertEqual(backup.read_bytes(), original_default)

    def test_main_window_applies_custom_theme_and_restores_original(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            theme = root / "Demo"
            cursors = theme / "cursors"
            cursors.mkdir(parents=True)
            (theme / "index.theme").write_text("[Icon Theme]\nName=Demo\n")
            (cursors / "default").write_bytes(b"original")
            (cursors / "pointer").write_bytes(b"replacement")
            applied_ids: list[str] = []

            def fake_apply_theme(theme_id: str, size: int) -> tuple[bool, list[str]]:
                applied_ids.append(theme_id)
                return True, []

            with (
                patch.object(ui_module, "CONFIG_DIR", root / "config"),
                patch.object(ui_module, "LOCAL_SHARE_THEMES", root / "icons"),
                patch.object(ui_module, "load_settings_file", return_value=default_settings()),
                patch.object(ui_module, "session_display_info", return_value=("Test", "Headless")),
                patch.object(ui_module, "detect_gnome_tray_support", return_value=(False, "No tray")),
                patch.object(ui_module, "is_flatpak_override_supported", return_value=False),
                patch.object(MainWindow, "setup_ipc_server"),
                patch.object(MainWindow, "setup_tray"),
                patch.object(MainWindow, "_sync_system_toggles"),
                patch.object(MainWindow, "refresh"),
                patch.object(MainWindow, "restore_schedule"),
                patch.object(ui_module, "apply_theme", side_effect=fake_apply_theme),
                patch.object(ui_module.QMessageBox, "information"),
            ):
                window = MainWindow()
                window.tray = None
                with patch.object(window, "save_settings"):
                    imported_theme = root / "Imported"
                    (imported_theme / "cursors").mkdir(parents=True)
                    (imported_theme / "index.theme").write_text("[Icon Theme]\nName=Imported\n")
                    icons_dir = root / "xdg-data" / "icons"
                    with patch.object(ui_module, "USER_THEMES", icons_dir):
                        self.assertEqual(window._install_theme_dirs([imported_theme]), ["Imported"])
                    self.assertTrue((icons_dir / "Imported" / "index.theme").is_file())

                    window.themes = [
                        {
                            "id": "Demo",
                            "name": "Demo",
                            "path": str(theme),
                            "user": True,
                            "count": 2,
                            "inherits": "",
                        }
                    ]
                    item = QListWidgetItem("Demo")
                    item.setData(Qt.ItemDataRole.UserRole, "Demo")
                    item.setData(Qt.ItemDataRole.UserRole + 1, True)
                    window.list.addItem(item)
                    window.list.setCurrentItem(item)

                    window.preview.target_selector.setCurrentIndex(
                        window.preview.target_selector.findData("default")
                    )
                    window.preview.source_selector.setCurrentIndex(
                        window.preview.source_selector.findData("pointer")
                    )
                    self.assertEqual(window._cursor_mappings_for("Demo"), {"default": "pointer"})
                    window.apply_selected()

                    custom_id = applied_ids[-1]
                    self.assertTrue(custom_id.startswith("CursorShuffle-"))
                    self.assertEqual(window.current_id, custom_id)
                    self.assertEqual(
                        (root / "icons" / custom_id / "cursors" / "default").read_bytes(),
                        b"replacement",
                    )
                    self.assertEqual(window.settings["custom_cursor_base_id"], "Demo")
                    window._apply_current_size_now()
                    self.assertEqual(window.settings["custom_cursor_base_id"], "Demo")

                    window.preview.restore_original()
                    self.assertEqual(window.current_id, "Demo")
                    self.assertEqual(window.settings["custom_cursor_base_id"], "")
                    self.assertEqual(window._cursor_mappings_for("Demo"), {})
                    self.assertEqual(applied_ids[-1], "Demo")
                window.close()

    def test_scalable_cursor_compatibility_is_generated_without_touching_source(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            theme = root / "Demo"
            cursors = theme / "cursors"
            cursors.mkdir(parents=True)
            (theme / "index.theme").write_text("[Icon Theme]\nName=Demo\n")
            source = cursors / "default"
            make_synthetic_xcursor(source, size=16)
            os.symlink("default", cursors / "left_ptr")
            original_bytes = source.read_bytes()

            ok, message = ensure_scalable_cursor_theme(theme, "Demo", 16, root / "data")

            self.assertTrue(ok, message)
            generated = root / "data" / "icons" / "Demo" / "cursors_scalable"
            default_metadata = json.loads((generated / "default" / "metadata.json").read_text())
            left_ptr_metadata = json.loads((generated / "left_ptr" / "metadata.json").read_text())
            self.assertEqual(len(default_metadata), 1)
            self.assertEqual(default_metadata[0]["nominal_size"], 16)
            self.assertEqual(default_metadata[0]["hotspot_x"], 2)
            self.assertEqual(default_metadata[0]["delay"], 50)
            self.assertEqual(left_ptr_metadata, default_metadata)
            svg_path = generated / "default" / default_metadata[0]["filename"]
            self.assertTrue(svg_path.is_file())
            self.assertTrue(QSvgRenderer(str(svg_path)).isValid())
            self.assertEqual(source.read_bytes(), original_bytes)

            marker = (generated / ".cursor-shuffle-generated.json").read_text()
            cached_ok, cached_message = ensure_scalable_cursor_theme(theme, "Demo", 16, root / "data")
            self.assertTrue(cached_ok, cached_message)
            self.assertEqual((generated / ".cursor-shuffle-generated.json").read_text(), marker)

    def test_scalable_cursor_compatibility_preserves_existing_theme_assets(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            theme = root / "Demo"
            cursor_dir = theme / "cursors"
            cursor_dir.mkdir(parents=True)
            (theme / "index.theme").write_text("[Icon Theme]\nName=Demo\n")
            make_synthetic_xcursor(cursor_dir / "default", size=16)
            scalable = theme / "cursors_scalable" / "default"
            scalable.mkdir(parents=True)
            metadata = scalable / "metadata.json"
            metadata.write_text("custom assets")

            ok, message = ensure_scalable_cursor_theme(theme, "Demo", 16, root / "data")

            self.assertTrue(ok, message)
            self.assertEqual(metadata.read_text(), "custom assets")
            self.assertFalse((root / "data" / "icons" / "Demo" / "cursors_scalable").exists())

    def test_gnome_apply_generates_compatibility_before_setting_theme(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            themes_dir = root / ".icons"
            theme = themes_dir / "Demo"
            cursors = theme / "cursors"
            cursors.mkdir(parents=True)
            (theme / "index.theme").write_text("[Icon Theme]\nName=Demo\n")
            make_synthetic_xcursor(cursors / "default", size=16)
            data_home = root / ".local" / "share"
            config_home = root / ".config"

            def fake_run(args: list[str], timeout: float = 5.0) -> tuple[bool, str]:
                if args[:4] == ["gsettings", "set", "org.gnome.desktop.interface", "cursor-theme"]:
                    metadata = (
                        data_home
                        / "icons"
                        / "Demo"
                        / "cursors_scalable"
                        / "default"
                        / "metadata.json"
                    )
                    self.assertTrue(metadata.is_file())
                return True, ""

            with (
                patch("cursor_shuffle.platform_backend.desktop_environment", return_value="gnome"),
                patch(
                    "cursor_shuffle.platform_backend.scan_themes",
                    return_value=[{"id": "Demo", "path": str(theme)}],
                ),
                patch("cursor_shuffle.platform_backend.HOME", root),
                patch("cursor_shuffle.platform_backend.XDG_CONFIG_HOME", config_home),
                patch("cursor_shuffle.platform_backend.XDG_DATA_HOME", data_home),
                patch("cursor_shuffle.platform_backend.LOCAL_SHARE_THEMES", data_home / "icons"),
                patch("cursor_shuffle.xcursor.IS_FLATPAK", True),
                patch("cursor_shuffle.xcursor.USER_THEMES", data_home / "icons"),
                patch("cursor_shuffle.xcursor.LOCAL_SHARE_THEMES", data_home / "icons"),
                patch("cursor_shuffle.platform_backend.shutil.which", return_value=None),
                patch("cursor_shuffle.platform_backend.run", side_effect=fake_run),
            ):
                ok, errors = apply_theme("Demo", 16)

            self.assertTrue(ok)
            self.assertEqual(errors, [])

    def test_preview_cursor_is_only_installed_while_hovering(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            theme = Path(tmp) / "Demo"
            cursors = theme / "cursors"
            cursors.mkdir(parents=True)
            (theme / "index.theme").write_text("[Icon Theme]\nName=Demo\n")
            make_synthetic_xcursor(cursors / "left_ptr", size=16)

            preview = CursorPreviewWidget(Translator("en"), inherit_enabled=False)
            preview.resize(500, 400)
            preview.load_theme(theme, preferred_size=16, blocking=True)
            preview.show()
            self.app.processEvents()

            canvas = preview._tiles[0][0]
            self.assertFalse(canvas.testAttribute(Qt.WidgetAttribute.WA_SetCursor))
            canvas.set_cursor_frame(canvas._pixmap, 2, 2)
            self.assertFalse(canvas.testAttribute(Qt.WidgetAttribute.WA_SetCursor))

            QTest.mouseMove(canvas, QPoint(20, 20))
            self.app.processEvents()
            self.assertTrue(canvas.testAttribute(Qt.WidgetAttribute.WA_SetCursor))
            self.assertFalse(canvas.cursor().pixmap().isNull())
            self.assertEqual(canvas.cursor().hotSpot(), QPoint(2, 2))

            self.app.sendEvent(canvas, QEvent(QEvent.Type.Leave))
            self.assertFalse(canvas.testAttribute(Qt.WidgetAttribute.WA_SetCursor))
            canvas.set_cursor_frame(canvas._pixmap, 2, 2)
            self.assertFalse(canvas.testAttribute(Qt.WidgetAttribute.WA_SetCursor))
            preview.close()

    def test_shuffle_bag_non_repeating(self) -> None:
        themes = [{"id": f"t{i}", "user": True} for i in range(4)]
        settings = {
            "random_pool_mode": "all",
            "active_theme": "",
            "shuffle_bag": [],
        }
        seen = []
        for _ in range(4):
            choice, bag = compute_next_random(themes, settings)
            self.assertIsNotNone(choice)
            seen.append(choice["id"])
            settings["active_theme"] = choice["id"]
            settings["shuffle_bag"] = bag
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

        choice, bag = compute_next_random(themes, settings)
        self.assertEqual(choice["id"], "checked")
        self.assertEqual(bag, [])

        settings["random_included"] = []
        choice, bag = compute_next_random(themes, settings)
        self.assertIsNone(choice)
        self.assertEqual(bag, [])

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
            os.symlink("/etc/passwd", theme_dir / "cursors" / "left_ptr")
            with self.assertRaises(ValueError):
                validate_internal_symlinks(theme_dir)

    def test_theme_root_symlink_rejected(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            tmp_p = Path(tmp)
            theme_dir = tmp_p / "theme"
            theme_dir.mkdir()
            theme_link = tmp_p / "theme-link"
            os.symlink(theme_dir, theme_link)

            with self.assertRaises(ValueError):
                validate_internal_symlinks(theme_link)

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
            self.assertEqual(Path(themes[0]["path"]), theme)

    def test_flatpak_gsettings_uses_host_dconf_config(self) -> None:
        with (
            patch("cursor_shuffle.platform_backend.IS_FLATPAK", True),
            patch("cursor_shuffle.platform_backend.Path.is_file", return_value=True),
            patch("cursor_shuffle.platform_backend.subprocess.run") as subprocess_run,
        ):
            subprocess_run.return_value = SimpleNamespace(returncode=0, stdout="", stderr="")
            self.assertEqual(
                run_platform_command(["gsettings", "get", "org.gnome.desktop.interface", "cursor-theme"]),
                (True, ""),
            )
            env = subprocess_run.call_args.kwargs["env"]
            self.assertEqual(env["XDG_CONFIG_HOME"], str(Path.home() / ".config"))
            self.assertEqual(env["GSETTINGS_BACKEND"], "dconf")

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
            os.symlink(secret, theme / "cursors" / "left_ptr")
            archive = tmp_p / "export.zip"

            with self.assertRaises(ValueError):
                export_theme_zip(theme, archive)
            self.assertFalse(archive.exists())


if __name__ == "__main__":
    unittest.main()
