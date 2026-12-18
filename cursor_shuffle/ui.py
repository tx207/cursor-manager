"""PySide6 UI for Cursor Shuffle — main window, toasts, progress, async previews."""

from __future__ import annotations

import os
import shutil
import sys
import tempfile
import time
from pathlib import Path
from typing import Any, Callable, Optional

from PySide6.QtCore import (
    QAbstractListModel,
    QCoreApplication,
    QEvent,
    QModelIndex,
    QObject,
    QPoint,
    QRect,
    QSize,
    Qt,
    QThread,
    QTimer,
    QUrl,
    Signal,
)
from PySide6.QtGui import (
    QAction,
    QColor,
    QCursor,
    QDesktopServices,
    QEnterEvent,
    QFont,
    QIcon,
    QImage,
    QKeySequence,
    QPainter,
    QPixmap,
    QStandardItem,
    QStandardItemModel,
)
from PySide6.QtNetwork import QLocalServer, QLocalSocket
from PySide6.QtWidgets import (
    QApplication,
    QCheckBox,
    QComboBox,
    QDialog,
    QFileDialog,
    QFormLayout,
    QFrame,
    QGridLayout,
    QGroupBox,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QListView,
    QListWidget,
    QListWidgetItem,
    QMainWindow,
    QMenu,
    QMessageBox,
    QProgressBar,
    QProgressDialog,
    QPushButton,
    QScrollArea,
    QSizePolicy,
    QSlider,
    QSpinBox,
    QSplitter,
    QStyle,
    QStyledItemDelegate,
    QSystemTrayIcon,
    QTabWidget,
    QTextEdit,
    QToolButton,
    QTreeView,
    QVBoxLayout,
    QWidget,
)

from PySide6.QtWidgets import QInputDialog

from . import APP_ID, APP_NAME, APP_VERSION
from .platform_factory import get_backend
from .randomizer import (
    CANONICAL_ROLES,
    LEGACY_MODE_TO_TRIGGERS,
    TRIGGER_IDS,
    AUTO_TRIGGER_IDS,
    LEGACY_MODE_TO_TRIGGERS,
    default_settings,
    detect_conflicts,
    get_auto_cooldown,
    get_shuffle_pool,
    idle_seconds,
    idle_supported,
    load_settings_file,
    migrate_legacy_config,
    plan_shuffle,
    record_shuffle_outcome,
    sanitize_pinned_roles,
    sanitize_triggers,
    save_settings_file,
)
from .xcursor import (
    extract_preview_frames,
    get_user_theme_dirs,
    load_theme_info,
    resolve_theme_inheritance_chain,
    scan_themes,
)
from .windows_cursor import (
    WIN2XCUR_SETUP_COMMANDS,
    WindowsImportCancelled,
    WindowsImportResult,
    Win2xcurNotFoundError,
    build_windows_theme,
    find_win2xcur,
    map_windows_filename,
    parse_install_inf,
    win2xcur_search_paths,
)
from .backup import create_backup_zip, restore_from_backup
from .archive_safe import extract_themes_safely
from .cursor_customization import apply_cursor_mapping, generate_mixed_cursor_theme
from .distro_info import distro_label, distro_setup_key
from .i18n import Translator, get_translator, set_translator, tr


# ---------------------------------------------------------------------------
# Stylesheet
# ---------------------------------------------------------------------------

CURSOR_SHUFFLE_STYLESHEET = """
/* Base */
QWidget { font-size: 13px; }
QMainWindow { background: #fafafa; }

/* Tabs */
QTabWidget::pane { border: 1px solid #ddd; background: white; border-radius: 4px; }
QTabBar::tab {
    padding: 8px 16px;
    margin-right: 2px;
    border-top-left-radius: 4px;
    border-top-right-radius: 4px;
    background: #f0f0f0;
}
QTabBar::tab:selected { background: white; border-bottom: 2px solid #3584e4; }
QTabBar::tab:hover { background: #e8e8e8; }

/* Buttons */
QPushButton {
    padding: 6px 12px;
    border-radius: 4px;
    background: #3584e4;
    color: white;
    border: none;
}
QPushButton:hover { background: #2a6fd4; }
QPushButton:pressed { background: #1d5bbd; }
QPushButton:disabled { background: #ccc; color: #888; }
QPushButton#secondary { background: #6c757d; }
QPushButton#secondary:hover { background: #5a6268; }
QPushButton#danger { background: #dc3545; }
QPushButton#danger:hover { background: #c82333; }

/* List / Tree */
QListWidget, QTreeView {
    border: 1px solid #ddd;
    border-radius: 4px;
    background: white;
    outline: none;
}
QListWidget::item { padding: 6px; }
QListWidget::item:selected { background: #e3f2fd; color: #1565c0; }
QListWidget::item:hover { background: #f5f5f5; }

/* ComboBox */
QComboBox {
    padding: 4px 8px;
    border: 1px solid #ccc;
    border-radius: 4px;
    background: white;
}
QComboBox::drop-down { border: none; }

/* SpinBox / Slider */
QSpinBox { padding: 4px; border: 1px solid #ccc; border-radius: 4px; }
QSlider::groove:horizontal { height: 6px; background: #ddd; border-radius: 3px; }
QSlider::handle:horizontal { width: 18px; height: 18px; border-radius: 9px; background: #3584e4; margin: -6px 0; }

/* ProgressBar */
QProgressBar {
    border: 1px solid #ddd;
    border-radius: 4px;
    text-align: center;
    background: #f0f0f0;
}
QProgressBar::chunk { background: #3584e4; border-radius: 3px; }

/* GroupBox */
QGroupBox { font-weight: bold; border: 1px solid #ddd; border-radius: 4px; margin-top: 12px; padding-top: 12px; }
QGroupBox::title { subcontrol-origin: margin; left: 10px; padding: 0 4px; }

/* ScrollArea */
QScrollArea { border: none; background: transparent; }

/* Tooltip */
QToolTip { background: #333; color: white; border: none; padding: 6px; border-radius: 4px; }

/* Toast / Banner */
#ToastLabel { background: #333; color: white; padding: 12px 20px; border-radius: 6px; font-size: 13px; }
#ToastLabel.success { background: #28a745; }
#ToastLabel.error { background: #dc3545; }
#ToastLabel.warning { background: #ffc107; color: #333; }
"""


# ---------------------------------------------------------------------------
# Toast / Banner System
# ---------------------------------------------------------------------------

class ToastManager(QObject):
    """Manages transient toast notifications."""

    def __init__(self, parent: QWidget) -> None:
        super().__init__(parent)
        self._parent = parent
        self._toasts: list[QLabel] = []

    def show_toast(self, message: str, level: str = "info", duration: int = 3000) -> None:
        toast = QLabel(message, self._parent)
        toast.setObjectName("ToastLabel")
        toast.setProperty("class", level)
        toast.setStyleSheet("""
            QLabel#ToastLabel { background: #333; color: white; padding: 12px 20px; border-radius: 6px; }
            QLabel#ToastLabel[class="success"] { background: #28a745; }
            QLabel#ToastLabel[class="error"] { background: #dc3545; }
            QLabel#ToastLabel[class="warning"] { background: #ffc107; color: #333; }
        """)
        toast.setWindowFlags(
            Qt.WindowType.ToolTip
            | Qt.WindowType.FramelessWindowHint
            | Qt.WindowType.WindowStaysOnTopHint
        )
        toast.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)
        toast.setAttribute(Qt.WidgetAttribute.WA_ShowWithoutActivating)

        # Position at bottom-right
        parent_rect = self._parent.rect()
        global_pos = self._parent.mapToGlobal(parent_rect.bottomRight())
        toast.adjustSize()
        toast.move(global_pos.x() - toast.width() - 20, global_pos.y() - toast.height() - 20)

        toast.show()
        self._toasts.append(toast)

        QTimer.singleShot(duration, lambda: self._remove_toast(toast))

    def _remove_toast(self, toast: QLabel) -> None:
        if toast in self._toasts:
            self._toasts.remove(toast)
        toast.deleteLater()


# ---------------------------------------------------------------------------
# Theme Library Model
# ---------------------------------------------------------------------------

class ThemeListModel(QAbstractListModel):
    """Model for theme library list with checkboxes."""

    CheckedRole = Qt.ItemDataRole.UserRole + 1
    ThemeIdRole = Qt.ItemDataRole.UserRole + 2
    ThemeDataRole = Qt.ItemDataRole.UserRole + 3

    def __init__(self, parent: QObject | None = None) -> None:
        super().__init__(parent)
        self._themes: list[dict] = []
        self._checked: set[str] = set()
        self._filter = "all"  # all, user, system, pool

    def set_themes(self, themes: list[dict], checked_ids: set[str]) -> None:
        self.beginResetModel()
        self._themes = themes
        self._checked = checked_ids
        self.endResetModel()

    def set_filter(self, filter_name: str) -> None:
        self._filter = filter_name
        self.layoutChanged.emit()

    def rowCount(self, parent: QModelIndex = QModelIndex()) -> int:
        return len(self._filtered_themes())

    def _filtered_themes(self) -> list[dict]:
        if self._filter == "all":
            return self._themes
        elif self._filter == "user":
            return [t for t in self._themes if t.get("user", False)]
        elif self._filter == "system":
            return [t for t in self._themes if not t.get("user", False)]
        elif self._filter == "pool":
            return [t for t in self._themes if t["id"] in self._checked]
        return self._themes

    def data(self, index: QModelIndex, role: int = Qt.ItemDataRole.DisplayRole) -> Any:
        if not index.isValid():
            return None
        themes = self._filtered_themes()
        if index.row() >= len(themes):
            return None
        theme = themes[index.row()]

        if role == Qt.ItemDataRole.DisplayRole:
            return theme["name"]
        elif role == Qt.ItemDataRole.ToolTipRole:
            return f"{theme['id']}\n{theme.get('comment', '')}"
        elif role in (self.CheckedRole, Qt.ItemDataRole.CheckStateRole):
            return Qt.CheckState.Checked if theme["id"] in self._checked else Qt.CheckState.Unchecked
        elif role == self.ThemeIdRole:
            return theme["id"]
        elif role == self.ThemeDataRole:
            return theme
        return None

    def setData(self, index: QModelIndex, value: Any, role: int = Qt.ItemDataRole.EditRole) -> bool:
        if not index.isValid() or role not in (self.CheckedRole, Qt.ItemDataRole.CheckStateRole):
            return False
        themes = self._filtered_themes()
        if index.row() >= len(themes):
            return False
        theme_id = themes[index.row()]["id"]
        if value in (Qt.CheckState.Checked, Qt.CheckState.Checked.value, 2):
            self._checked.add(theme_id)
        else:
            self._checked.discard(theme_id)
        self.dataChanged.emit(index, index, [self.CheckedRole])
        return True

    def flags(self, index: QModelIndex) -> Qt.ItemFlag:
        return super().flags(index) | Qt.ItemFlag.ItemIsUserCheckable | Qt.ItemFlag.ItemIsEnabled

    def checked_ids(self) -> set[str]:
        return self._checked.copy()

    def theme_at(self, index: QModelIndex) -> dict | None:
        themes = self._filtered_themes()
        if 0 <= index.row() < len(themes):
            return themes[index.row()]
        return None


# ---------------------------------------------------------------------------
# Preview Tile Widget
# ---------------------------------------------------------------------------

class CursorPreviewTile(QFrame):
    """A single cursor tile; decoding can be deferred to a worker thread."""

    clicked = Signal(str)

    def __init__(
        self,
        role: str,
        theme_dir: Path,
        size: int = 32,
        parent: QWidget | None = None,
        *,
        preferred_size: int | None = None,
        defer_load: bool = False,
    ) -> None:
        super().__init__(parent)
        self.role = role
        self.theme_dir = Path(theme_dir)
        self.preview_size = preferred_size if preferred_size is not None else size
        self._pixmap: QPixmap | None = None
        self._display_pixmap: QPixmap | None = None
        self._hotspot = QPoint(0, 0)
        self._display_hotspot = QPoint(0, 0)
        self._frames: list = []
        self._frame_index = 0
        self._animation_timer = QTimer(self)
        self._animation_timer.timeout.connect(self._next_frame)
        self.setFixedSize(120, 120)
        self.setFrameShape(QFrame.Shape.Box)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setToolTip(role)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(8, 8, 8, 8)
        layout.setSpacing(4)
        self._image_label = QLabel()
        self._image_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self._image_label.setFixedSize(64, 64)
        layout.addWidget(self._image_label, alignment=Qt.AlignmentFlag.AlignHCenter)
        self._role_label = QLabel(role)
        self._role_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self._role_label.setWordWrap(True)
        self._role_label.setStyleSheet("font-size: 11px; color: #666;")
        layout.addWidget(self._role_label)
        if not defer_load:
            self._load_preview()

    def _load_preview(self) -> None:
        self.set_frames(extract_preview_frames(self.theme_dir, self.role, self.preview_size))

    def clear_frames(self) -> None:
        """Release decoded images and stop this tile's animation."""
        self._animation_timer.stop()
        self._frames.clear()
        self._frame_index = 0
        self._pixmap = None
        self._display_pixmap = None
        self._image_label.clear()

    def set_frames(self, frames: list) -> None:
        """Populate a tile on the GUI thread from decoded QImage frames."""
        self._animation_timer.stop()
        self._frames = list(frames)
        self._frame_index = 0
        self._pixmap = None
        self._display_pixmap = None
        if self._frames:
            self._update_frame(0)
            if len(self._frames) > 1 and self.isVisible() and self.underMouse():
                self._start_animation()
        else:
            self._image_label.clear()
            self.setToolTip(f"{self.role}\n{tr('preview_no_frame')}")

    def _start_animation(self) -> None:
        if len(self._frames) <= 1 or not self.isVisible():
            return
        if not self._animation_timer.isActive():
            delay = self._frames[self._frame_index][3] or 100
            self._animation_timer.start(max(1, delay))

    def _update_frame(self, index: int) -> None:
        if not self._frames:
            return
        index = max(0, min(index, len(self._frames) - 1))
        image, xhot, yhot, delay = self._frames[index]
        if not isinstance(image, QImage):
            image = QImage.fromData(image)
        if image.isNull():
            return
        self._hotspot = QPoint(xhot, yhot)
        self._pixmap = QPixmap.fromImage(image)
        self._display_pixmap = self._pixmap.scaled(
            64, 64, Qt.AspectRatioMode.KeepAspectRatio,
            Qt.TransformationMode.SmoothTransformation,
        )
        sx = self._display_pixmap.width() / max(1, self._pixmap.width())
        sy = self._display_pixmap.height() / max(1, self._pixmap.height())
        self._display_hotspot = QPoint(round(xhot * sx), round(yhot * sy))
        self._image_label.setPixmap(self._display_pixmap)
        self.setToolTip(
            f"{self.role}\n{image.width()}x{image.height()} · "
            f"hotspot {xhot},{yhot}" + (f" · {delay} ms" if delay else "")
        )
        self._frame_index = index
        if len(self._frames) > 1:
            self._animation_timer.setInterval(max(1, delay or 100))

    def _next_frame(self) -> None:
        if not self.isVisible():
            self._animation_timer.stop()
            return
        if len(self._frames) > 1:
            self._update_frame((self._frame_index + 1) % len(self._frames))

    def enterEvent(self, event: QEvent) -> None:
        if self._display_pixmap is not None and not self._display_pixmap.isNull():
            self.setCursor(QCursor(self._display_pixmap, self._display_hotspot.x(), self._display_hotspot.y()))
        if isinstance(event, QEnterEvent):
            super().enterEvent(event)
        self._start_animation()

    def leaveEvent(self, event: QEvent) -> None:
        self._animation_timer.stop()
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        super().leaveEvent(event)

    def hideEvent(self, event: QEvent) -> None:
        self._animation_timer.stop()
        super().hideEvent(event)

    def mousePressEvent(self, event: Any) -> None:
        if event.button() == Qt.MouseButton.LeftButton:
            self.clicked.emit(self.role)
        super().mousePressEvent(event)


class CheckerboardCanvas(QWidget):
    """Cursor canvas that scales image and hotspot by the same factor."""

    def __init__(self, size: int = 64, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setMinimumSize(size, size)
        self._source_pixmap = QPixmap()
        self._source_hotspot = QPoint(0, 0)
        self._scaled_cache: tuple[QPixmap, int, int] | None = None
        self.setMouseTracking(True)

    def set_cursor_frame(self, pixmap: QPixmap, xhot: int, yhot: int) -> None:
        self._source_pixmap = QPixmap(pixmap)
        self._source_hotspot = QPoint(xhot, yhot)
        self._scaled_cache = None
        self.update()

    def _scaled_for_display(self) -> tuple[QPixmap, int, int]:
        if self._scaled_cache is not None:
            return self._scaled_cache
        if self._source_pixmap.isNull():
            return QPixmap(), 0, 0
        available_w = max(1, self.width() - 10)
        available_h = max(1, self.height() - 10)
        factor = min(
            1.0,
            available_w / max(1, self._source_pixmap.width()),
            available_h / max(1, self._source_pixmap.height()),
        )
        scaled = self._source_pixmap.scaled(
            max(1, round(self._source_pixmap.width() * factor)),
            max(1, round(self._source_pixmap.height() * factor)),
            Qt.AspectRatioMode.KeepAspectRatio,
            Qt.TransformationMode.SmoothTransformation,
        )
        sx = scaled.width() / max(1, self._source_pixmap.width())
        sy = scaled.height() / max(1, self._source_pixmap.height())
        hx = round(self._source_hotspot.x() * sx)
        hy = round(self._source_hotspot.y() * sy)
        self._scaled_cache = (scaled, hx, hy)
        return self._scaled_cache

    def paintEvent(self, event: Any) -> None:
        painter = QPainter(self)
        painter.fillRect(self.rect(), QColor("#f5f5f5"))
        tile = 10
        for y in range(0, self.height(), tile):
            for x in range(0, self.width(), tile):
                if (x // tile + y // tile) % 2:
                    painter.fillRect(x, y, tile, tile, QColor("#dddddd"))
        pixmap, _hx, _hy = self._scaled_for_display()
        if not pixmap.isNull():
            painter.drawPixmap((self.width() - pixmap.width()) // 2, (self.height() - pixmap.height()) // 2, pixmap)

    def resizeEvent(self, event: Any) -> None:
        self._scaled_cache = None
        super().resizeEvent(event)

    def enterEvent(self, event: QEvent) -> None:
        pixmap, hx, hy = self._scaled_for_display()
        if not pixmap.isNull():
            self.setAttribute(Qt.WidgetAttribute.WA_SetCursor, True)
            self.setCursor(QCursor(pixmap, hx, hy))
        if isinstance(event, QEnterEvent):
            super().enterEvent(event)

    def leaveEvent(self, event: QEvent) -> None:
        self.unsetCursor()
        self.setAttribute(Qt.WidgetAttribute.WA_SetCursor, False)
        super().leaveEvent(event)


class _PreviewWorker(QThread):
    completed = Signal(int, object)
    failed = Signal(int, str)

    def __init__(self, generation: int, theme: Path, roles: list[str], size: int, parent: QObject) -> None:
        super().__init__(parent)
        self.generation = generation
        self.theme = theme
        self.roles = roles
        self.size = size

    def run(self) -> None:
        try:
            for role in self.roles:
                if self.isInterruptionRequested():
                    return
                frames = extract_preview_frames(self.theme, role, self.size)
                if self.isInterruptionRequested():
                    return
                # Emit per role so the GUI can show tiles progressively and the
                # worker does not retain every decoded image until the end.
                self.completed.emit(self.generation, [(role, frames)])
        except Exception as exc:
            self.failed.emit(self.generation, str(exc))


class CursorPreviewWidget(QWidget):
    """Scrollable all-file preview with asynchronous, stale-safe decoding."""

    tile_clicked = Signal(str)

    def __init__(
        self,
        i18n: Translator | None = None,
        inherit_enabled: bool = True,
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(parent)
        self.i18n = i18n
        self.inherit_enabled = inherit_enabled
        # Each entry is (tile, role) so callers can reach the widget directly.
        self._tiles: list[tuple[CursorPreviewTile, str]] = []
        self._workers: dict[int, _PreviewWorker] = {}
        self._generation = 0
        self._loaded_key: tuple[str, int, bool] | None = None
        outer = QVBoxLayout(self)
        self._scroll = QScrollArea()
        self._scroll.setWidgetResizable(True)
        self._grid_widget = QWidget()
        self._grid = QGridLayout(self._grid_widget)
        self._scroll.setWidget(self._grid_widget)
        outer.addWidget(self._scroll)

    def cancel(self, wait: bool = False) -> None:
        """Invalidate pending work and release the current tiles."""
        self._generation += 1
        self._loaded_key = None
        # Keep worker references until finished; destroying a running QThread
        # is unsafe. The generation check makes stale results harmless.
        workers = list(self._workers.items())
        for _generation, worker in workers:
            worker.requestInterruption()
        for tile, _role in self._tiles:
            tile.clear_frames()
        while self._grid.count():
            item = self._grid.takeAt(0)
            if item.widget():
                item.widget().deleteLater()
        self._tiles.clear()
        if wait:
            for generation, worker in workers:
                if worker.isRunning():
                    worker.wait(2000)
                if not worker.isRunning():
                    self._workers.pop(generation, None)

    def _clear(self) -> None:
        self.cancel()

    def load_theme(self, theme_dir: Path, preferred_size: int = 24, async_decode: bool = True) -> None:
        self._clear()
        generation = self._generation
        theme_dir = Path(theme_dir)
        self._loaded_key = (str(theme_dir.resolve()), preferred_size, self.inherit_enabled)
        cursors_dir = theme_dir / "cursors"
        try:
            roles = sorted(
                {path.name for path in cursors_dir.iterdir() if path.is_file() or path.is_symlink()},
                key=str.lower,
            ) if cursors_dir.is_dir() else []
        except OSError:
            roles = []
        if self.inherit_enabled:
            roles = sorted(set(roles) | set(CANONICAL_ROLES), key=str.lower)
        if not roles:
            roles = ["default"]
        for index, role in enumerate(roles):
            tile = CursorPreviewTile(
                role, theme_dir, preferred_size=preferred_size, defer_load=True
            )
            tile.clicked.connect(self.tile_clicked)
            self._tiles.append((tile, role))
            self._grid.addWidget(tile, index // 5, index % 5)

        if not async_decode:
            for tile, role in self._tiles:
                tile.set_frames(extract_preview_frames(theme_dir, role, preferred_size))
            return
        worker = _PreviewWorker(generation, theme_dir, roles, preferred_size, self)
        self._workers[generation] = worker
        worker.completed.connect(self._on_decoded)
        worker.failed.connect(self._on_decode_failed)
        worker.finished.connect(lambda g=generation: self._workers.pop(g, None))
        # The worker is parented to this widget, so Qt frees it with us.
        # Calling deleteLater() from inside its own finished() signal deletes
        # the still-shared QThread object and crashes the next event loop pass.
        worker.start()

    def _on_decoded(self, generation: int, decoded: object) -> None:
        if generation != self._generation:
            return
        by_role = {role: tile for tile, role in self._tiles}
        for role, frames in decoded:  # type: ignore[union-attr]
            tile = by_role.get(role)
            if tile is not None:
                tile.set_frames(frames)

    def _on_decode_failed(self, generation: int, message: str) -> None:
        if generation == self._generation:
            self.setToolTip(message)

    def closeEvent(self, event: QEvent) -> None:
        self.cancel(wait=True)
        super().closeEvent(event)


class Win2xcurSetupDialog(QDialog):
    """Distro-specific win2xcur instructions with copy/recheck/browse."""

    def __init__(self, parent: QWidget | None = None, i18n: Translator | None = None) -> None:
        super().__init__(parent)
        self.i18n = i18n
        self.win2xcur_path: Path | None = None
        self._error_lbl: QLabel | None = None
        self.setWindowTitle(tr("win2xcur_setup_title"))
        layout = QVBoxLayout(self)
        layout.addWidget(QLabel(tr("win2xcur_setup_intro")))
        self.distro_combo = QComboBox()
        for key in ("ubuntu", "debian", "fedora", "arch", "opensuse", "alpine", "other"):
            self.distro_combo.addItem(key, key)
        detected = distro_setup_key()
        index = self.distro_combo.findData(detected if detected in WIN2XCUR_SETUP_COMMANDS else "other")
        self.distro_combo.setCurrentIndex(max(0, index))
        self.distro_combo.currentIndexChanged.connect(self._update_commands)
        layout.addWidget(self.distro_combo)
        self.step1_edit = QTextEdit()
        self.step1_edit.setReadOnly(True)
        self.step2_edit = QTextEdit()
        self.step2_edit.setReadOnly(True)
        layout.addWidget(QLabel(tr("system_packages")))
        layout.addWidget(self.step1_edit)
        self._copy1 = QPushButton(tr("copy_step", number=1))
        self._copy1.clicked.connect(lambda: self._copy(self.step1_edit))
        layout.addWidget(self._copy1)
        layout.addWidget(QLabel(tr("converter_step")))
        layout.addWidget(self.step2_edit)
        self._copy2 = QPushButton(tr("copy_step", number=2))
        self._copy2.clicked.connect(lambda: self._copy(self.step2_edit))
        layout.addWidget(self._copy2)
        self._browse_btn = QPushButton(tr("browse_win2xcur"))
        self._browse_btn.clicked.connect(self._browse)
        layout.addWidget(self._browse_btn)
        self._recheck_btn = QPushButton(tr("recheck_install"))
        self._recheck_btn.clicked.connect(self.recheck)
        layout.addWidget(self._recheck_btn)
        buttons = QHBoxLayout()
        self.continue_btn = QPushButton(tr("continue"))
        self.continue_btn.setEnabled(False)
        self.continue_btn.clicked.connect(self.accept)
        cancel = QPushButton(tr("cancel"))
        cancel.clicked.connect(self.reject)
        buttons.addStretch()
        buttons.addWidget(cancel)
        buttons.addWidget(self.continue_btn)
        layout.addLayout(buttons)
        self._update_commands()
        self.recheck()

    def _update_commands(self, *_args: object) -> None:
        key = self.distro_combo.currentData() or "other"
        commands = WIN2XCUR_SETUP_COMMANDS.get(key, WIN2XCUR_SETUP_COMMANDS["other"])
        self.step1_edit.setPlainText(commands[0])
        self.step2_edit.setPlainText(commands[1])

    def _copy(self, edit: QTextEdit) -> None:
        QApplication.clipboard().setText(edit.toPlainText())

    def _set_error(self, message: str | None) -> None:
        if message is None:
            if self._error_lbl is not None:
                self._error_lbl.hide()
                self._error_lbl.deleteLater()
                self._error_lbl = None
            return
        if self._error_lbl is None:
            self._error_lbl = QLabel()
            self._error_lbl.setWordWrap(True)
            self._error_lbl.setStyleSheet("color: #b91c1c;")
            self.layout().insertWidget(1, self._error_lbl)
        self._error_lbl.setText(message)
        self._error_lbl.show()

    def recheck(self) -> bool:
        path = find_win2xcur()
        self.win2xcur_path = path
        self.continue_btn.setEnabled(path is not None)
        if path is None:
            searched = ["$PATH", *(str(item) for item in win2xcur_search_paths())]
            self._set_error(tr("win2xcur_not_found") + "\n" + "\n".join(searched))
            return False
        self._set_error(None)
        return True

    def _browse(self) -> None:
        filename, _selected = QFileDialog.getOpenFileName(self, "Select win2xcur")
        if not filename:
            return
        path = Path(filename)
        if not path.is_file():
            self.win2xcur_path = None
            self.continue_btn.setEnabled(False)
            self._set_error(tr("selected_not_file"))
            return
        self.win2xcur_path = path
        self.continue_btn.setEnabled(True)
        self._set_error(None)


BLZ_DOWNLOAD_LINKS: tuple[tuple[str, str], ...] = (
    ("blz_link_x", "https://x.com/BLZ_pixel"),
    ("blz_link_pixiv", "https://www.pixiv.net/users/5180178"),
    ("blz_link_kofi", "https://ko-fi.com/blz_404"),
    ("blz_link_kofi_shop", "https://ko-fi.com/blz_404/shop"),
    ("blz_link_vsthemes", "https://vsthemes.org/en/cursors/anime/72070-vivian-zzz.html"),
)
BLZ_OFFICIAL_LINK_KEYS = frozenset({"blz_link_x", "blz_link_pixiv"})
BLZ_HIGHLIGHT_LINK_KEYS = frozenset({"blz_link_kofi", "blz_link_kofi_shop"})


class BlzGuideDialog(QDialog):
    """Guide users to BLZ cursor packs and explain how to import them."""

    def __init__(self, parent: QWidget | None = None, i18n: Translator | None = None) -> None:
        super().__init__(parent)
        self.i18n = i18n
        self.setWindowTitle(self._tr("blz_guide_title"))
        self.setModal(False)
        self.resize(560, 0)

        layout = QVBoxLayout(self)
        layout.setSpacing(12)

        intro = QLabel(self._tr("blz_guide_intro"))
        intro.setWordWrap(True)
        layout.addWidget(intro)

        def add_section(key: str) -> None:
            label = QLabel(self._tr(key))
            label.setStyleSheet("font-weight: 600;")
            layout.addWidget(label)

        def add_link(name_key: str, url: str, highlight: bool = False) -> None:
            container = QFrame()
            row = QHBoxLayout(container)
            row.setContentsMargins(10 if highlight else 4, 10 if highlight else 4, 10 if highlight else 4, 10 if highlight else 4)
            text_column = QVBoxLayout()
            name_label = QLabel(("★ " if highlight else "") + self._tr(name_key))
            name_label.setStyleSheet(
                "font-weight: 800; font-size: 15px; color: #9f1239;"
                if highlight else "font-weight: 600;"
            )
            description_label = QLabel(self._tr(f"{name_key}_desc"))
            description_label.setObjectName("mutedText")
            description_label.setWordWrap(True)
            text_column.addWidget(name_label)
            text_column.addWidget(description_label)
            row.addLayout(text_column, 1)

            open_button = QPushButton(self._tr("blz_guide_open"))
            open_button.setCursor(Qt.CursorShape.PointingHandCursor)
            if highlight:
                container.setObjectName("kofiHighlight")
                container.setStyleSheet(
                    "QFrame#kofiHighlight { background: #fff1f2; border: 2px solid #e11d48; "
                    "border-radius: 10px; }"
                )
                open_button.setStyleSheet(
                    "padding: 8px 16px; font-size: 13px; font-weight: 800; "
                    "background: #e11d48; color: #ffffff; border: 1px solid #9f1239; "
                    "border-radius: 7px;"
                )
                open_button.setToolTip(tr("kofi_support"))
            else:
                open_button.setStyleSheet("padding: 5px 12px; font-size: 12px;")
            open_button.clicked.connect(
                lambda _checked=False, target=url: QDesktopServices.openUrl(QUrl(target))
            )
            row.addWidget(open_button)
            layout.addWidget(container)

        add_section("blz_section_official")
        for name_key, url in BLZ_DOWNLOAD_LINKS:
            if name_key in BLZ_OFFICIAL_LINK_KEYS:
                add_link(name_key, url)

        add_section("blz_section_third_party")
        for name_key, url in BLZ_DOWNLOAD_LINKS:
            if name_key not in BLZ_OFFICIAL_LINK_KEYS:
                add_link(name_key, url, highlight=(name_key in BLZ_HIGHLIGHT_LINK_KEYS))

        howto = QLabel(self._tr("blz_howto"))
        howto.setWordWrap(True)
        layout.addWidget(howto)

        close_button = QPushButton(self._tr("blz_guide_close"))
        close_button.setObjectName("accentBtn")
        close_button.clicked.connect(self.accept)
        button_row = QHBoxLayout()
        button_row.addStretch()
        button_row.addWidget(close_button)
        layout.addLayout(button_row)

    def _tr(self, key: str) -> str:
        return self.i18n.tr(key) if self.i18n is not None else key


# ---------------------------------------------------------------------------
# Main Window
# ---------------------------------------------------------------------------

def _load_app_icon() -> QIcon:
    """Load the bundled application icon (.ico/.svg) with theme fallback."""
    bases: list[Path] = []
    if getattr(sys, "frozen", False) and hasattr(sys, "_MEIPASS"):
        bases.append(Path(sys._MEIPASS))
    bases.append(Path(__file__).resolve().parent.parent)

    for base in bases:
        icon_dir = base / "data" / "icons" / "hicolor" / "scalable" / "apps"
        for ext in ("ico", "svg", "png"):
            candidate = icon_dir / f"{APP_ID}.{ext}"
            if candidate.is_file():
                icon = QIcon(str(candidate))
                if not icon.isNull():
                    return icon

    theme_icon = QIcon.fromTheme(APP_ID)
    if not theme_icon.isNull():
        return theme_icon
    return QIcon(":/icon.png")


class MainWindow(QMainWindow):
    def __init__(self, start_hidden: bool = False) -> None:
        super().__init__()
        self.setWindowTitle(APP_NAME)
        self.setWindowIcon(_load_app_icon())
        self.setMinimumSize(1000, 700)

        self._backend = get_backend()
        self._settings = load_settings_file()
        self._translator = Translator(self._settings.get("language", "auto"))
        set_translator(self._translator)

        self._themes: list[dict] = []
        self._model = ThemeListModel(self)
        self._model.dataChanged.connect(self._on_pool_model_changed)
        self._toast_manager = ToastManager(self)
        self._ipc_server: QLocalServer | None = None
        self._shuffle_timer: QTimer | None = None
        self._idle_timer: QTimer | None = None
        self._schedule_timer: QTimer | None = None
        self._idle_triggered = False
        self._closing = False
        self._click_counter = 0
        self._blz_guide_dialog: BlzGuideDialog | None = None
        self._preview_theme_path: Path | None = None

        self._init_ipc()
        self._init_ui()
        self._load_themes()
        self._apply_settings_to_ui()
        self._start_background_tasks(include_startup=True)
        if self._settings.get("hotkey"):
            QTimer.singleShot(0, self._register_saved_shortcut)
        QTimer.singleShot(600, self._maybe_show_blz_guide_first_run)

        if start_hidden:
            self.hide()

    # -----------------------------------------------------------------------
    # IPC (Single Instance)
    # -----------------------------------------------------------------------

    def _init_ipc(self) -> None:
        self._ipc_server = QLocalServer(self)
        self._ipc_server.newConnection.connect(self._handle_ipc_connection)
        if not self._ipc_server.listen(self._backend.IPC_SERVER_NAME):
            # A previous crash can leave a stale socket.  The bootstrap already
            # tried IPC, so retry once after removing that stale endpoint.
            if QLocalServer.removeServer(self._backend.IPC_SERVER_NAME):
                self._ipc_server.listen(self._backend.IPC_SERVER_NAME)

    def _handle_ipc_connection(self) -> None:
        socket = self._ipc_server.nextPendingConnection()
        if socket:
            socket.readyRead.connect(lambda: self._process_ipc_command(socket))

    def _process_ipc_command(self, socket: QLocalSocket) -> None:
        data = socket.readAll().data().decode("utf-8", errors="replace").strip()
        response = "OK"

        if data == "SHOW":
            self.showNormal()
            self.raise_()
            self.activateWindow()
        elif data == "STATUS":
            response = self._format_status()
        elif data.startswith("APPLY:"):
            theme_id = data.split(":", 1)[1]
            response = "OK" if self._apply_theme_by_id(theme_id) else "ERROR"
        elif data.startswith("SIZE:"):
            try:
                size = int(data.split(":", 1)[1])
                response = "OK" if self._set_size(size) else "ERROR"
            except ValueError:
                response = "ERROR"
        elif data == "RANDOM":
            self._shuffle_now(force=False)
        elif data == "RANDOM_FORCE":
            self._shuffle_now(force=True)
        elif data.startswith("SETTRIGGERS:"):
            triggers = data.split(":", 1)[1].split(",")
            self._set_triggers(triggers)
        elif data.startswith("SETMODE:"):
            mode = data.split(":", 1)[1]
            self._set_legacy_mode(mode)

        socket.write(response.encode("utf-8"))
        socket.flush()
        socket.disconnectFromServer()

    def _format_status(self) -> str:
        import json
        pool = get_shuffle_pool(self._themes, self._settings)
        out = {
            "app": APP_NAME,
            "version": APP_VERSION,
            "active_theme": self._settings.get("active_theme", ""),
            "size": int(self._settings.get("size", 24)),
            "shuffle_bag_remaining": len(self._settings.get("shuffle_bag", [])),
            "random_enabled": bool(self._settings.get("random_enabled", False)),
            "triggers": sanitize_triggers(self._settings.get("shuffle_triggers")),
            "pinned_roles": sanitize_pinned_roles(self._settings.get("pinned_roles")),
            "click_counter": int(self._settings.get("shuffle_click_counter", 0) or 0),
            "clicks_per_shuffle": int(self._settings.get("clicks_per_shuffle", 5) or 5),
        }
        return json.dumps(out, ensure_ascii=False)

    # -----------------------------------------------------------------------
    # UI Setup
    # -----------------------------------------------------------------------

    def _init_ui(self) -> None:
        # Central widget with tabs
        self._tabs = QTabWidget()
        self.setCentralWidget(self._tabs)

        # Tab 1: Library
        self._library_widget = self._create_library_tab()
        self._tabs.addTab(self._library_widget, tr("theme_library"))

        # Tab 2: Automation
        self._automation_widget = self._create_automation_tab()
        self._tabs.addTab(self._automation_widget, tr("automation"))

        # Tab 3: Preview
        self._preview_widget = self._create_preview_tab()
        self._tabs.addTab(self._preview_widget, tr("preview"))
        self._init_random_menu()

        # System Tray
        self._init_tray()

        # Menu bar
        self._init_menu()
        self._tabs.currentChanged.connect(self._on_tab_changed)

    def _create_library_tab(self) -> QWidget:
        widget = QWidget()
        layout = QHBoxLayout(widget)
        layout.setContentsMargins(8, 8, 8, 8)
        layout.setSpacing(8)

        # Left: Theme list with filters
        left = QWidget()
        left_layout = QVBoxLayout(left)
        left_layout.setContentsMargins(0, 0, 0, 0)

        # Filter buttons
        filter_bar = QHBoxLayout()
        self._filter_all_btn = QPushButton(tr("all_themes"))
        self._filter_all_btn.setCheckable(True)
        self._filter_all_btn.setChecked(True)
        self._filter_user_btn = QPushButton(tr("user_themes"))
        self._filter_user_btn.setCheckable(True)
        self._filter_system_btn = QPushButton(tr("system_themes"))
        self._filter_system_btn.setCheckable(True)
        self._filter_pool_btn = QPushButton(tr("shuffle_pool"))
        self._filter_pool_btn.setCheckable(True)

        for btn in [self._filter_all_btn, self._filter_user_btn, self._filter_system_btn, self._filter_pool_btn]:
            btn.clicked.connect(lambda checked, b=btn: self._on_filter_clicked(b))
            filter_bar.addWidget(btn)
        filter_bar.addStretch()

        # Random menu
        self._random_menu_btn = QToolButton()
        self._random_menu_btn.setText(tr("shuffle_pool") + " ▾")
        self._random_menu_btn.setPopupMode(QToolButton.ToolButtonPopupMode.InstantPopup)
        # Menu will be created in _update_random_menu
        filter_bar.addWidget(self._random_menu_btn)

        left_layout.addLayout(filter_bar)

        # Theme list
        self._theme_list = QListView()
        self._theme_list.setModel(self._model)
        self._theme_list.setSelectionMode(QListView.SelectionMode.SingleSelection)
        self._theme_list.setItemDelegate(ThemeItemDelegate(self._theme_list))
        self._theme_list.clicked.connect(self._on_theme_selected)
        left_layout.addWidget(self._theme_list)

        # Action buttons
        btn_layout = QHBoxLayout()
        self._apply_btn = QPushButton(tr("apply_theme"))
        self._apply_btn.clicked.connect(self._apply_selected_theme)
        self._shuffle_btn = QPushButton(tr("shuffle_now"))
        self._shuffle_btn.clicked.connect(lambda: self._shuffle_now(force=False))
        self._refresh_btn = QPushButton(tr("refresh"))
        self._refresh_btn.clicked.connect(self._load_themes)
        self._import_btn = QToolButton()
        self._import_btn.setText(tr("import_menu") + " ▾")
        self._import_btn.setPopupMode(QToolButton.ToolButtonPopupMode.InstantPopup)
        self._init_import_menu()

        btn_layout.addWidget(self._apply_btn)
        btn_layout.addWidget(self._shuffle_btn)
        btn_layout.addWidget(self._refresh_btn)
        btn_layout.addStretch()
        btn_layout.addWidget(self._import_btn)
        left_layout.addLayout(btn_layout)

        layout.addWidget(left, 1)

        # Right: Preview pane
        right = QWidget()
        right_layout = QVBoxLayout(right)
        right_layout.setContentsMargins(0, 0, 0, 0)

        # Size control
        size_bar = QHBoxLayout()
        size_bar.addWidget(QLabel(tr("size_label")))
        self._size_slider = QSlider(Qt.Orientation.Horizontal)
        self._size_slider.setRange(16, 64)
        self._size_slider.setSingleStep(4)
        self._size_slider.setPageStep(8)
        self._size_slider.setFixedWidth(200)
        self._size_slider.valueChanged.connect(self._on_size_changed)
        size_bar.addWidget(self._size_slider)
        self._size_label = QLabel("24")
        self._size_label.setFixedWidth(30)
        size_bar.addWidget(self._size_label)
        self._instant_apply_cb = QCheckBox(tr("instant_apply"))
        size_bar.addWidget(self._instant_apply_cb)
        size_bar.addStretch()
        right_layout.addLayout(size_bar)

        # Shared asynchronous preview (all files, aliases and animation).
        self._library_preview = CursorPreviewWidget(
            self._translator,
            inherit_enabled=bool(self._settings.get("preview_inherit_parent", True)),
        )
        self._library_preview.tile_clicked.connect(self._on_preview_tile_clicked)
        right_layout.addWidget(self._library_preview)

        layout.addWidget(right, 1)

        return widget

    def _create_automation_tab(self) -> QWidget:
        widget = QWidget()
        layout = QVBoxLayout(widget)
        layout.setContentsMargins(16, 16, 16, 16)
        layout.setSpacing(16)

        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        content = QWidget()
        content_layout = QVBoxLayout(content)
        content_layout.setSpacing(16)

        # Trigger groups
        triggers = [
            ("timer", tr("timer_trigger"), [
                ("interval_minutes", tr("interval_minutes"), QSpinBox, {"min": 1, "max": 1440, "suffix": " min"}),
                ("reset_timer_on_manual", tr("reset_on_manual"), QCheckBox, {}),
            ]),
            ("clicks", tr("clicks_trigger"), [
                ("clicks_per_shuffle", tr("presses_per_shuffle"), QSpinBox, {"min": 1, "max": 100}),
            ]),
            ("startup", tr("startup_trigger"), [
                ("startup_delay_seconds", tr("startup_delay"), QSpinBox, {"min": 0, "max": 60, "suffix": " s"}),
            ]),
            ("schedule", tr("schedule_trigger"), [
                ("schedule_times", tr("schedule_times"), QLineEdit, {"placeholder": "08:00,12:00,18:00"}),
            ]),
            ("per_role", tr("per_role_trigger"), [
                ("per_role_random_percent", tr("per_role_percent"), QSpinBox, {"min": 10, "max": 100, "suffix": "%"}),
                ("per_role_avoid_last", tr("per_role_avoid_last"), QCheckBox, {}),
            ]),
            ("idle", tr("idle_trigger"), [
                ("idle_minutes", tr("idle_minutes"), QSpinBox, {"min": 1, "max": 480, "suffix": " min"}),
            ]),
        ]

        self._trigger_widgets: dict[str, dict] = {}
        for trigger_id, label, fields in triggers:
            group = QGroupBox(label)
            group.setCheckable(True)
            group.setChecked(trigger_id in self._settings.get("shuffle_triggers", []))
            group.toggled.connect(lambda checked, tid=trigger_id: self._on_trigger_toggled(tid, checked))
            form = QFormLayout(group)
            widgets = {}
            for field_name, field_label, widget_class, kwargs in fields:
                if widget_class == QSpinBox:
                    w = QSpinBox()
                    w.setRange(kwargs.get("min", 0), kwargs.get("max", 100))
                    if "suffix" in kwargs:
                        w.setSuffix(kwargs["suffix"])
                elif widget_class == QCheckBox:
                    w = QCheckBox()
                elif widget_class == QLineEdit:
                    w = QLineEdit()
                    w.setPlaceholderText(kwargs.get("placeholder", ""))
                else:
                    w = QWidget()
                w.setProperty("setting_key", field_name)
                if hasattr(w, "valueChanged"):
                    w.valueChanged.connect(lambda v, k=field_name: self._on_setting_changed(k, v))
                elif hasattr(w, "stateChanged"):
                    w.stateChanged.connect(lambda v, k=field_name: self._on_setting_changed(k, v == Qt.CheckState.Checked.value))
                elif hasattr(w, "textChanged"):
                    w.textChanged.connect(lambda v, k=field_name: self._on_setting_changed(k, v))
                form.addRow(field_label, w)
                widgets[field_name] = w
            self._trigger_widgets[trigger_id] = {"group": group, "widgets": widgets}
            content_layout.addWidget(group)

        # Conflicts
        self._conflicts_label = QLabel()
        self._conflicts_label.setWordWrap(True)
        self._conflicts_label.setStyleSheet("color: #856404; background: #fff3cd; padding: 8px; border-radius: 4px;")
        self._conflicts_label.hide()
        content_layout.addWidget(self._conflicts_label)

        # Pinned roles
        pin_group = QGroupBox(tr("pinned_roles"))
        pin_form = QFormLayout(pin_group)
        self._pin_combos: dict[str, QComboBox] = {}
        for role in CANONICAL_ROLES:
            combo = QComboBox()
            combo.addItem(tr("not_pinned"), "")
            combo.setProperty("role", role)
            combo.currentIndexChanged.connect(lambda idx, r=role: self._on_pin_changed(r, idx))
            pin_form.addRow(tr("role_" + role.replace("-", "_")), combo)
            self._pin_combos[role] = combo
        content_layout.addWidget(pin_group)

        # GNOME/Windows integration
        integration_group = QGroupBox(tr("gnome_integration"))
        integration_form = QFormLayout(integration_group)

        # Global shortcut
        shortcut_layout = QHBoxLayout()
        self._shortcut_edit = QLineEdit()
        self._shortcut_edit.setReadOnly(True)
        self._shortcut_edit.setPlaceholderText(tr("shortcut_label"))
        self._set_shortcut_btn = QPushButton(tr("set_shortcut"))
        self._set_shortcut_btn.clicked.connect(self._capture_shortcut)
        self._remove_shortcut_btn = QPushButton(tr("remove_shortcut"))
        self._remove_shortcut_btn.clicked.connect(self._remove_shortcut)
        shortcut_layout.addWidget(self._shortcut_edit)
        shortcut_layout.addWidget(self._set_shortcut_btn)
        shortcut_layout.addWidget(self._remove_shortcut_btn)
        integration_form.addRow(tr("global_shortcut"), shortcut_layout)

        # Autostart
        self._autostart_cb = QCheckBox(tr("enable_autostart"))
        self._autostart_cb.setChecked(self._backend.is_autostart_enabled())
        self._autostart_cb.toggled.connect(self._on_autostart_toggled)
        integration_form.addRow(tr("autostart"), self._autostart_cb)

        # Tray
        self._tray_cb = QCheckBox(tr("minimize_to_tray"))
        self._tray_cb.setChecked(self._settings.get("close_behavior") == "tray")
        self._tray_cb.toggled.connect(self._on_tray_toggled)
        integration_form.addRow(tr("tray"), self._tray_cb)

        content_layout.addWidget(integration_group)

        content_layout.addStretch()
        scroll.setWidget(content)
        layout.addWidget(scroll)

        self._update_conflicts()
        self._update_pin_combos()
        return widget

    def _create_preview_tab(self) -> QWidget:
        widget = QWidget()
        layout = QVBoxLayout(widget)
        layout.setContentsMargins(8, 8, 8, 8)

        # Role mapping controls
        map_group = QGroupBox("Cursor Role Mapping")
        map_form = QFormLayout(map_group)

        self._target_role_combo = QComboBox()
        self._source_role_combo = QComboBox()
        for role in CANONICAL_ROLES:
            self._target_role_combo.addItem(role, role)
            self._source_role_combo.addItem(role, role)

        self._target_role_combo.currentIndexChanged.connect(self._on_mapping_changed)
        self._source_role_combo.currentIndexChanged.connect(self._on_mapping_changed)

        map_form.addRow("Cursor Role (Target)", self._target_role_combo)
        map_form.addRow("Use Image From (Source)", self._source_role_combo)

        self._default_role_btn = QPushButton(tr("default_btn"))
        self._default_role_btn.clicked.connect(self._reset_single_mapping)
        map_form.addRow("", self._default_role_btn)

        self._restore_all_btn = QPushButton(tr("restore_originals"))
        self._restore_all_btn.clicked.connect(self._restore_all_mappings)
        map_form.addRow("", self._restore_all_btn)

        layout.addWidget(map_group)

        # Preview tiles for current theme
        self._detail_preview = CursorPreviewWidget(
            self._translator,
            inherit_enabled=bool(self._settings.get("preview_inherit_parent", True)),
        )
        layout.addWidget(self._detail_preview)

        return widget

    def _init_import_menu(self) -> None:
        menu = QMenu(self)
        menu.addAction(tr("import_xcursor"), lambda: self._import_xcursor_theme())
        menu.addAction(tr("import_windows"), lambda: self._import_windows_cursor())
        menu.addAction(tr("import_windows_folder"), lambda: self._import_windows_cursor_folder())
        menu.addSeparator()
        menu.addAction(tr("import_blz_guide"), lambda: self._show_blz_guide())
        menu.addSeparator()
        menu.addAction(tr("create_backup"), lambda: self._create_backup())
        menu.addAction(tr("restore_backup"), lambda: self._restore_backup())
        self._import_btn.setMenu(menu)

    def _init_random_menu(self) -> None:
        menu = QMenu(self)
        menu.addAction("Select All User Themes", lambda: self._select_all_user_themes())
        menu.addAction("Select All Themes", lambda: self._select_all_themes())
        menu.addAction("Clear Pool", lambda: self._clear_pool())
        self._random_menu_btn.setMenu(menu)

    def _init_menu(self) -> None:
        menubar = self.menuBar()
        # File menu
        file_menu = menubar.addMenu("&File")
        file_menu.addAction(tr("import_xcursor"), self._import_xcursor_theme)
        file_menu.addAction(tr("import_windows"), self._import_windows_cursor)
        file_menu.addSeparator()
        file_menu.addAction(tr("create_backup"), self._create_backup)
        file_menu.addAction(tr("restore_backup"), self._restore_backup)
        file_menu.addSeparator()
        file_menu.addAction("&Quit", self._quit_application)

        # Help menu
        help_menu = menubar.addMenu("&Help")
        help_menu.addAction(tr("import_blz_guide"), self._show_blz_guide)
        help_menu.addAction("About", self._show_about)

    def _init_tray(self) -> None:
        self.tray = QSystemTrayIcon(self)
        self.tray.setIcon(_load_app_icon())
        self.tray.setToolTip(APP_NAME)
        self.tray.activated.connect(self._on_tray_activated)

        # Keep both the Python reference and Qt parent alive for the tray menu.
        self._tray_menu = QMenu(self)
        self._tray_menu.addAction(tr("shuffle_now"), lambda: self._shuffle_now(force=False))
        self._tray_menu.addSeparator()
        self._tray_menu.addAction(tr("apply_theme"), self._show_and_apply)
        self._tray_menu.addSeparator()
        self._tray_menu.addAction(tr("import_blz_guide"), self._show_blz_guide)
        self._tray_menu.addSeparator()
        self._tray_menu.addAction("&Quit", self._quit_application)
        self.tray.setContextMenu(self._tray_menu)

        tray_available, _ = self._backend.detect_tray_support()
        self.tray_supported = tray_available
        if tray_available:
            self.tray.show()

    # -----------------------------------------------------------------------
    # Theme Loading & Selection
    # -----------------------------------------------------------------------

    def _load_themes(self) -> None:
        self._themes = scan_themes(include_custom=True)
        mode = self._settings.get("random_pool_mode", "selected")
        if mode == "all":
            checked = {theme["id"] for theme in self._themes}
        elif mode == "user_only":
            checked = {theme["id"] for theme in self._themes if theme.get("user")}
        else:
            checked = set(self._settings.get("random_included", []))
            if not checked and not self._settings.get("random_included_initialized", False):
                # First run in "selected" mode: pre-check the user themes so
                # shuffling works out of the box.  An explicitly emptied pool
                # is left alone because that sets the initialized flag.
                checked = {t["id"] for t in self._themes if t.get("user")}
                self._settings["random_included"] = sorted(checked)
                self._settings["random_included_initialized"] = True
                save_settings_file(self._settings)
        self._model.set_themes(self._themes, checked)
        self._update_random_menu()
        self._update_pin_combos()

    def _on_pool_model_changed(self, *_args: object) -> None:
        """Persist the shuffle pool when a library checkbox is toggled."""
        checked = self._model.checked_ids()
        # Checkbox edits only make sense against an explicit selection, so
        # switch away from the "all"/"user_only" presets when one is toggled.
        self._settings["random_pool_mode"] = "selected"
        self._settings["random_included"] = sorted(checked)
        self._settings["random_included_initialized"] = True
        # A changed pool invalidates the shuffle bag, otherwise stale ids can
        # keep resurfacing while newly checked themes are ignored.
        self._settings["shuffle_bag"] = []
        save_settings_file(self._settings)
        self._update_random_menu()

    def _update_random_menu(self) -> None:
        if self._random_menu_btn.menu() is None:
            self._init_random_menu()
        count = len(self._model.checked_ids())
        self._random_menu_btn.setText(f"{tr('shuffle_pool')} ({count}) ▾")

    def _apply_pool_selection(self, checked: set[str]) -> None:
        self._settings["random_pool_mode"] = "selected"
        self._settings["random_included"] = sorted(checked)
        self._settings["random_included_initialized"] = True
        self._settings["shuffle_bag"] = []
        save_settings_file(self._settings)
        self._model.set_themes(self._themes, checked)
        self._update_random_menu()

    def _select_all_user_themes(self) -> None:
        checked = {t["id"] for t in self._themes if t.get("user", False)}
        self._apply_pool_selection(checked)

    def _select_all_themes(self) -> None:
        checked = {t["id"] for t in self._themes}
        self._apply_pool_selection(checked)

    def _clear_pool(self) -> None:
        self._apply_pool_selection(set())

    def _on_filter_clicked(self, btn: QPushButton) -> None:
        for b in [self._filter_all_btn, self._filter_user_btn, self._filter_system_btn, self._filter_pool_btn]:
            b.setChecked(b == btn)
        filter_map = {
            self._filter_all_btn: "all",
            self._filter_user_btn: "user",
            self._filter_system_btn: "system",
            self._filter_pool_btn: "pool",
        }
        self._model.set_filter(filter_map[btn])

    def _on_theme_selected(self, index: QModelIndex) -> None:
        theme = self._model.theme_at(index)
        if theme:
            self._show_theme_preview(theme["path"])

    def _apply_selected_theme(self) -> None:
        indexes = self._theme_list.selectionModel().selectedIndexes()
        if indexes:
            theme = self._model.theme_at(indexes[0])
            if theme:
                self._apply_theme(theme["id"])

    # -----------------------------------------------------------------------
    # Preview
    # -----------------------------------------------------------------------

    def _current_preview(self) -> CursorPreviewWidget | None:
        current = self._tabs.currentWidget()
        if current is self._preview_widget:
            return self._detail_preview
        if current is self._library_widget:
            return self._library_preview
        return None

    def _load_current_preview(self, force: bool = False) -> None:
        theme_path = self._preview_theme_path
        if theme_path is None:
            return
        preview = self._current_preview()
        if preview is None:
            return
        inherit = bool(self._settings.get("preview_inherit_parent", True))
        size = int(self._size_slider.value())
        key = (str(theme_path.resolve()), size, inherit)
        if not force and preview._loaded_key == key and preview._tiles:
            return
        preview.inherit_enabled = inherit
        preview.load_theme(theme_path, preferred_size=size, async_decode=True)

    def _on_tab_changed(self, index: int) -> None:
        current = self._tabs.widget(index)
        if current is not self._library_widget:
            self._library_preview.cancel()
        if current is not self._preview_widget:
            self._detail_preview.cancel()
        self._load_current_preview()

    def _show_theme_preview(self, theme_path: Path) -> None:
        theme_path = Path(theme_path)
        if not load_theme_info(theme_path):
            return
        self._preview_theme_path = theme_path
        self._load_current_preview(force=True)

    def _on_preview_tile_clicked(self, role: str) -> None:
        index = self._target_role_combo.findData(role)
        if index >= 0:
            self._target_role_combo.setCurrentIndex(index)
        self._tabs.setCurrentWidget(self._preview_widget)

    def _on_mapping_changed(self, _index: int = 0) -> None:
        target = self._target_role_combo.currentData()
        if not target:
            return
        mappings = dict(self._settings.get("cursor_mappings", {}) or {})
        if self.sender() is self._target_role_combo:
            mapped_source = mappings.get(target, target)
            self._source_role_combo.blockSignals(True)
            try:
                idx = self._source_role_combo.findData(mapped_source)
                if idx >= 0:
                    self._source_role_combo.setCurrentIndex(idx)
            finally:
                self._source_role_combo.blockSignals(False)
            return

        source = self._source_role_combo.currentData()
        if not source or source == target:
            mappings.pop(target, None)
        else:
            mappings[target] = source
        self._settings["cursor_mappings"] = mappings
        save_settings_file(self._settings)

    def _reset_single_mapping(self) -> None:
        target = self._target_role_combo.currentData()
        if not target:
            return
        mappings = dict(self._settings.get("cursor_mappings", {}) or {})
        mappings.pop(target, None)
        self._settings["cursor_mappings"] = mappings
        save_settings_file(self._settings)
        self._source_role_combo.blockSignals(True)
        try:
            idx = self._source_role_combo.findData(target)
            if idx >= 0:
                self._source_role_combo.setCurrentIndex(idx)
        finally:
            self._source_role_combo.blockSignals(False)
        self._toast_manager.show_toast(tr("default_btn"), "info")

    def _restore_all_mappings(self) -> None:
        self._settings["cursor_mappings"] = {}
        save_settings_file(self._settings)
        target = self._target_role_combo.currentData()
        if target:
            self._source_role_combo.blockSignals(True)
            try:
                idx = self._source_role_combo.findData(target)
                if idx >= 0:
                    self._source_role_combo.setCurrentIndex(idx)
            finally:
                self._source_role_combo.blockSignals(False)
        self._toast_manager.show_toast(tr("restore_originals"), "info")

    # -----------------------------------------------------------------------
    # Size
    # -----------------------------------------------------------------------

    def _on_size_changed(self, value: int) -> None:
        self._size_label.setText(str(value))
        if self._instant_apply_cb.isChecked():
            self._set_size(value)
        else:
            self._settings["size"] = value
            save_settings_file(self._settings)

    def _set_size(self, size: int) -> bool:
        size = max(16, min(64, int(size)))
        active = self._settings.get("active_theme", "")
        if active:
            ok, errors = self._backend.apply_theme(active, size)
            if not ok:
                self._toast_manager.show_toast(tr("theme_apply_failed") + ": " + "; ".join(errors), "error")
                return False
        self._settings["size"] = size
        save_settings_file(self._settings)
        return True

    # -----------------------------------------------------------------------
    # Shuffle
    # -----------------------------------------------------------------------

    def _shuffle_now(self, force: bool = False, trigger: str | None = None) -> bool:
        trigger = "force" if force else (trigger or "manual")
        plan = plan_shuffle(self._themes, self._settings, trigger=trigger)
        self._settings["shuffle_bag"] = plan["shuffle_bag"]
        self._settings["role_bags"] = plan["role_bags"]
        self._settings["shuffle_click_counter"] = plan["click_counter"]

        if not plan["triggered"] or not plan.get("choice"):
            if plan["reason"] == "counted":
                self._toast_manager.show_toast(
                    tr("shuffle_counted", count=plan["click_counter"], needed=plan["clicks_needed"]),
                    "info",
                )
            elif plan["reason"] == "cooldown":
                self._toast_manager.show_toast(tr("conflict_too_frequent"), "warning")
            elif plan["reason"] == "empty_pool":
                self._toast_manager.show_toast(tr("no_themes_pool"), "warning")
            save_settings_file(self._settings)
            return False

        choice = plan["choice"]
        assignments = plan.get("role_assignments")
        applied_id = choice["id"]
        if assignments:
            try:
                theme_paths = {theme["id"]: Path(theme["path"]) for theme in self._themes}
                applied_id, _path = generate_mixed_cursor_theme(
                    theme_paths, assignments, get_user_theme_dirs()[0]
                )
            except (OSError, ValueError) as exc:
                self._toast_manager.show_toast(tr("theme_apply_failed") + f": {exc}", "error")
                save_settings_file(self._settings)
                return False

        ok, errors = self._backend.apply_theme(applied_id, int(self._settings.get("size", 24)))
        if not ok:
            self._toast_manager.show_toast(tr("theme_apply_failed") + ": " + "; ".join(errors), "error")
            save_settings_file(self._settings)
            return False

        self._settings["active_theme"] = applied_id
        self._settings["active_role_assignments"] = assignments or {}
        self._settings["per_role_last_assignments"] = assignments or {}
        self._settings["last_random_at"] = time.time()
        self._settings["last_shuffle_theme_id"] = choice["id"]
        record_shuffle_outcome(self._settings, choice["id"])
        save_settings_file(self._settings)
        self._toast_manager.show_toast(tr("shuffle_triggered"), "success")
        self._update_ui_from_settings()
        self._load_themes()
        if trigger == "manual" and self._settings.get("reset_timer_on_manual", True):
            self._start_shuffle_timer()
        return True

    def _apply_theme(self, theme_id: str) -> bool:
        size = int(self._settings.get("size", 24))
        ok, errors = self._backend.apply_theme(theme_id, size)
        if ok:
            self._settings["active_theme"] = theme_id
            self._settings["active_role_assignments"] = {}
            save_settings_file(self._settings)
            self._toast_manager.show_toast(tr("theme_applied"), "success")
        else:
            self._toast_manager.show_toast(tr("theme_apply_failed") + ": " + "; ".join(errors), "error")
        self._update_ui_from_settings()
        return ok

    def _apply_theme_by_id(self, theme_id: str) -> bool:
        return self._apply_theme(theme_id)

    def _apply_settings_to_ui(self) -> None:
        self._size_slider.blockSignals(True)
        self._size_slider.setValue(int(self._settings.get("size", 24)))
        self._size_slider.blockSignals(False)
        self._size_label.setText(str(self._settings.get("size", 24)))
        self._instant_apply_cb.setChecked(self._settings.get("instant_size_apply", True))
        triggers = set(sanitize_triggers(self._settings.get("shuffle_triggers")))
        for trigger_id, data in self._trigger_widgets.items():
            group = data["group"]
            group.blockSignals(True)
            group.setChecked(trigger_id in triggers)
            group.blockSignals(False)
            for key, widget in data["widgets"].items():
                value = self._settings.get(key, "")
                widget.blockSignals(True)
                if isinstance(widget, QSpinBox):
                    widget.setValue(int(value or 0))
                elif isinstance(widget, QCheckBox):
                    widget.setChecked(bool(value))
                elif isinstance(widget, QLineEdit):
                    widget.setText(str(value))
                widget.blockSignals(False)
        self._shortcut_edit.setText(str(self._settings.get("hotkey", "")))
        self._update_conflicts()
        self._update_pin_combos()

    def _update_ui_from_settings(self) -> None:
        self._size_label.setText(str(self._settings.get("size", 24)))
        # Update trigger checkboxes without re-firing toggle handlers
        triggers = sanitize_triggers(self._settings.get("shuffle_triggers"))
        for tid, data in self._trigger_widgets.items():
            group = data["group"]
            group.blockSignals(True)
            try:
                group.setChecked(tid in triggers)
            finally:
                group.blockSignals(False)
        # Update pinned roles
        self._update_pin_combos()

    def _set_triggers(self, triggers: list[str]) -> None:
        wanted = sanitize_triggers([t.strip() for t in triggers if t and t.strip()])
        self._settings["shuffle_triggers"] = wanted
        self._settings["random_enabled"] = "timer" in wanted
        self._settings["random_on_start"] = "startup" in wanted
        save_settings_file(self._settings)
        self._update_ui_from_settings()
        self._update_conflicts()

    def _set_legacy_mode(self, mode_id: str) -> None:
        mapped = LEGACY_MODE_TO_TRIGGERS.get(mode_id.strip())
        if mapped is None:
            return
        self._settings["shuffle_triggers"] = list(mapped)
        self._settings["random_enabled"] = "timer" in mapped
        self._settings["shuffle_click_counter"] = 0
        self._settings["shuffle_bag"] = []
        save_settings_file(self._settings)
        self._update_ui_from_settings()
        self._update_conflicts()

    # -----------------------------------------------------------------------
    # Automation Tab Handlers
    # -----------------------------------------------------------------------

    def _on_trigger_toggled(self, trigger_id: str, checked: bool) -> None:
        triggers = list(sanitize_triggers(self._settings.get("shuffle_triggers")))
        if checked and trigger_id not in triggers:
            triggers.append(trigger_id)
        elif not checked and trigger_id in triggers:
            triggers.remove(trigger_id)
        self._settings["shuffle_triggers"] = [t for t in TRIGGER_IDS if t in set(triggers)]
        self._settings["random_enabled"] = "timer" in self._settings["shuffle_triggers"]
        self._settings["random_on_start"] = "startup" in self._settings["shuffle_triggers"]
        save_settings_file(self._settings)
        self._start_background_tasks()
        self._update_conflicts()

    def _on_setting_changed(self, key: str, value: Any) -> None:
        self._settings[key] = value
        save_settings_file(self._settings)
        self._update_conflicts()
        if key in {"interval_minutes", "schedule_times", "idle_minutes", "startup_delay_seconds"}:
            self._start_background_tasks()

    def _update_conflicts(self) -> None:
        conflicts = detect_conflicts(self._settings)
        if conflicts:
            msgs = [tr(c["key"]) for c in conflicts]
            self._conflicts_label.setText("\n".join(["⚠ " + m for m in msgs]))
            self._conflicts_label.show()
        else:
            self._conflicts_label.hide()

    def _update_pin_combos(self) -> None:
        # Populate combo boxes with available themes without firing _on_pin_changed
        theme_names = [""] + [t["id"] for t in self._themes]
        pinned = sanitize_pinned_roles(self._settings.get("pinned_roles"))
        for role, combo in self._pin_combos.items():
            combo.blockSignals(True)
            try:
                combo.clear()
                combo.addItem(tr("not_pinned"), "")
                for tid in theme_names[1:]:
                    combo.addItem(tid, tid)
                idx = combo.findData(pinned.get(role, ""))
                if idx >= 0:
                    combo.setCurrentIndex(idx)
            finally:
                combo.blockSignals(False)

    def _on_pin_changed(self, role: str, index: int) -> None:
        combo = self._pin_combos[role]
        theme_id = combo.currentData()
        pinned = dict(sanitize_pinned_roles(self._settings.get("pinned_roles")))
        if theme_id:
            pinned[role] = theme_id
        elif role in pinned:
            del pinned[role]
        self._settings["pinned_roles"] = pinned
        save_settings_file(self._settings)
        self._update_conflicts()

    def _base_theme_for_mapping(self) -> dict | None:
        base_id = self._settings.get("custom_cursor_base_id") or self._settings.get("active_theme", "")
        theme = next((item for item in self._themes if item["id"] == base_id), None)
        if theme is None and base_id.startswith("CursorShuffle-"):
            active = next((item for item in self._themes if item["id"] == base_id), None)
            if active:
                inherited = load_theme_info(Path(active["path"])) or {}
                parent_id = inherited.get("inherits", "").split(",")[0].strip()
                theme = next((item for item in self._themes if item["id"] == parent_id), None)
                if theme:
                    self._settings["custom_cursor_base_id"] = parent_id
        return theme

    def _rebuild_mapped_theme(self) -> None:
        base = self._base_theme_for_mapping()
        if base is None:
            self._toast_manager.show_toast(tr("select_base_theme"), "warning")
            return
        base_id = base["id"]
        self._settings["custom_cursor_base_id"] = base_id
        mappings = dict(self._settings.get("cursor_mappings", {}) or {})
        try:
            if mappings:
                custom_path = apply_cursor_mapping(base_id, mappings, Path(base["path"]))
                theme_id = custom_path.name
            else:
                theme_id = base_id
            save_settings_file(self._settings)
            self._load_themes()
            self._apply_theme(theme_id)
            self._show_theme_preview(Path(custom_path) if mappings else Path(base["path"]))
        except (OSError, ValueError) as exc:
            self._toast_manager.show_toast(tr("theme_apply_failed") + f": {exc}", "error")

    def _on_mapping_changed(self, *_args: object) -> None:
        target = self._target_role_combo.currentData()
        source = self._source_role_combo.currentData()
        if not target or not source:
            return
        mappings = dict(self._settings.get("cursor_mappings", {}) or {})
        if target == source:
            mappings.pop(target, None)
        else:
            mappings[target] = source
        self._settings["cursor_mappings"] = mappings
        self._rebuild_mapped_theme()

    def _reset_single_mapping(self) -> None:
        target = self._target_role_combo.currentData()
        mappings = dict(self._settings.get("cursor_mappings", {}) or {})
        mappings.pop(target, None)
        self._settings["cursor_mappings"] = mappings
        self._rebuild_mapped_theme()

    def _restore_all_mappings(self) -> None:
        self._settings["cursor_mappings"] = {}
        self._settings["active_role_assignments"] = {}
        base = self._base_theme_for_mapping()
        self._settings["custom_cursor_base_id"] = ""
        if base is not None:
            self._apply_theme(base["id"])
            self._show_theme_preview(Path(base["path"]))
        save_settings_file(self._settings)

    # -----------------------------------------------------------------------
    # Shortcut / Autostart / Tray
    # -----------------------------------------------------------------------

    def _capture_shortcut(self) -> None:
        shortcut, ok = QInputDialog.getText(self, "Set Shortcut", "Enter shortcut (e.g., Ctrl+Alt+R):")
        if ok and shortcut:
            previous = self._settings.get("hotkey", "")
            self._shortcut_edit.setText(shortcut)
            if sys.platform == "win32":
                self._backend._hotkey_hwnd = int(self.winId())
            success, msg = self._backend.set_global_shortcut(shortcut)
            if success:
                self._settings["hotkey"] = shortcut
                self._toast_manager.show_toast(tr("shortcut_set"), "success")
            else:
                self._settings["hotkey"] = previous
                self._shortcut_edit.setText(str(previous))
                self._toast_manager.show_toast(msg, "error")
            save_settings_file(self._settings)

    def _remove_shortcut(self) -> None:
        self._shortcut_edit.clear()
        self._settings["hotkey"] = ""
        ok, msg = self._backend.remove_global_shortcut()
        if ok:
            self._toast_manager.show_toast(tr("shortcut_removed"), "success")
        else:
            self._toast_manager.show_toast(msg, "error")
        save_settings_file(self._settings)

    def _on_autostart_toggled(self, checked: bool) -> None:
        ok, msg = self._backend.set_autostart_enabled(checked)
        if ok:
            self._toast_manager.show_toast(tr("autostart_enabled") if checked else tr("autostart_disabled"), "success")
        else:
            self._toast_manager.show_toast(msg, "error")
            self._autostart_cb.setChecked(not checked)

    def _on_tray_toggled(self, checked: bool) -> None:
        self._settings["close_behavior"] = "tray" if checked else "auto"
        save_settings_file(self._settings)

    # -----------------------------------------------------------------------
    # Import / Backup
    # -----------------------------------------------------------------------

    def _import_xcursor_theme(self) -> None:
        file, _ = QFileDialog.getOpenFileName(self, tr("import_xcursor"), "", "Archives (*.zip *.tar *.tar.gz *.tgz)")
        if file:
            self._extract_and_import_theme(Path(file))

    def _import_windows_cursor(self) -> None:
        file, _ = QFileDialog.getOpenFileName(self, tr("import_windows"), "", "ZIP (*.zip)")
        if file:
            self._import_windows_cursor_zip(Path(file))

    def _import_windows_cursor_folder(self) -> None:
        folder = QFileDialog.getExistingDirectory(self, tr("import_windows_folder"))
        if folder:
            self._import_windows_cursor_zip(Path(folder))

    def _extract_and_import_theme(self, archive_path: Path) -> None:
        target_root = get_user_theme_dirs()[0]
        try:
            target_root.mkdir(parents=True, exist_ok=True)
            with tempfile.TemporaryDirectory(prefix="cursor-shuffle-import-") as tmp:
                extracted = extract_themes_safely(Path(archive_path), Path(tmp))
                if not extracted:
                    raise ValueError(tr("no_index_theme"))
                # Validate every theme before installing any of them.
                for theme_dir in extracted:
                    if theme_dir.is_symlink() or not load_theme_info(theme_dir):
                        raise ValueError(f"Invalid cursor theme: {theme_dir.name}")
                installed: list[str] = []
                for source in extracted:
                    base = source.name
                    target = target_root / base
                    suffix = 2
                    while target.exists() or target.is_symlink():
                        target = target_root / f"{base}-{suffix}"
                        suffix += 1
                    shutil.move(str(source), str(target))
                    installed.append(target.name)
            self._load_themes()
            self._toast_manager.show_toast(
                tr("import_success") + ": " + ", ".join(installed), "success"
            )
        except Exception as exc:
            self._toast_manager.show_toast(tr("import_failed") + f": {exc}", "error")

    def _import_windows_cursor_zip(self, source: Path) -> None:
        progress = QProgressDialog(tr("import_progress"), tr("cancel"), 0, 100, self)
        progress.setWindowModality(Qt.WindowModality.WindowModal)
        progress.setAutoClose(False)
        progress.setAutoReset(False)

        def progress_cb(pct: int, msg: str) -> None:
            progress.setValue(pct)
            progress.setLabelText(msg)
            QCoreApplication.processEvents()
            if progress.wasCanceled():
                raise WindowsImportCancelled()

        try:
            theme_dir = get_user_theme_dirs()[0]
            try:
                result = build_windows_theme(source, theme_dir, progress=progress_cb)
            except Win2xcurNotFoundError:
                if sys.platform == "win32":
                    raise
                dialog = Win2xcurSetupDialog(self, self._translator)
                if dialog.exec() != QDialog.DialogCode.Accepted or dialog.win2xcur_path is None:
                    return
                result = build_windows_theme(
                    source, theme_dir, progress=progress_cb,
                    win2xcur_path=dialog.win2xcur_path,
                )
            self._toast_manager.show_toast(tr("import_success") + f": {result.display_name}", "success")
            self._load_themes()
        except WindowsImportCancelled:
            self._toast_manager.show_toast(tr("import_cancelled"), "warning")
        except Exception as e:
            self._toast_manager.show_toast(tr("import_failed") + f": {e}", "error")
        finally:
            progress.close()

    def _create_backup(self) -> None:
        file, _ = QFileDialog.getSaveFileName(self, tr("create_backup"), f"cursor-shuffle-backup-{time.strftime('%Y%m%d')}.zip", "ZIP (*.zip)")
        if file:
            progress = QProgressDialog(tr("import_progress"), tr("cancel"), 0, 0, self)
            progress.setWindowModality(Qt.WindowModality.WindowModal)
            ok, msg = create_backup_zip(Path(file))
            progress.close()
            if ok:
                self._toast_manager.show_toast(tr("backup_created") + f": {msg}", "success")
            else:
                self._toast_manager.show_toast(tr("backup_failed") + f": {msg}", "error")

    def _restore_backup(self) -> None:
        file, _ = QFileDialog.getOpenFileName(self, tr("restore_backup"), "", "ZIP (*.zip)")
        if file:
            progress = QProgressDialog(tr("import_progress"), tr("cancel"), 0, 0, self)
            progress.setWindowModality(Qt.WindowModality.WindowModal)
            ok, msg = restore_from_backup(Path(file))
            progress.close()
            if ok:
                self._settings = load_settings_file()
                self._toast_manager.show_toast(tr("backup_restored") + f": {msg}", "success")
                self._load_themes()
                self._apply_settings_to_ui()
                self._start_background_tasks()
            else:
                self._toast_manager.show_toast(tr("backup_failed") + f": {msg}", "error")

    def _show_blz_guide(self) -> None:
        if self._blz_guide_dialog is not None:
            self._blz_guide_dialog.show()
            self._blz_guide_dialog.raise_()
            self._blz_guide_dialog.activateWindow()
            return

        dialog = BlzGuideDialog(self, i18n=self._translator)
        self._blz_guide_dialog = dialog

        def mark_seen(_result: int) -> None:
            if not self._settings.get("blz_guide_seen", False):
                self._settings["blz_guide_seen"] = True
                save_settings_file(self._settings)
            self._blz_guide_dialog = None

        dialog.finished.connect(mark_seen)
        dialog.show()

    def _maybe_show_blz_guide_first_run(self) -> None:
        if not self._settings.get("blz_guide_seen", False):
            self._show_blz_guide()

    def _show_about(self) -> None:
        tag = f"v{APP_VERSION}"
        QMessageBox.about(
            self,
            "About Cursor Shuffle",
            f"<b>{APP_NAME} {tag}</b><br>"
            "Shuffle, preview, and import cursor themes on Linux and Windows.<br>"
            f"<a href='https://github.com/tx207/cursor-shuffle/releases/tag/{tag}'>Release {tag}</a> | "
            "<a href='https://github.com/tx207/cursor-shuffle'>GitHub</a> | "
            "GPL-3.0-only",
        )

    def _show_and_apply(self) -> None:
        self.showNormal()
        self.raise_()
        self.activateWindow()

    def _on_tray_activated(self, reason: QSystemTrayIcon.ActivationReason) -> None:
        if reason in (
            QSystemTrayIcon.ActivationReason.Trigger,
            QSystemTrayIcon.ActivationReason.DoubleClick,
        ):
            self._show_and_apply()

    # -----------------------------------------------------------------------
    # Background Tasks
    # -----------------------------------------------------------------------

    def _start_shuffle_timer(self) -> None:
        if self._shuffle_timer is not None:
            self._shuffle_timer.stop()
            self._shuffle_timer.deleteLater()
            self._shuffle_timer = None
        if "timer" not in sanitize_triggers(self._settings.get("shuffle_triggers")):
            return
        interval = max(1, int(self._settings.get("interval_minutes", 30))) * 60 * 1000
        self._shuffle_timer = QTimer(self)
        self._shuffle_timer.setInterval(interval)
        self._shuffle_timer.timeout.connect(lambda: self._shuffle_now(trigger="timer"))
        self._shuffle_timer.start()

    def _start_background_tasks(self, include_startup: bool = False) -> None:
        self._start_shuffle_timer()
        for attribute in ("_idle_timer", "_schedule_timer"):
            timer = getattr(self, attribute)
            if timer is not None:
                timer.stop()
                timer.deleteLater()
                setattr(self, attribute, None)
        self._idle_triggered = False
        triggers = sanitize_triggers(self._settings.get("shuffle_triggers"))

        if "idle" in triggers:
            if idle_supported():
                self._idle_timer = QTimer(self)
                self._idle_timer.setInterval(5000)
                self._idle_timer.timeout.connect(self._check_idle)
                self._idle_timer.start()
                self._check_idle()
            else:
                self._toast_manager.show_toast(
                    tr("idle_unavailable"), "warning"
                )

        if "schedule" in triggers:
            self._schedule_timer = QTimer(self)
            self._schedule_timer.setInterval(1000)
            self._schedule_timer.timeout.connect(self._check_schedule)
            self._schedule_timer.start()
            QTimer.singleShot(0, self._check_schedule)

        if include_startup and "startup" in triggers:
            delay = max(0, int(self._settings.get("startup_delay_seconds", 1))) * 1000
            QTimer.singleShot(delay, lambda: self._shuffle_now(trigger="startup"))

    def _check_schedule(self) -> None:
        if "schedule" not in sanitize_triggers(self._settings.get("shuffle_triggers")):
            return
        current_minute = time.strftime("%H:%M")
        configured = {f"{hour:02d}:{minute:02d}" for hour, minute in parse_schedule_times(self._settings.get("schedule_times"))}
        fire_key = time.strftime("%Y-%m-%d ") + current_minute
        if current_minute not in configured or self._settings.get("last_schedule_fired") == fire_key:
            return
        # Record the wall-clock slot before applying so a slow backend or a
        # cooldown cannot fire the same schedule repeatedly within one minute.
        self._settings["last_schedule_fired"] = fire_key
        save_settings_file(self._settings)
        self._shuffle_now(trigger="schedule")

    def _check_idle(self) -> None:
        idle = idle_seconds()
        if idle is None:
            return
        threshold = max(1, int(self._settings.get("idle_minutes", 5))) * 60
        if idle < threshold:
            self._idle_triggered = False
            return
        if self._idle_triggered:
            return
        self._idle_triggered = True
        self._shuffle_now(trigger="idle")

    def _register_saved_shortcut(self) -> None:
        shortcut = str(self._settings.get("hotkey", "")).strip()
        if not shortcut:
            return
        if sys.platform == "win32":
            self._backend._hotkey_hwnd = int(self.winId())
        _ok, message = self._backend.set_global_shortcut(shortcut)
        self._shortcut_edit.setText(shortcut)
        if message and not _ok:
            self._toast_manager.show_toast(message, "warning")

    def _quit_application(self) -> None:
        self._closing = True
        for timer in (self._shuffle_timer, self._idle_timer, self._schedule_timer):
            if timer is not None:
                timer.stop()
        self._backend.remove_global_shortcut()
        save_settings_file(self._settings)
        self._library_preview.close()
        self._detail_preview.close()
        if hasattr(self, "tray"):
            self.tray.hide()
        QCoreApplication.quit()

    def nativeEvent(self, eventType: Any, message: Any) -> tuple[bool, int]:
        if sys.platform == "win32" and message:
            try:
                import ctypes
                import ctypes.wintypes

                msg = ctypes.wintypes.MSG.from_address(int(message))
                if msg.message == 0x0312 and int(msg.wParam) == self._backend._hotkey_id:
                    QTimer.singleShot(0, lambda: self._shuffle_now(force=True))
                    return True, 0
            except (AttributeError, TypeError, ValueError, OSError):
                pass
        return super().nativeEvent(eventType, message)

    # -----------------------------------------------------------------------
    # Window Events
    # -----------------------------------------------------------------------

    def showEvent(self, event: QEvent) -> None:
        super().showEvent(event)
        self._load_current_preview()

    def hideEvent(self, event: QEvent) -> None:
        for preview in (
            getattr(self, "_library_preview", None),
            getattr(self, "_detail_preview", None),
        ):
            if preview is not None:
                preview.cancel()
        super().hideEvent(event)

    def closeEvent(self, event: Any) -> None:
        if self._closing:
            event.accept()
            return
        behavior = self._settings.get("close_behavior", "auto")
        if behavior == "quit" or (behavior == "auto" and not self.tray_supported):
            event.accept()
        elif behavior == "tray" or (behavior == "auto" and self.tray_supported):
            event.ignore()
            self.hide()
        elif behavior == "minimize":
            event.ignore()
            self.showMinimized()
        else:
            event.accept()


# ---------------------------------------------------------------------------
# Theme Item Delegate (for checkboxes in list)
# ---------------------------------------------------------------------------

class ThemeItemDelegate(QStyledItemDelegate):
    def __init__(self, parent: QObject | None = None) -> None:
        super().__init__(parent)

    def paint(self, painter: QPainter, option: Any, index: QModelIndex) -> None:
        super().paint(painter, option, index)

    def editorEvent(self, event: Any, model: Any, option: Any, index: QModelIndex) -> bool:
        return super().editorEvent(event, model, option, index)
