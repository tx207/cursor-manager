from __future__ import annotations

import os
import shutil
import subprocess
import time
from pathlib import Path

from PySide6.QtCore import (
    QEvent,
    QObject,
    QPoint,
    QRect,
    QRunnable,
    QSize,
    QThread,
    QThreadPool,
    Qt,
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
    QFontMetrics,
    QIcon,
    QImage,
    QKeySequence,
    QPainter,
    QPen,
    QPixmap,
    QShortcut,
)
from PySide6.QtNetwork import QLocalServer
from PySide6.QtWidgets import (
    QApplication,
    QButtonGroup,
    QCheckBox,
    QComboBox,
    QDialog,
    QFileDialog,
    QFormLayout,
    QFrame,
    QGridLayout,
    QHBoxLayout,
    QInputDialog,
    QLabel,
    QLineEdit,
    QListWidget,
    QListWidgetItem,
    QMainWindow,
    QMenu,
    QMessageBox,
    QPlainTextEdit,
    QProgressDialog,
    QPushButton,
    QScrollArea,
    QSlider,
    QSpinBox,
    QStackedWidget,
    QStyle,
    QStyledItemDelegate,
    QStyleOptionButton,
    QStyleOptionViewItem,
    QSystemTrayIcon,
    QVBoxLayout,
    QWidget,
)

from . import APP_ID, APP_NAME, APP_VERSION
from .archive_safe import export_theme_zip, extract_themes_safely, validate_internal_symlinks
from .backup import create_backup, inspect_backup, restore_backup
from .distro_info import distro_label, distro_setup_key
from .i18n import Translator, set_default_language
from .platform_backend import (
    GlobalMouseClickListener,
    IPC_SERVER_NAME,
    apply_theme,
    build_cli_command,
    can_listen_global_mouse_clicks,
    detect_gnome_tray_support,
    is_autostart_enabled,
    is_desktop_launcher_installed,
    is_flatpak_cursor_override_enabled,
    is_flatpak_override_supported,
    is_gnome_shortcut_registered,
    register_gnome_custom_shortcut,
    session_display_info,
    set_autostart_enabled,
    set_desktop_launcher_installed,
    set_flatpak_cursor_override,
    unregister_gnome_custom_shortcut,
    update_ini_section,
)
from .cursor_customization import generate_custom_cursor_theme, generate_mixed_cursor_theme
from .randomizer import (
    CANONICAL_ROLES,
    CONFIG_DIR,
    CONFIG_FILE,
    LEGACY_MODE_TO_TRIGGERS,
    TRIGGER_IDS,
    detect_conflicts,
    get_shuffle_pool,
    idle_seconds,
    idle_supported,
    load_settings_file,
    parse_schedule_times,
    plan_shuffle,
    record_shuffle_outcome,
    sanitize_pinned_roles,
    sanitize_triggers,
    save_settings_file,
)
from .windows_cursor import (
    WIN2XCUR_DISTRO_IDS,
    WIN2XCUR_SETUP_COMMANDS,
    WindowsImportCancelled,
    build_windows_theme,
    find_win2xcur,
    win2xcur_search_paths,
)
from .xcursor import (
    IS_FLATPAK,
    USER_THEMES,
    get_cached_xcursor_images,
    get_thumbnail_if_cached,
    prime_thumbnail_cache,
    get_system_theme_dirs,
    get_user_theme_dirs,
    parse_xcursor,
    resolve_theme_inheritance_chain,
    scan_themes,
)

CURSOR_FRIENDLY_NAMES: dict[str, str] = {
    "left_ptr": "Default",
    "default": "Default",
    "hand2": "Pointer",
    "hand1": "Pointer",
    "pointer": "Pointer",
    "question_arrow": "Help",
    "help": "Help",
    "watch": "Working",
    "left_ptr_watch": "Working",
    "progress": "Working",
    "wait": "Busy",
    "xterm": "Text Select",
    "text": "Text Select",
    "cross": "Precision",
    "crosshair": "Precision",
    "pencil": "Handwriting",
    "not-allowed": "Unavailable",
    "crossed_circle": "Unavailable",
    "sb_v_double_arrow": "Vertical Resize",
    "ns-resize": "Vertical Resize",
    "sb_h_double_arrow": "Horizontal Resize",
    "ew-resize": "Horizontal Resize",
    "fd_double_arrow": "Diagonal 1",
    "nesw-resize": "Diagonal 1",
    "bd_double_arrow": "Diagonal 2",
    "nwse-resize": "Diagonal 2",
    "fleur": "Move",
    "move": "Move",
    "all-scroll": "Move",
    "grab": "Grab",
    "grabbing": "Grabbing",
    "dnd-move": "Grabbing",
    "copy": "Copy",
    "link": "Link",
    "alias": "Link",
}

CURSOR_SHUFFLE_STYLESHEET = """
QMainWindow, QWidget {
    background-color: #16181d;
    color: #eef0f4;
    font-family: "Cantarell", "Noto Sans", "Inter", system-ui, sans-serif;
    font-size: 13px;
}
QScrollArea {
    background-color: transparent;
    border: none;
}
QScrollArea > QWidget > QWidget {
    background-color: transparent;
}
QFrame#headerBar {
    background-color: #1b1e24;
    border-bottom: 1px solid #2a2f3a;
}
QLabel#appTitle {
    font-size: 15px;
    font-weight: 700;
    color: #f8fafc;
}
QLabel#versionPill {
    background-color: #232730;
    border: 1px solid #323846;
    border-radius: 6px;
    padding: 2px 8px;
    color: #9ca3af;
    font-size: 11px;
    font-weight: 600;
}
QFrame#viewSwitcher, QFrame#segmentedControl {
    background-color: #131519;
    border: 1px solid #2c313c;
    border-radius: 9px;
    padding: 2px;
}
QPushButton#viewTabBtn {
    background-color: transparent;
    border: none;
    border-radius: 7px;
    padding: 6px 16px;
    color: #9ca3af;
    font-weight: 600;
    font-size: 13px;
}
QPushButton#viewTabBtn:hover {
    color: #f3f4f6;
    background-color: #20242c;
}
QPushButton#viewTabBtn:checked {
    background-color: #26384f;
    border: 1px solid #3b6ea5;
    color: #f0f6fc;
}
QPushButton#segBtn {
    background-color: transparent;
    border: none;
    border-radius: 6px;
    padding: 3px 10px;
    color: #8b94a5;
    font-size: 11px;
    font-weight: 600;
}
QPushButton#segBtn:hover {
    color: #e5e7eb;
}
QPushButton#segBtn:checked {
    background-color: #272c36;
    border: 1px solid #3c4454;
    color: #f3f4f6;
}
QLabel#activeBadge {
    background-color: #1c2838;
    border: 1px solid #335c8a;
    border-radius: 8px;
    padding: 5px 12px;
    color: #cbdcf0;
    font-size: 12px;
    font-weight: 600;
}
QLabel#sectionTitle {
    font-size: 13px;
    font-weight: 700;
    color: #eef0f4;
}
QLabel#mutedText {
    font-size: 12px;
    color: #8b94a5;
    font-weight: 400;
}
QLabel#animatedBadge {
    background-color: #272219;
    border: 1px solid #594827;
    border-radius: 6px;
    padding: 2px 8px;
    color: #d8b46c;
    font-size: 11px;
    font-weight: 600;
}
QFrame#sidebarPanel {
    background-color: #191c22;
    border-right: 1px solid #2a2f3a;
}
QFrame#card {
    background-color: #1d2026;
    border: 1px solid #2c313c;
    border-radius: 10px;
}
QFrame#previewWell {
    background-color: #16181d;
    border: 1px solid #282d37;
    border-radius: 8px;
}
QLineEdit, QComboBox, QSpinBox {
    background-color: #232730;
    border: 1px solid #353b48;
    border-radius: 8px;
    padding: 6px 10px;
    color: #f3f4f6;
    selection-background-color: #3584e4;
}
QLineEdit:focus, QComboBox:focus, QSpinBox:focus {
    border: 1px solid #4c8ed9;
    background-color: #272c36;
}
QComboBox::drop-down {
    border: none;
    width: 22px;
}
QComboBox QAbstractItemView, QMenu {
    background-color: #20242c;
    border: 1px solid #363d4b;
    border-radius: 8px;
    padding: 4px;
    color: #eef0f4;
    selection-background-color: #284263;
    selection-color: #ffffff;
}
QMenu::item {
    padding: 6px 14px;
    border-radius: 6px;
}
QMenu::item:selected {
    background-color: #284263;
}
QListWidget {
    background-color: transparent;
    border: none;
    outline: none;
}
QListWidget::indicator {
    width: 16px;
    height: 16px;
    border-radius: 4px;
    border: 1px solid #525b6c;
    background-color: #16181d;
}
QListWidget::indicator:hover {
    border-color: #7c879c;
}
QListWidget::indicator:checked {
    background-color: #3584e4;
    border-color: #4c8ed9;
}
QPushButton {
    background-color: #242832;
    border: 1px solid #363d4b;
    border-radius: 8px;
    padding: 6px 13px;
    color: #e5e7eb;
    font-weight: 600;
}
QPushButton:hover {
    background-color: #2c313d;
    border-color: #4a5366;
}
QPushButton:pressed {
    background-color: #1e222a;
}
QPushButton:disabled {
    background-color: #1b1e24;
    border-color: #262a33;
    color: #5c6473;
}
QPushButton#primaryBtn {
    background-color: #3584e4;
    border: 1px solid #4a93eb;
    color: #ffffff;
    font-weight: 700;
}
QPushButton#primaryBtn:hover {
    background-color: #418ee9;
}
QPushButton#primaryBtn:pressed {
    background-color: #266ec7;
}
QPushButton#accentGhostBtn {
    background-color: #1e2c3e;
    border: 1px solid #355f8f;
    color: #d6e6f8;
    font-weight: 600;
}
QPushButton#accentGhostBtn:hover {
    background-color: #25384f;
    border-color: #4a82bf;
    color: #ffffff;
}
QPushButton#presetBtn {
    background-color: #222630;
    border: 1px solid #323846;
    border-radius: 7px;
    padding: 5px 11px;
    color: #b0b8c5;
    font-size: 12px;
    font-weight: 600;
}
QPushButton#presetBtn:hover {
    background-color: #2a2f3b;
    color: #f3f4f6;
}
QPushButton#presetBtn:checked {
    background-color: #1e2e42;
    border: 1px solid #3b6ea5;
    color: #dcebfa;
}
QPushButton#dangerBtn {
    background-color: #242024;
    color: #e28a90;
    border: 1px solid #4d3034;
}
QPushButton#dangerBtn:hover {
    border-color: #9e3b42;
    color: #ffffff;
    background-color: #6e272c;
}
QPushButton#dangerBtn:disabled {
    color: #5c6473;
    border-color: #262a33;
    background-color: #1b1e24;
}
QCheckBox {
    spacing: 8px;
    color: #d8dde6;
    background-color: transparent;
}
QCheckBox::indicator {
    width: 16px;
    height: 16px;
    border-radius: 4px;
    border: 1px solid #525b6c;
    background-color: #16181d;
}
QCheckBox::indicator:checked {
    background-color: #3584e4;
    border-color: #4c8ed9;
}
QCheckBox::indicator:disabled {
    background-color: #1b1e24;
    border-color: #2a2f3a;
}
QSlider::groove:horizontal {
    height: 5px;
    background: #2c313c;
    border-radius: 2px;
}
QSlider::sub-page:horizontal {
    background: #3584e4;
    border-radius: 2px;
}
QSlider::handle:horizontal {
    background: #f3f4f6;
    border: 2px solid #3584e4;
    width: 14px;
    height: 14px;
    margin: -5px 0;
    border-radius: 8px;
}
QScrollBar:vertical {
    background: transparent;
    width: 7px;
    margin: 2px 0;
}
QScrollBar::handle:vertical {
    background: rgba(255, 255, 255, 0.16);
    border-radius: 3px;
    min-height: 28px;
}
QScrollBar::handle:vertical:hover {
    background: rgba(255, 255, 255, 0.28);
}
QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical,
QScrollBar::add-page:vertical, QScrollBar::sub-page:vertical {
    background: transparent;
    height: 0px;
}
QStatusBar {
    background-color: #131519;
    color: #8b94a5;
    border-top: 1px solid #262b35;
    padding: 3px 14px;
    font-size: 12px;
}
QToolTip {
    background-color: #181b20;
    color: #f3f4f6;
    border: 1px solid #3a4150;
    border-radius: 6px;
    padding: 4px 8px;
}
QFrame#toastBar {
    background-color: #1b2b3f;
    border: 1px solid #35608f;
    border-radius: 8px;
    margin: 8px 16px 0 16px;
}
QFrame#toastBar[kind="error"] {
    background-color: #3a2027;
    border: 1px solid #8a4152;
}
QFrame#toastBar[kind="info"] {
    background-color: #232730;
    border: 1px solid #3c4454;
}
QLabel#toastText {
    color: #eaf2fd;
    font-size: 12.5px;
    font-weight: 600;
    padding: 7px 4px 7px 12px;
}
QFrame#toastBar[kind="error"] QLabel#toastText {
    color: #fbe3e7;
}
QPushButton#toastCloseBtn {
    background-color: transparent;
    border: none;
    color: #9db8d6;
    font-size: 14px;
    font-weight: 700;
    padding: 2px 10px 2px 2px;
}
QPushButton#toastCloseBtn:hover {
    color: #ffffff;
}
QProgressDialog {
    background-color: #1b1e24;
    color: #eef0f4;
}
QProgressDialog QLabel {
    color: #c8d0dd;
}
QProgressBar {
    background-color: #131519;
    border: 1px solid #323846;
    border-radius: 6px;
    height: 18px;
    text-align: center;
    color: #eef0f4;
}
QProgressBar::chunk {
    background-color: #3584e4;
    border-radius: 5px;
}
"""

ADWAITA_STYLESHEET = CURSOR_SHUFFLE_STYLESHEET  # legacy alias (pre-2.0 name)
OBSIDIAN_STYLESHEET = CURSOR_SHUFFLE_STYLESHEET


def _make_card() -> QFrame:
    """Create a clean dark flat card."""
    card = QFrame()
    card.setObjectName("card")
    return card


def _make_section_title(text: str) -> QLabel:
    """Create a clean section header label."""
    lbl = QLabel(text)
    lbl.setObjectName("sectionTitle")
    return lbl


def _make_info_btn(tooltip: str, on_click) -> QPushButton:
    """Create a subtle circular info button."""
    btn = QPushButton("i")
    btn.setFixedSize(24, 24)
    btn.setToolTip(tooltip)
    btn.setStyleSheet(
        "QPushButton { border-radius: 12px; padding: 0px; font-weight: 700; "
        "font-size: 12px; background-color: #232730; border: 1px solid #353b48; color: #9ca3af; }"
        "QPushButton:hover { background-color: #2c313d; color: #f3f4f6; border-color: #4c8ed9; }"
    )
    btn.clicked.connect(on_click)
    return btn


def _make_clamped_scroll(max_width: int = 760) -> tuple[QScrollArea, QVBoxLayout]:
    """Create a centered, horizontally clamped scroll page."""
    scroll = QScrollArea()
    scroll.setWidgetResizable(True)
    scroll.setFrameShape(QFrame.Shape.NoFrame)

    outer = QWidget()
    outer_hbox = QHBoxLayout(outer)
    outer_hbox.setContentsMargins(24, 22, 24, 26)
    outer_hbox.addStretch(1)

    col_widget = QWidget()
    col_widget.setMaximumWidth(max_width)
    col_widget.setMinimumWidth(520)
    col_vbox = QVBoxLayout(col_widget)
    col_vbox.setContentsMargins(0, 0, 0, 0)
    col_vbox.setSpacing(16)

    outer_hbox.addWidget(col_widget, 10)
    outer_hbox.addStretch(1)
    scroll.setWidget(outer)
    return scroll, col_vbox


class ThemeItemDelegate(QStyledItemDelegate):
    """Minimalist 2-line theme list item renderer with checkbox, icon, and status badge."""

    ROW_HEIGHT = 54
    CHECKBOX_SIZE = 16
    CHECKBOX_LEFT = 10

    def sizeHint(self, option: QStyleOptionViewItem, index) -> QSize:
        base = super().sizeHint(option, index)
        return QSize(base.width(), self.ROW_HEIGHT)

    def _checkbox_rect(self, row_rect: QRect) -> QRect:
        return QRect(
            row_rect.left() + self.CHECKBOX_LEFT,
            row_rect.center().y() - (self.CHECKBOX_SIZE // 2),
            self.CHECKBOX_SIZE,
            self.CHECKBOX_SIZE,
        )

    def paint(self, painter: QPainter, option: QStyleOptionViewItem, index) -> None:
        painter.save()
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)

        rect = option.rect.adjusted(2, 2, -2, -2)
        is_selected = bool(option.state & QStyle.StateFlag.State_Selected)
        is_hover = bool(option.state & QStyle.StateFlag.State_MouseOver)

        if is_selected:
            painter.setBrush(QColor("#1c2b3d"))
            painter.setPen(QPen(QColor("#386fa8"), 1))
            painter.drawRoundedRect(rect, 8, 8)
        elif is_hover:
            painter.setBrush(QColor("#21252e"))
            painter.setPen(QPen(QColor("#2e3440"), 1))
            painter.drawRoundedRect(rect, 8, 8)

        cb_rect = self._checkbox_rect(rect)
        check_state = index.data(Qt.ItemDataRole.CheckStateRole)
        is_checked = check_state == Qt.CheckState.Checked.value
        painter.setBrush(QColor("#3584e4") if is_checked else QColor("#16181d"))
        painter.setPen(QPen(QColor("#4c8ed9") if is_checked else QColor("#525b6c"), 1))
        painter.drawRoundedRect(cb_rect, 4, 4)
        if is_checked:
            painter.setPen(QPen(QColor("#ffffff"), 2))
            painter.drawLine(cb_rect.left() + 4, cb_rect.center().y(), cb_rect.left() + 7, cb_rect.bottom() - 4)
            painter.drawLine(cb_rect.left() + 7, cb_rect.bottom() - 4, cb_rect.right() - 3, cb_rect.top() + 4)

        icon: QIcon | None = index.data(Qt.ItemDataRole.DecorationRole)
        icon_x = cb_rect.right() + 10
        icon_y = rect.center().y() - 13
        if isinstance(icon, QIcon) and not icon.isNull():
            icon.paint(painter, QRect(icon_x, icon_y, 26, 26))

        is_active = bool(index.data(Qt.ItemDataRole.UserRole + 3))
        badge_text = "ACTIVE" if is_active else ("Pool" if is_checked else "")
        badge_space = 0
        if badge_text:
            badge_font = QFont(option.font)
            badge_font.setPointSize(9)
            badge_font.setBold(is_active)
            painter.setFont(badge_font)
            fm_b = QFontMetrics(badge_font)
            bw = fm_b.horizontalAdvance(badge_text) + 16
            bh = 20
            bx = rect.right() - bw - 10
            by = rect.center().y() - (bh // 2)
            badge_rect = QRect(bx, by, bw, bh)

            if is_active:
                painter.setBrush(QColor("#1f3652"))
                painter.setPen(QPen(QColor("#3c74b0"), 1))
                painter.drawRoundedRect(badge_rect, 6, 6)
                painter.setPen(QColor("#cfe3fc"))
            else:
                painter.setBrush(QColor("#232731"))
                painter.setPen(QPen(QColor("#353c4a"), 1))
                painter.drawRoundedRect(badge_rect, 6, 6)
                painter.setPen(QColor("#9ca3af"))

            painter.drawText(badge_rect, Qt.AlignmentFlag.AlignCenter, badge_text)
            badge_space = bw + 18

        text_left = icon_x + 34
        text_right = rect.right() - max(10, badge_space)
        text_width = max(40, text_right - text_left)

        title_text = str(index.data(Qt.ItemDataRole.DisplayRole) or "")
        is_user = bool(index.data(Qt.ItemDataRole.UserRole + 1))
        count = int(index.data(Qt.ItemDataRole.UserRole + 2) or 0)
        sub_text = f"{'User' if is_user else 'System'}  ·  {count} cursors"

        title_font = QFont(option.font)
        title_font.setPointSize(10)
        title_font.setBold(True)
        painter.setFont(title_font)
        painter.setPen(QColor("#f3f4f6"))
        elided_title = QFontMetrics(title_font).elidedText(title_text, Qt.TextElideMode.ElideRight, text_width)
        painter.drawText(QRect(text_left, rect.top() + 8, text_width, 19), Qt.AlignmentFlag.AlignVCenter, elided_title)

        sub_font = QFont(option.font)
        sub_font.setPointSize(9)
        sub_font.setBold(False)
        painter.setFont(sub_font)
        painter.setPen(QColor("#8b94a5"))
        elided_sub = QFontMetrics(sub_font).elidedText(sub_text, Qt.TextElideMode.ElideRight, text_width)
        painter.drawText(QRect(text_left, rect.top() + 27, text_width, 17), Qt.AlignmentFlag.AlignVCenter, elided_sub)

        painter.restore()


class ThemeLibraryList(QListWidget):
    """Library list with one explicit checkbox hit-area and toggle path."""

    def _checkbox_item_at(self, pos: QPoint) -> QListWidgetItem | None:
        item = self.itemAt(pos)
        if item is None:
            return None
        row_rect = self.visualItemRect(item).adjusted(2, 2, -2, -2)
        cb_rect = ThemeItemDelegate._checkbox_rect(self.itemDelegate(), row_rect).adjusted(-4, -4, 4, 4)
        return item if cb_rect.contains(pos) else None

    def mousePressEvent(self, event) -> None:
        if event.button() == Qt.MouseButton.LeftButton:
            item = self._checkbox_item_at(event.position().toPoint())
            if item is not None:
                self.setCurrentItem(item)
                event.accept()
                return
        super().mousePressEvent(event)

    def mouseReleaseEvent(self, event) -> None:
        if event.button() == Qt.MouseButton.LeftButton:
            item = self._checkbox_item_at(event.position().toPoint())
            if item is not None:
                checked = (
                    Qt.CheckState.Unchecked
                    if item.checkState() == Qt.CheckState.Checked
                    else Qt.CheckState.Checked
                )
                item.setCheckState(checked)
                event.accept()
                return
        super().mouseReleaseEvent(event)


# BLZ cursor-pack download sources shown by the first-run guide. The first
# two are BLZ's official channels; the last two are third-party aggregators
# (kept clearly labelled as such, for reference only).
BLZ_DOWNLOAD_LINKS: tuple[tuple[str, str], ...] = (
    ("blz_link_x", "https://x.com/BLZ_pixel"),
    ("blz_link_pixiv", "https://www.pixiv.net/users/5180178"),
    ("blz_link_kofi", "https://ko-fi.com/blz_404"),
    ("blz_link_vsthemes", "https://vsthemes.org/en/user/BLZ/"),
)
BLZ_OFFICIAL_LINK_KEYS = frozenset({"blz_link_x", "blz_link_pixiv"})


class BlzGuideDialog(QDialog):
    """First-run guide: where to download BLZ cursor packs + how to import.

    Shown once on first launch (the owner persists ``blz_guide_seen`` when
    it closes) and re-openable any time from the Import menu / tray.
    """

    def __init__(self, parent=None, i18n=None):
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

        def _section(key: str) -> None:
            lbl = QLabel(self._tr(key))
            lbl.setStyleSheet("font-weight: 600;")
            layout.addWidget(lbl)

        def _link_row(name_key: str, url: str) -> None:
            row = QHBoxLayout()
            text_col = QVBoxLayout()
            name_lbl = QLabel(self._tr(name_key))
            name_lbl.setStyleSheet("font-weight: 600;")
            desc_lbl = QLabel(self._tr(f"{name_key}_desc"))
            desc_lbl.setObjectName("mutedText")
            desc_lbl.setWordWrap(True)
            text_col.addWidget(name_lbl)
            text_col.addWidget(desc_lbl)
            row.addLayout(text_col, 1)
            btn_open = QPushButton(self._tr("blz_guide_open"))
            btn_open.setStyleSheet("padding: 5px 12px; font-size: 12px;")
            btn_open.clicked.connect(lambda _checked=False, u=url: QDesktopServices.openUrl(QUrl(u)))
            row.addWidget(btn_open)
            layout.addLayout(row)

        _section("blz_section_official")
        for name_key, url in BLZ_DOWNLOAD_LINKS:
            if name_key in BLZ_OFFICIAL_LINK_KEYS:
                _link_row(name_key, url)
        _section("blz_section_third_party")
        for name_key, url in BLZ_DOWNLOAD_LINKS:
            if name_key not in BLZ_OFFICIAL_LINK_KEYS:
                _link_row(name_key, url)

        howto = QLabel(self._tr("blz_howto"))
        howto.setWordWrap(True)
        layout.addWidget(howto)

        btn_close = QPushButton(self._tr("blz_guide_close"))
        btn_close.setObjectName("accentBtn")
        btn_close.clicked.connect(self.accept)
        btn_row = QHBoxLayout()
        btn_row.addStretch()
        btn_row.addWidget(btn_close)
        layout.addLayout(btn_row)

    def _tr(self, key: str, **kwargs) -> str:
        return self.i18n.tr(key, **kwargs) if self.i18n is not None else key


class Win2xcurSetupDialog(QDialog):
    """In-app guide to install win2xcur (one-time prerequisite).

    Shows per-distro two-step install commands (system ImageMagick/pipx,
    then ``pipx install win2xcur``) with copy buttons, a Browse button for an
    already-installed binary, plus a Re-check button that rescans the known
    win2xcur locations immediately. On success ``win2xcur_path`` holds the
    executable and the dialog can be accepted via Continue.
    """

    def __init__(self, parent=None, i18n: Translator | None = None, error_detail: str | None = None):
        super().__init__(parent)
        self.i18n = i18n or Translator("en")
        self.win2xcur_path: Path | None = None
        self.setWindowTitle(self.i18n.tr("win2xcur_setup_title"))
        self.setModal(True)
        self.setMinimumWidth(560)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(20, 18, 20, 18)
        layout.setSpacing(12)

        intro = QLabel(self.i18n.tr("win2xcur_setup_intro"))
        intro.setWordWrap(True)
        layout.addWidget(intro)

        if IS_FLATPAK:
            flatpak_note = QLabel(self.i18n.tr("win2xcur_flatpak_unsupported"))
            flatpak_note.setWordWrap(True)
            flatpak_note.setStyleSheet("color: #d8b46c;")
            layout.addWidget(flatpak_note)

        self._error_lbl: QLabel | None = None
        if error_detail:
            self._error_lbl = QLabel(error_detail)
            self._error_lbl.setWordWrap(True)
            self._error_lbl.setStyleSheet("color: #e28a90;")
            layout.addWidget(self._error_lbl)

        distro_row = QHBoxLayout()
        distro_row.setSpacing(8)
        distro_row.addWidget(QLabel(self.i18n.tr("win2xcur_lbl_distro")))
        self.distro_combo = QComboBox()
        for distro_id in WIN2XCUR_DISTRO_IDS:
            self.distro_combo.addItem(self.i18n.tr(f"distro_{distro_id}"), distro_id)
        detected = distro_setup_key()
        detected_idx = self.distro_combo.findData(detected)
        if detected_idx >= 0:
            self.distro_combo.setCurrentIndex(detected_idx)
        self.distro_combo.currentIndexChanged.connect(self._update_commands)
        distro_row.addWidget(self.distro_combo, 1)
        layout.addLayout(distro_row)

        self.step1_lbl = QLabel(self.i18n.tr("win2xcur_step1"))
        layout.addWidget(self.step1_lbl)
        self.step1_edit = self._make_command_edit()
        layout.addWidget(self.step1_edit)
        row1 = QHBoxLayout()
        self.copy1_btn = QPushButton(self.i18n.tr("win2xcur_copy"))
        self.copy1_btn.clicked.connect(lambda _c=False: self._copy(self.step1_edit))
        row1.addStretch()
        row1.addWidget(self.copy1_btn)
        layout.addLayout(row1)

        self.step2_lbl = QLabel(self.i18n.tr("win2xcur_step2"))
        layout.addWidget(self.step2_lbl)
        self.step2_edit = self._make_command_edit()
        layout.addWidget(self.step2_edit)
        row2 = QHBoxLayout()
        self.copy2_btn = QPushButton(self.i18n.tr("win2xcur_copy"))
        self.copy2_btn.clicked.connect(lambda _c=False: self._copy(self.step2_edit))
        self.browse_btn = QPushButton(self.i18n.tr("win2xcur_browse"))
        self.browse_btn.clicked.connect(self._browse)
        row2.addStretch()
        row2.addWidget(self.browse_btn)
        row2.addWidget(self.copy2_btn)
        layout.addLayout(row2)

        self.status_lbl = QLabel("")
        self.status_lbl.setWordWrap(True)
        layout.addWidget(self.status_lbl)

        btn_row = QHBoxLayout()
        btn_row.setSpacing(8)
        self.recheck_btn = QPushButton(self.i18n.tr("win2xcur_recheck"))
        self.recheck_btn.clicked.connect(self.recheck)
        self.continue_btn = QPushButton(self.i18n.tr("win2xcur_continue"))
        self.continue_btn.setObjectName("primaryBtn")
        self.continue_btn.setEnabled(False)
        self.continue_btn.clicked.connect(self.accept)
        self.close_btn = QPushButton(self.i18n.tr("win2xcur_close"))
        self.close_btn.clicked.connect(self.reject)
        btn_row.addWidget(self.recheck_btn)
        btn_row.addStretch()
        btn_row.addWidget(self.close_btn)
        btn_row.addWidget(self.continue_btn)
        layout.addLayout(btn_row)

        self._update_commands(self.distro_combo.currentIndex())

    @staticmethod
    def _make_command_edit() -> QPlainTextEdit:
        edit = QPlainTextEdit()
        edit.setReadOnly(True)
        edit.setMaximumHeight(52)
        edit.setStyleSheet("font-family: monospace; font-size: 12px;")
        return edit

    def _update_commands(self, _index: int = -1) -> None:
        distro_id = self.distro_combo.currentData() or "debian"
        step1, step2 = WIN2XCUR_SETUP_COMMANDS.get(distro_id, WIN2XCUR_SETUP_COMMANDS["debian"])
        self.step1_edit.setPlainText(step1)
        self.step2_edit.setPlainText(step2)

    def _copy(self, edit: QPlainTextEdit) -> None:
        QApplication.clipboard().setText(edit.toPlainText())
        self.status_lbl.setText(self.i18n.tr("win2xcur_copied"))

    def _accept_path(self, path: Path, status_key: str) -> None:
        self.win2xcur_path = path
        self.status_lbl.setText(self.i18n.tr(status_key, path=str(path)))
        self.status_lbl.setStyleSheet("color: #54b882; font-weight: 600;")
        self.continue_btn.setEnabled(True)

    def _browse(self) -> None:
        chosen, _filter = QFileDialog.getOpenFileName(
            self, self.i18n.tr("win2xcur_browse_title"), str(Path.home() / ".local" / "bin"), "All files (*)"
        )
        if not chosen:
            return
        candidate = Path(chosen).expanduser()
        if candidate.is_file() and os.access(candidate, os.X_OK):
            self._accept_path(candidate, "win2xcur_found")
            return
        self.win2xcur_path = None
        self.continue_btn.setEnabled(False)
        self.status_lbl.setText(self.i18n.tr("win2xcur_browse_invalid"))
        self.status_lbl.setStyleSheet("color: #d8b46c;")

    def recheck(self) -> bool:
        """Rescan win2xcur locations now; unlock Continue when found."""
        found = find_win2xcur()
        if found is not None:
            self._accept_path(found, "win2xcur_found")
            return True
        self.win2xcur_path = None
        self.continue_btn.setEnabled(False)
        searched = ", ".join(["$PATH", *[str(p) for p in win2xcur_search_paths()]])
        self.status_lbl.setText(self.i18n.tr("win2xcur_not_found_yet", paths=searched))
        self.status_lbl.setStyleSheet("color: #d8b46c;")
        return False


class _BackgroundTask(QThread):
    """Run a callable on a worker thread with progress + cancellation.

    ``fn`` receives a ``progress(percent, message)`` callable it may invoke
    from the worker thread; the callable raises
    :class:`WindowsImportCancelled` (or any exception, treated as cancel when
    cancellation was requested) once :meth:`request_cancel` was called.
    """

    succeeded = Signal(object)
    failed = Signal(str)
    cancelled = Signal()

    def __init__(self, fn, parent=None):
        super().__init__(parent)
        self._fn = fn
        self._cancel_requested = False

    def request_cancel(self) -> None:
        self._cancel_requested = True

    def is_cancel_requested(self) -> bool:
        return self._cancel_requested

    def _progress(self, percent: int, message: str) -> None:
        if self._cancel_requested:
            raise WindowsImportCancelled(message)
        self.progressChanged.emit(int(percent), str(message))

    progressChanged = Signal(int, str)

    def run(self) -> None:
        try:
            result = self._fn(self._progress)
        except WindowsImportCancelled:
            self.cancelled.emit()
            return
        except Exception as exc:  # worker must never die silently
            if self._cancel_requested:
                self.cancelled.emit()
            else:
                self.failed.emit(str(exc))
            return
        self.succeeded.emit(result)


class _PreviewDecodeSignals(QObject):
    # (generation, index, payload-dict, [(QImage, xhot, yhot, delay), ...])
    decoded = Signal(int, int, object, object)


class _PreviewDecodeTask(QRunnable):
    """Decode one tile's Xcursor frames (QImage only) off the GUI thread."""

    def __init__(self, signals: _PreviewDecodeSignals, generation: int, index: int,
                 payload: dict, cursor_path: Path, preferred_size: int):
        super().__init__()
        self._signals = signals
        self._generation = generation
        self._index = index
        self._payload = payload
        self._cursor_path = cursor_path
        self._preferred_size = preferred_size

    def run(self) -> None:
        try:
            frames = get_cached_xcursor_images(self._cursor_path, self._preferred_size)
        except Exception:
            frames = []
        self._signals.decoded.emit(self._generation, self._index, self._payload, frames)


class _ThumbnailPrimeSignals(QObject):
    primed = Signal(str)  # theme path


class _ThumbnailPrimeTask(QRunnable):
    def __init__(self, signals: _ThumbnailPrimeSignals, theme_path: Path, size: int = 26):
        super().__init__()
        self._signals = signals
        self._theme_path = theme_path
        self._size = size

    def run(self) -> None:
        try:
            prime_thumbnail_cache(self._theme_path, self._size)
        except Exception:
            pass
        self._signals.primed.emit(str(self._theme_path))


class CheckerboardCanvas(QLabel):
    """Preview tile whose hover cursor faithfully mirrors the painted image.

    Cursor-display fix (2.0): the painted preview is scaled down to fit the
    tile, so the native hover cursor must be built from that *same* scaled
    image with a proportionally scaled hotspot. The previous implementation
    handed Qt the full-size pixmap and full-size hotspot, producing an
    oversized, offset cursor. It also rebuilt the native cursor on every
    animation frame for every tile; now the cursor object is only replaced
    when the displayed frame actually changes while hovering.
    """

    def __init__(self, size: int = 50):
        super().__init__()
        self.setFixedSize(size, size)
        self.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.setMouseTracking(True)
        self._pixmap: QPixmap | None = None
        self._xhot = 0
        self._yhot = 0
        self._light_bg = False
        self._hovering = False
        self._cursor_key: tuple | None = None

    def set_light_background(self, light: bool) -> None:
        self._light_bg = light
        self.update()

    def _scaled_for_display(self) -> tuple[QPixmap | None, int, int]:
        """Return (pixmap, xhot, yhot) exactly as painted: fit tile, scale hotspot."""
        if self._pixmap is None or self._pixmap.isNull():
            return None, 0, 0
        max_dim = max(1, self.width() - 10)
        src_w, src_h = self._pixmap.width(), self._pixmap.height()
        if src_w <= max_dim and src_h <= max_dim:
            return self._pixmap, self._xhot, self._yhot
        scaled = self._pixmap.scaled(
            max_dim, max_dim,
            Qt.AspectRatioMode.KeepAspectRatio,
            Qt.TransformationMode.SmoothTransformation,
        )
        hx = int(round(self._xhot * scaled.width() / max(1, src_w)))
        hy = int(round(self._yhot * scaled.height() / max(1, src_h)))
        hx = max(0, min(hx, scaled.width() - 1))
        hy = max(0, min(hy, scaled.height() - 1))
        return scaled, hx, hy

    def _make_hover_cursor(self, pixmap: QPixmap, xhot: int, yhot: int) -> QCursor:
        # QCursor images want unpremultiplied ARGB32; Xcursor frames arrive
        # premultiplied, which some compositors render with dark fringes.
        image = pixmap.toImage().convertToFormat(QImage.Format.Format_ARGB32)
        cursor_pix = QPixmap.fromImage(image)
        dpr = self.devicePixelRatio() or 1.0
        if dpr != 1.0:
            cursor_pix.setDevicePixelRatio(dpr)
        hx = max(0, min(int(round(xhot * dpr)), max(0, cursor_pix.width() - 1)))
        hy = max(0, min(int(round(yhot * dpr)), max(0, cursor_pix.height() - 1)))
        return QCursor(cursor_pix, hx, hy)

    def _apply_hover_cursor(self) -> None:
        if not self._hovering:
            return
        pixmap, hx, hy = self._scaled_for_display()
        if pixmap is None:
            self._cursor_key = None
            self.unsetCursor()
            return
        key = (pixmap.cacheKey(), hx, hy, pixmap.width(), pixmap.height(), self.devicePixelRatio())
        if key == self._cursor_key and self.testAttribute(Qt.WidgetAttribute.WA_SetCursor):
            return  # same frame: keep the existing native cursor object
        self._cursor_key = key
        self.setCursor(self._make_hover_cursor(pixmap, hx, hy))

    def set_cursor_frame(self, pixmap: QPixmap | None, xhot: int = 0, yhot: int = 0) -> None:
        self._pixmap = pixmap
        self._xhot = xhot
        self._yhot = yhot
        if self._hovering:
            self._apply_hover_cursor()
        self.update()

    def enterEvent(self, event: QEnterEvent) -> None:
        self._hovering = True
        self._apply_hover_cursor()
        super().enterEvent(event)

    def leaveEvent(self, event: QEvent) -> None:
        self._hovering = False
        self._cursor_key = None
        self.unsetCursor()
        super().leaveEvent(event)

    def paintEvent(self, event) -> None:
        painter = QPainter(self)
        tile = 7
        if self._light_bg:
            c1, c2, border = QColor("#e5e7eb"), QColor("#d6dae2"), QColor("#9ca3af")
        else:
            c1, c2, border = QColor("#191c22"), QColor("#20242c"), QColor("#303642")

        for y in range(0, self.height(), tile):
            for x in range(0, self.width(), tile):
                painter.fillRect(x, y, tile, tile, c1 if ((x // tile + y // tile) % 2 == 0) else c2)

        painter.setPen(border)
        painter.drawRect(0, 0, self.width() - 1, self.height() - 1)

        scaled, _hx, _hy = self._scaled_for_display()
        if scaled is not None and not scaled.isNull():
            px = (self.width() - scaled.width()) // 2
            py = (self.height() - scaled.height()) // 2
            painter.drawPixmap(px, py, scaled)
        painter.end()


class CursorPreviewWidget(QFrame):
    """Displays static and animated Xcursor previews with Dark/Light switch & parent fallback."""

    mappingChanged = Signal(str, str)
    restoreRequested = Signal()

    def __init__(self, i18n: Translator, inherit_enabled: bool = True):
        super().__init__()
        self.setObjectName("card")
        self.i18n = i18n
        self._inherit_enabled = inherit_enabled
        self._current_theme_path: Path | None = None
        self._current_size = 32
        self._tiles: list[tuple[CheckerboardCanvas, QLabel]] = []
        self._tile_cursor_names: list[str] = []
        self._cursor_files: dict[str, tuple[Path, str]] = {}
        self._mappings: dict[str, str] = {}
        self._animations: list[tuple[int, list[tuple[QPixmap, int, int, int]]]] = []
        self._frame_idx = 0
        # Async decode state: generation discards stale worker results when
        # the user switches theme/size before decoding finished.
        self._generation = 0
        self._pending_decodes = 0
        self._blocking_decode = False
        self._decode_signals = _PreviewDecodeSignals(self)
        self._decode_signals.decoded.connect(self._on_tile_decoded)
        self._decode_pool = QThreadPool(self)
        self._decode_pool.setMaxThreadCount(4)

        outer = QVBoxLayout(self)
        outer.setContentsMargins(16, 14, 16, 12)
        outer.setSpacing(10)

        header_row = QHBoxLayout()
        header_row.setSpacing(8)
        title_lbl = QLabel(i18n.tr("preview_title"))
        title_lbl.setObjectName("sectionTitle")

        self.anim_badge = QLabel("Animated")
        self.anim_badge.setObjectName("animatedBadge")
        self.anim_badge.setVisible(False)

        bg_seg = QFrame()
        bg_seg.setObjectName("segmentedControl")
        seg_lay = QHBoxLayout(bg_seg)
        seg_lay.setContentsMargins(2, 2, 2, 2)
        seg_lay.setSpacing(2)
        self._bg_group = QButtonGroup(self)
        self._bg_group.setExclusive(True)

        self.btn_bg_dark = QPushButton("Dark")
        self.btn_bg_dark.setObjectName("segBtn")
        self.btn_bg_dark.setCheckable(True)
        self.btn_bg_dark.setChecked(True)

        self.btn_bg_light = QPushButton("Light")
        self.btn_bg_light.setObjectName("segBtn")
        self.btn_bg_light.setCheckable(True)

        self._bg_group.addButton(self.btn_bg_dark, 0)
        self._bg_group.addButton(self.btn_bg_light, 1)
        seg_lay.addWidget(self.btn_bg_dark)
        seg_lay.addWidget(self.btn_bg_light)
        self.btn_bg_light.toggled.connect(self._toggle_bg)

        self.inherit_toggle = QCheckBox(i18n.tr("preview_inherit_chk"))
        self.inherit_toggle.setChecked(inherit_enabled)
        self.inherit_toggle.setStyleSheet("font-size: 12px; color: #9ca3af;")
        self.inherit_toggle.toggled.connect(self._on_inherit_toggled)

        self.restore_btn = QPushButton(i18n.tr("preview_restore"))
        self.restore_btn.setToolTip(i18n.tr("preview_restore_hint"))
        self.restore_btn.clicked.connect(self.restore_original)

        header_row.addWidget(title_lbl)
        header_row.addWidget(self.anim_badge)
        header_row.addStretch()
        header_row.addWidget(self.restore_btn)
        header_row.addWidget(bg_seg)
        header_row.addWidget(self.inherit_toggle)
        outer.addLayout(header_row)

        well = QFrame()
        well.setObjectName("previewWell")
        well_lay = QVBoxLayout(well)
        well_lay.setContentsMargins(6, 6, 6, 6)
        well_lay.setSpacing(4)

        selection_row = QHBoxLayout()
        selection_row.setContentsMargins(4, 4, 4, 4)
        selection_row.setSpacing(8)

        target_col = QVBoxLayout()
        target_col.setSpacing(4)
        target_col.addStretch(1)
        target_label = QLabel(i18n.tr("preview_cursor_type"))
        target_label.setStyleSheet("font-size: 11px; color: #7f8794;")
        self.target_selector = QComboBox()
        self.target_selector.setEditable(True)
        self.target_selector.setInsertPolicy(QComboBox.InsertPolicy.NoInsert)
        self.target_selector.setMaximumHeight(30)
        self.target_selector.setMaximumWidth(220)
        self.target_selector.setMinimumContentsLength(8)
        self.target_selector.setMaxVisibleItems(8)
        self.target_selector.setSizeAdjustPolicy(
            QComboBox.SizeAdjustPolicy.AdjustToMinimumContentsLengthWithIcon
        )
        self.target_selector.completer().setFilterMode(Qt.MatchFlag.MatchContains)
        self.target_selector.completer().setCaseSensitivity(Qt.CaseSensitivity.CaseInsensitive)
        self.target_selector.completer().setMaxVisibleItems(8)
        self.target_selector.lineEdit().setClearButtonEnabled(True)
        self.target_selector.lineEdit().setPlaceholderText(i18n.tr("preview_search"))
        self.target_selector.setToolTip(i18n.tr("preview_cursor_type_hint"))
        self.target_selector.currentIndexChanged.connect(self._on_target_changed)
        target_col.addWidget(target_label)
        target_col.addWidget(self.target_selector)
        target_col.addStretch(1)
        selection_row.addLayout(target_col, 1)

        source_col = QVBoxLayout()
        source_col.setSpacing(4)
        source_col.addStretch(1)
        source_label = QLabel(i18n.tr("preview_use_cursor"))
        source_label.setStyleSheet("font-size: 11px; color: #7f8794;")
        self.source_selector = QComboBox()
        self.source_selector.setEditable(True)
        self.source_selector.setInsertPolicy(QComboBox.InsertPolicy.NoInsert)
        self.source_selector.setMaximumHeight(30)
        self.source_selector.setMaximumWidth(220)
        self.source_selector.setMinimumContentsLength(8)
        self.source_selector.setMaxVisibleItems(8)
        self.source_selector.setSizeAdjustPolicy(
            QComboBox.SizeAdjustPolicy.AdjustToMinimumContentsLengthWithIcon
        )
        self.source_selector.completer().setFilterMode(Qt.MatchFlag.MatchContains)
        self.source_selector.completer().setCaseSensitivity(Qt.CaseSensitivity.CaseInsensitive)
        self.source_selector.completer().setMaxVisibleItems(8)
        self.source_selector.lineEdit().setClearButtonEnabled(True)
        self.source_selector.lineEdit().setPlaceholderText(i18n.tr("preview_search"))
        self.source_selector.setToolTip(i18n.tr("preview_use_cursor_hint"))
        self.source_selector.currentIndexChanged.connect(self._on_source_changed)
        source_col.addWidget(source_label)
        source_col.addWidget(self.source_selector)
        source_col.addStretch(1)
        selection_row.addLayout(source_col, 1)

        self.default_btn = QPushButton(i18n.tr("preview_default"))
        self.default_btn.setMaximumHeight(30)
        self.default_btn.setMaximumWidth(110)
        self.default_btn.setToolTip(i18n.tr("preview_default_hint"))
        self.default_btn.clicked.connect(self.restore_selected_cursor)
        self.default_btn.setEnabled(False)
        selection_row.addWidget(self.default_btn, alignment=Qt.AlignmentFlag.AlignVCenter)
        selection_row.addStretch(1)

        well_lay.addLayout(selection_row)

        self._preview_content = QWidget()
        self._preview_grid = QGridLayout(self._preview_content)
        self._preview_grid.setContentsMargins(4, 4, 4, 4)
        self._preview_grid.setSpacing(10)

        self._preview_scroll = QScrollArea()
        self._preview_scroll.setWidgetResizable(True)
        self._preview_scroll.setFrameShape(QFrame.Shape.NoFrame)
        self._preview_scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self._preview_scroll.setMinimumHeight(180)
        self._preview_scroll.setWidget(self._preview_content)
        well_lay.addWidget(self._preview_scroll, 1)

        hint_lbl = QLabel(i18n.tr("preview_hint"))
        hint_lbl.setAlignment(Qt.AlignmentFlag.AlignCenter)
        hint_lbl.setStyleSheet("font-size: 11px; color: #6e7685; padding: 2px 0;")
        well_lay.addWidget(hint_lbl)

        outer.addWidget(well, 1)

        self._anim_timer = QTimer(self)
        self._anim_timer.timeout.connect(self._advance_animation)

    def _toggle_bg(self, light_checked: bool) -> None:
        for canvas, _label in self._tiles:
            canvas.set_light_background(light_checked)

    def _on_inherit_toggled(self, checked: bool) -> None:
        self._inherit_enabled = checked
        if self._current_theme_path is not None:
            self.load_theme(self._current_theme_path, self._current_size, self._mappings)

    def clear_preview(self) -> None:
        self._generation += 1
        self._pending_decodes = 0
        self._anim_timer.stop()
        self._animations.clear()
        self.anim_badge.setVisible(False)
        while self._preview_grid.count():
            item = self._preview_grid.takeAt(0)
            tile = item.widget()
            if tile is not None:
                tile.deleteLater()
        self._tiles.clear()
        self._tile_cursor_names.clear()
        self._cursor_files.clear()
        for selector in (self.target_selector, self.source_selector):
            selector.blockSignals(True)
            selector.clear()
            selector.blockSignals(False)
            selector.setEnabled(False)
        self._preview_scroll.verticalScrollBar().setValue(0)
        self.default_btn.setEnabled(False)

    def load_theme(
        self,
        theme_path: Path,
        preferred_size: int = 32,
        mappings: dict[str, str] | None = None,
        *,
        blocking: bool = False,
    ) -> None:
        # blocking=True decodes tiles synchronously (tests / tiny themes);
        # the UI path stays async so selecting a heavy theme never freezes.
        self._blocking_decode = blocking
        selected_target = self.target_selector.currentData()
        self._current_theme_path = theme_path
        self._current_size = preferred_size
        self._mappings = dict(mappings or {})
        self.clear_preview()
        self._frame_idx = 0

        cursors_dir = theme_path / "cursors"
        if not cursors_dir.is_dir():
            return

        chain = resolve_theme_inheritance_chain(theme_path) if self._inherit_enabled else [theme_path]
        for dir_idx, theme_dir in enumerate(chain):
            cursor_dir = theme_dir / "cursors"
            if not cursor_dir.is_dir():
                continue
            try:
                entries = sorted(cursor_dir.iterdir(), key=lambda path: path.name)
            except OSError:
                continue
            for path in entries:
                if path.is_file():
                    self._cursor_files.setdefault(
                        path.name, (path, "" if dir_idx == 0 else theme_dir.name)
                    )

        self._mappings = {
            target: source
            for target, source in self._mappings.items()
            if target in self._cursor_files and source in self._cursor_files and target != source
        }
        if not isinstance(selected_target, str) or selected_target not in self._cursor_files:
            selected_target = next(iter(sorted(self._cursor_files)), None)
        selected_source = (
            self._mappings.get(selected_target, selected_target)
            if isinstance(selected_target, str)
            else None
        )

        for index, name in enumerate(sorted(self._cursor_files)):
            tile = QWidget()
            cell = QVBoxLayout(tile)
            cell.setContentsMargins(2, 2, 2, 2)
            cell.setSpacing(4)
            cell.setAlignment(Qt.AlignmentFlag.AlignCenter)

            canvas = CheckerboardCanvas(50)
            canvas.set_light_background(self.btn_bg_light.isChecked())
            label = QLabel(self._cursor_option_label(name))
            label.setAlignment(Qt.AlignmentFlag.AlignCenter)
            label.setMaximumWidth(100)
            label.setStyleSheet("font-size: 11px; color: #9ca3af;")
            cell.addWidget(canvas, alignment=Qt.AlignmentFlag.AlignCenter)
            cell.addWidget(label, alignment=Qt.AlignmentFlag.AlignCenter)

            self._preview_grid.addWidget(tile, index // 6, index % 6)
            self._tiles.append((canvas, label))
            self._tile_cursor_names.append(name)
            self._load_tile_cursor(
                index,
                name,
                self._mappings.get(name, name),
                restart_timer=False,
            )
        self.target_selector.blockSignals(True)
        self.source_selector.blockSignals(True)
        for name in sorted(self._cursor_files):
            option = self._cursor_option_label(name)
            self.target_selector.addItem(option, name)
            self.source_selector.addItem(option, name)
        target_index = self.target_selector.findData(selected_target)
        source_index = self.source_selector.findData(selected_source)
        self.target_selector.setCurrentIndex(target_index)
        self.source_selector.setCurrentIndex(source_index)
        self.target_selector.blockSignals(False)
        self.source_selector.blockSignals(False)
        self.target_selector.setEnabled(bool(self._cursor_files))
        self.source_selector.setEnabled(bool(self._cursor_files))
        self.default_btn.setEnabled(bool(self._cursor_files))
        self._restart_animation()

    @staticmethod
    def _cursor_option_label(name: str) -> str:
        friendly = CURSOR_FRIENDLY_NAMES.get(name, name)
        return friendly if friendly == name else f"{friendly} ({name})"

    def _on_target_changed(self, _index: int) -> None:
        target = self.target_selector.currentData()
        if not isinstance(target, str) or target not in self._cursor_files:
            self.default_btn.setEnabled(False)
            return
        source = self._mappings.get(target, target)
        source_index = self.source_selector.findData(source)
        self.source_selector.blockSignals(True)
        self.source_selector.setCurrentIndex(source_index)
        self.source_selector.blockSignals(False)
        self.default_btn.setEnabled(True)

    def _on_source_changed(self, _index: int) -> None:
        target = self.target_selector.currentData()
        source = self.source_selector.currentData()
        if isinstance(target, str) and isinstance(source, str):
            self._on_mapping_changed(target, source)

    def _on_mapping_changed(self, target: str, source: str) -> None:
        if source == target:
            self._mappings.pop(target, None)
        else:
            self._mappings[target] = source

        try:
            target_index = self._tile_cursor_names.index(target)
        except ValueError:
            target_index = -1
        if target_index >= 0:
            self._load_tile_cursor(target_index, target, source)
        self.default_btn.setEnabled(True)
        self.mappingChanged.emit(target, source)

    def restore_selected_cursor(self) -> None:
        target = self.target_selector.currentData()
        if isinstance(target, str) and target in self._cursor_files:
            source_index = self.source_selector.findData(target)
            if source_index >= 0:
                self.source_selector.setCurrentIndex(source_index)

    def _load_tile_cursor(
        self,
        index: int,
        name: str,
        source: str,
        restart_timer: bool = True,
    ) -> None:
        self._animations = [item for item in self._animations if item[0] != index]
        if not self._blocking_decode:
            self._schedule_tile_decode(index, name, source)
            if restart_timer:
                self._restart_animation()
            return
        canvas, label = self._tiles[index]
        cursor_info = self._cursor_files.get(source)
        if cursor_info is None:
            canvas.set_cursor_frame(None)
            canvas.setToolTip(f"{name} (source cursor not found)")
            label.setToolTip(canvas.toolTip())
            if restart_timer:
                self._restart_animation()
            return

        cursor_path, inherited_from = cursor_info
        raw_frames = parse_xcursor(cursor_path, self._current_size)
        frames: list[tuple[QPixmap, int, int, int]] = []
        for frame_img, xhot, yhot, delay in raw_frames:
            pix = QPixmap.fromImage(frame_img) if isinstance(frame_img, QImage) else frame_img
            pix.setDevicePixelRatio(1.0)
            if not pix.isNull():
                frames.append((pix, int(xhot), int(yhot), int(delay)))
        if not frames:
            canvas.set_cursor_frame(None)
            canvas.setToolTip(f"{name} uses {source} (unsupported or invalid Xcursor file)")
            label.setToolTip(canvas.toolTip())
            if restart_timer:
                self._restart_animation()
            return

        pix, xhot, yhot, _delay = frames[0]
        canvas.set_cursor_frame(pix, xhot, yhot)
        friendly = CURSOR_FRIENDLY_NAMES.get(name, name)
        source_friendly = CURSOR_FRIENDLY_NAMES.get(source, source)
        tip = f"{friendly} ({name}) uses {source_friendly} ({source}) · {pix.width()}x{pix.height()}px"
        if inherited_from:
            tip += f" · Inherits: {inherited_from}"
        canvas.setToolTip(tip)
        label.setToolTip(tip)
        if len(frames) > 1:
            self._animations.append((index, frames))
        if restart_timer:
            self._restart_animation()

    def _schedule_tile_decode(self, index: int, name: str, source: str) -> None:
        cursor_info = self._cursor_files.get(source)
        payload = {"name": name, "source": source}
        if cursor_info is None:
            canvas, label = self._tiles[index]
            canvas.set_cursor_frame(None)
            canvas.setToolTip(f"{name} (source cursor not found)")
            label.setToolTip(canvas.toolTip())
            return
        cursor_path, inherited_from = cursor_info
        payload["inherited_from"] = inherited_from
        self._pending_decodes += 1
        task = _PreviewDecodeTask(
            self._decode_signals, self._generation, index, payload,
            cursor_path, self._current_size,
        )
        self._decode_pool.start(task)

    def _on_tile_decoded(self, generation: int, index: int, payload: dict, qimages) -> None:
        if generation != self._generation:
            return  # stale result from a previous theme/size: ignore
        self._pending_decodes = max(0, self._pending_decodes - 1)
        if index >= len(self._tiles) or not isinstance(payload, dict):
            return
        name = payload.get("name", "")
        source = payload.get("source", name)
        inherited_from = payload.get("inherited_from", "")
        canvas, label = self._tiles[index]
        frames_pix: list[tuple[QPixmap, int, int, int]] = []
        for img, xhot, yhot, delay in (qimages or []):
            pix = QPixmap.fromImage(img)
            pix.setDevicePixelRatio(1.0)
            if not pix.isNull():
                frames_pix.append((pix, int(xhot), int(yhot), int(delay)))
        if not frames_pix:
            canvas.set_cursor_frame(None)
            canvas.setToolTip(f"{name} uses {source} (unsupported or invalid Xcursor file)")
            label.setToolTip(canvas.toolTip())
        else:
            pix, xhot, yhot, _delay = frames_pix[0]
            canvas.set_cursor_frame(pix, xhot, yhot)
            friendly = CURSOR_FRIENDLY_NAMES.get(name, name)
            source_friendly = CURSOR_FRIENDLY_NAMES.get(source, source)
            tip = f"{friendly} ({name}) uses {source_friendly} ({source}) · {pix.width()}x{pix.height()}px"
            if inherited_from:
                tip += f" · Inherits: {inherited_from}"
            canvas.setToolTip(tip)
            label.setToolTip(tip)
            if len(frames_pix) > 1:
                self._animations = [item for item in self._animations if item[0] != index]
                self._animations.append((index, frames_pix))
        if self._pending_decodes == 0:
            self._restart_animation()

    def _restart_animation(self) -> None:
        self._anim_timer.stop()
        has_animation = bool(self._animations)
        self.anim_badge.setVisible(has_animation)
        if has_animation:
            min_delay = min(frames[0][3] for _index, frames in self._animations)
            self._anim_timer.start(max(40, min_delay))

    def restore_original(self) -> None:
        self._mappings.clear()
        if self._current_theme_path is not None:
            self.load_theme(self._current_theme_path, self._current_size)
        self.restoreRequested.emit()

    def _advance_animation(self) -> None:
        self._frame_idx += 1
        for tile_idx, frames in self._animations:
            pix, xhot, yhot, _delay = frames[self._frame_idx % len(frames)]
            self._tiles[tile_idx][0].set_cursor_frame(pix, xhot, yhot)


class MainWindow(QMainWindow):
    _globalClickDetected = Signal()

    def __init__(self, start_hidden: bool = False):
        super().__init__()
        self._globalClickDetected.connect(self._on_global_mouse_click)
        self._mouse_listener = GlobalMouseClickListener(self._globalClickDetected.emit)
        CONFIG_DIR.mkdir(parents=True, exist_ok=True)
        self.settings = load_settings_file()
        self.i18n = Translator(self.settings.get("language", "auto"))
        set_default_language(self.settings.get("language", "auto"))

        self.setWindowTitle(APP_NAME)
        self.resize(1140, 760)
        self.setMinimumSize(900, 620)

        self.themes: list[dict] = []
        self.current_id: str = self.settings.get("active_theme", "")
        self._quitting = False
        self._populating_list = False
        self._syncing_toggles = False
        self._next_random_ts: float = 0.0
        self._start_hidden = start_hidden

        self.de_name, self.display_proto = session_display_info()
        self.tray_supported, self.tray_status_msg = detect_gnome_tray_support()

        self._background_tasks: list[_BackgroundTask] = []
        self._scan_running = False
        self._pending_refresh_after = None
        self._last_label_texts: dict[int, str] = {}
        self._thumb_signals = _ThumbnailPrimeSignals(self)
        self._thumb_signals.primed.connect(self._on_thumbnail_primed)
        self._thumb_pool = QThreadPool(self)
        self._thumb_pool.setMaxThreadCount(2)

        self.timer = QTimer(self)
        self.timer.setSingleShot(True)
        self.timer.timeout.connect(self._on_scheduled_shuffle)
        self._schedule_fired_key = ""
        self._schedule_ticker = QTimer(self)
        self._schedule_ticker.setInterval(15000)
        self._schedule_ticker.timeout.connect(self._check_schedule_and_idle)
        self._schedule_ticker.start()

        self.countdown_ticker = QTimer(self)
        self.countdown_ticker.setInterval(1000)
        self.countdown_ticker.timeout.connect(self._tick_countdown)
        self.countdown_ticker.start()

        self.build_ui()
        self.setup_ipc_server()
        self.setup_tray()
        self._sync_system_toggles()
        self.refresh()
        self.restore_schedule()

        self.shortcut = QShortcut(QKeySequence(self.settings.get("hotkey", "Ctrl+Alt+R")), self)
        self.shortcut.setContext(Qt.ShortcutContext.ApplicationShortcut)
        self.shortcut.activated.connect(self.randomize)
        self._blz_guide_dialog = None
        QTimer.singleShot(600, self._maybe_show_blz_guide_first_run)

    def tr_key(self, key: str, **kwargs) -> str:
        return self.i18n.tr(key, **kwargs)

    def _t(self, key: str, fallback: str, **kwargs) -> str:
        res = self.tr_key(key, **kwargs)
        if res == key:
            return fallback.format(**kwargs) if kwargs else fallback
        return res

    def save_settings(self) -> None:
        save_settings_file(self.settings)

    # --- Toast / banner feedback ---
    def show_toast(self, message: str, kind: str = "success", timeout_ms: int = 4500) -> None:
        if not hasattr(self, "toast_bar"):
            self.statusBar().showMessage(message, timeout_ms)
            return
        self.toast_bar.setProperty("kind", kind)
        self.toast_bar.style().unpolish(self.toast_bar)
        self.toast_bar.style().polish(self.toast_bar)
        self.toast_lbl.setText(message)
        self.toast_bar.setVisible(True)
        self._toast_timer.start(timeout_ms)
        self.statusBar().showMessage(message, timeout_ms)

    def hide_toast(self) -> None:
        if hasattr(self, "toast_bar"):
            self.toast_bar.setVisible(False)
        if hasattr(self, "_toast_timer"):
            self._toast_timer.stop()

    def _set_label_if_changed(self, label, text: str) -> None:
        """Set label text only when changed (ticker-friendly, avoids relayout)."""
        key = id(label)
        if self._last_label_texts.get(key) != text:
            self._last_label_texts[key] = text
            label.setText(text)

    # --- Shuffle mode UI sync ---
    # --- Trigger situations (Cursor Shuffle 2.1) ---
    def _collect_triggers(self) -> list[str]:
        if not hasattr(self, "trigger_checks"):
            return sanitize_triggers(self.settings.get("shuffle_triggers"))
        return [tid for tid in TRIGGER_IDS if self.trigger_checks[tid].isChecked()]

    def _preview_settings(self) -> dict:
        """Settings-shaped dict reflecting the *unsaved* checkbox states."""
        cfg = dict(self.settings)
        cfg["shuffle_triggers"] = self._collect_triggers()
        if hasattr(self, "interval"):
            cfg["interval_minutes"] = self.interval.value()
        if hasattr(self, "clicks_per_shuffle"):
            cfg["clicks_per_shuffle"] = self.clicks_per_shuffle.value()
        return cfg

    def _sync_mouse_listener(self, enabled: bool) -> None:
        if enabled:
            self._mouse_listener.start()
        else:
            self._mouse_listener.stop()

    def _on_global_mouse_click(self) -> None:
        if hasattr(self, "trigger_checks") and self.trigger_checks.get("clicks") and self.trigger_checks["clicks"].isChecked():
            self.randomize(trigger="manual")

    def _on_triggers_changed(self, _on: bool = False) -> None:
        """Live-preview: enable dependent controls + flag conflicting situations."""
        if not hasattr(self, "trigger_checks"):
            return
        on = {tid: chk.isChecked() for tid, chk in self.trigger_checks.items()}
        if hasattr(self, "interval"):
            self.interval.setEnabled(on.get("timer", False))
        if hasattr(self, "clicks_per_shuffle"):
            self.clicks_per_shuffle.setEnabled(on.get("clicks", False))
            counter = int(self.settings.get("shuffle_click_counter", 0) or 0)
            self.click_counter_lbl.setText(
                f"{counter}/{self.clicks_per_shuffle.value()}" if on.get("clicks") else ""
            )
        self._sync_mouse_listener(on.get("clicks", False))
        if hasattr(self, "schedule_times_edit"):
            self.schedule_times_edit.setEnabled(on.get("schedule", False))
        if hasattr(self, "idle_minutes_spin"):
            self.idle_minutes_spin.setEnabled(on.get("idle", False))
        if hasattr(self, "startup_delay_spin"):
            self.startup_delay_spin.setEnabled(on.get("startup", False))
        if hasattr(self, "per_role_percent_spin"):
            self.per_role_percent_spin.setEnabled(on.get("per_role", False))
        if hasattr(self, "per_role_avoid_check"):
            self.per_role_avoid_check.setEnabled(on.get("per_role", False))
        if hasattr(self, "reset_on_manual_check"):
            self.reset_on_manual_check.setEnabled(on.get("timer", False))
        conflicts = detect_conflicts(self._preview_settings())
        flagged: set[str] = set()
        for entry in conflicts:
            flagged.update(entry["triggers"])
        for tid, chk in self.trigger_checks.items():
            chk.setText(self.tr_key(f"trig_{tid}") + (" \u26a0" if tid in flagged else ""))
        if hasattr(self, "conflict_lbl"):
            lines = [self.tr_key(c["key"]) for c in conflicts]
            self.conflict_lbl.setText("\n".join(lines))
            self.conflict_lbl.setVisible(bool(lines))

    def _on_shuffle_mode_changed(self, _index: int = -1) -> None:
        """Back-compat alias (2.0 name) for the trigger preview handler."""
        self._on_triggers_changed()

    def _arm_timer(self) -> None:
        """(Re)arm the single-shot interval timer from settings + last rotation."""
        if "timer" not in sanitize_triggers(self.settings.get("shuffle_triggers")):
            self.timer.stop()
            self._next_random_ts = 0.0
            return
        minutes = max(1, int(self.settings.get("interval_minutes", 30) or 30))
        interval_sec = minutes * 60
        last_ts = float(self.settings.get("last_random_at", 0.0) or 0.0)
        elapsed = time.time() - last_ts if last_ts > 0 else 0.0
        rem_sec = (
            max(5.0, interval_sec - elapsed)
            if 0 < elapsed < interval_sec
            else float(interval_sec)
        )
        self.timer.start(int(rem_sec * 1000))
        self._next_random_ts = time.time() + rem_sec

    def _on_scheduled_shuffle(self) -> None:
        """Interval-timer rotation (the 'timer' trigger situation)."""
        self.randomize(trigger="timer")
        self._arm_timer()

    def _check_schedule_and_idle(self) -> None:
        """15 s ticker for the 'schedule' and 'idle' trigger situations."""
        triggers = sanitize_triggers(self.settings.get("shuffle_triggers"))
        if "schedule" in triggers:
            from datetime import datetime

            now = datetime.now()
            if (now.hour, now.minute) in parse_schedule_times(self.settings.get("schedule_times")):
                key = now.strftime("%Y-%m-%d %H:%M")
                if key != self._schedule_fired_key:
                    self._schedule_fired_key = key
                    self.randomize(trigger="schedule")
        if "idle" in triggers:
            secs = idle_seconds()
            idle_needed = max(1, int(self.settings.get("idle_minutes", 5) or 5)) * 60
            if secs is not None and secs >= idle_needed:
                self.randomize(trigger="idle")

    # --- Background task plumbing (scan / import / convert) ---
    def _run_background_with_progress(self, title: str, fn, on_done, on_cancelled=None, on_failed=None):
        task = _BackgroundTask(fn, self)
        self._background_tasks.append(task)
        dialog = QProgressDialog(title, self.tr_key("btn_cancel"), 0, 100, self)
        dialog.setWindowTitle(title)
        dialog.setModal(True)
        dialog.setMinimumDuration(0)
        dialog.setAutoClose(False)
        dialog.setValue(0)
        dialog.setLabelText(title)
        dialog.show()

        def _cleanup():
            dialog.close()
            dialog.deleteLater()
            if task in self._background_tasks:
                self._background_tasks.remove(task)

        def _on_progress(pct: int, message: str) -> None:
            dialog.setValue(max(0, min(100, pct)))
            if message:
                dialog.setLabelText(message)

        def _on_succeeded(result) -> None:
            _cleanup()
            on_done(result)

        def _on_failed(message: str) -> None:
            _cleanup()
            if on_failed is not None:
                on_failed(message)
            else:
                QMessageBox.critical(self, APP_NAME, message)

        def _on_cancelled() -> None:
            _cleanup()
            if on_cancelled is not None:
                on_cancelled()
            else:
                self.show_toast(self.tr_key("import_windows_cancelled"), kind="info")

        task.progressChanged.connect(_on_progress)
        task.succeeded.connect(_on_succeeded)
        task.failed.connect(_on_failed)
        task.cancelled.connect(_on_cancelled)
        dialog.canceled.connect(task.request_cancel)
        task.start()
        return task

    def _prime_thumbnails_async(self, themes: list[dict]) -> None:
        """Decode list thumbnails on worker threads; icons appear when ready."""
        count = 0
        for theme in themes:
            if count >= 48:
                break
            if get_thumbnail_if_cached(Path(theme["path"]), 26) is not None:
                continue
            self._thumb_pool.start(_ThumbnailPrimeTask(self._thumb_signals, Path(theme["path"]), 26))
            count += 1

    def _on_thumbnail_primed(self, theme_path: str) -> None:
        if not hasattr(self, "list"):
            return
        for i in range(self.list.count()):
            item = self.list.item(i)
            if str(item.data(Qt.ItemDataRole.UserRole + 4) or "") == theme_path:
                icon = get_thumbnail_if_cached(Path(theme_path), 26)
                if icon is not None and not icon.isNull():
                    item.setIcon(icon)
                break
        self.list.viewport().update()

    def _select_theme_by_id(self, theme_id: str) -> bool:
        for i in range(self.list.count()):
            if self.list.item(i).data(Qt.ItemDataRole.UserRole) == theme_id:
                self.list.setCurrentRow(i)
                return True
        return False

    def showEvent(self, event) -> None:
        super().showEvent(event)
        if hasattr(self, "countdown_ticker") and self.timer.isActive():
            self.countdown_ticker.setInterval(1000)

    def hideEvent(self, event) -> None:
        super().hideEvent(event)
        if hasattr(self, "countdown_ticker") and self.countdown_ticker.isActive():
            # Hidden (tray/background): tick lazily to save CPU/battery.
            self.countdown_ticker.setInterval(5000)


    # --- Single-Instance IPC Server ---
    def setup_ipc_server(self) -> None:
        QLocalServer.removeServer(IPC_SERVER_NAME)
        self.ipc_server = QLocalServer(self)
        if self.ipc_server.listen(IPC_SERVER_NAME):
            self.ipc_server.newConnection.connect(self._on_ipc_connection)

    def _on_ipc_connection(self) -> None:
        while self.ipc_server.hasPendingConnections():
            sock = self.ipc_server.nextPendingConnection()
            if not sock:
                continue
            sock.waitForReadyRead(200)
            cmd = bytes(sock.readAll()).decode("utf-8", errors="replace").strip()
            reply = "OK"
            if cmd == "RANDOM":
                triggered = self.randomize(trigger="manual")
                if triggered:
                    reply = f"APPLIED:{self.current_id}"
                else:
                    reply = (
                        f"COUNTED:{int(self.settings.get('shuffle_click_counter', 0) or 0)}"
                        f"/{int(self.settings.get('clicks_per_shuffle', 5) or 5)}"
                    )
            elif cmd == "RANDOM_FORCE":
                self.randomize(trigger="timer")
                reply = f"APPLIED:{self.current_id}"
            elif cmd.startswith("APPLY:"):
                tid = cmd.split(":", 1)[1].strip()
                if tid:
                    self._apply_by_id(tid, show_dialog=False)
                    reply = f"APPLIED:{tid}"
            elif cmd.startswith("SIZE:"):
                raw_sz = cmd.split(":", 1)[1].strip()
                if raw_sz.isdigit():
                    clamped = max(16, min(64, int(raw_sz)))
                    self.size.setValue(clamped)
                    if self.current_id:
                        self._apply_by_id(self.current_id, show_dialog=False)
                    reply = f"SIZE:{clamped}"
            elif cmd.startswith("SETMODE:"):
                # Legacy 2.0 compat: an old mode id maps onto trigger situations.
                mode_id = cmd.split(":", 1)[1].strip()
                mapped = LEGACY_MODE_TO_TRIGGERS.get(mode_id)
                if mapped is not None:
                    self.settings["shuffle_triggers"] = list(mapped)
                    self.settings["random_enabled"] = "timer" in mapped
                    self.settings["shuffle_click_counter"] = 0
                    self.settings["shuffle_bag"] = []
                    self.save_settings()
                    self._arm_timer()
                    self._on_triggers_changed()
                    self._update_status_indicator()
                    reply = "TRIGGERS:" + ",".join(mapped)
                else:
                    reply = "ERROR:unknown-mode"
            elif cmd.startswith("SETTRIGGERS:"):
                raw = cmd.split(":", 1)[1].strip()
                wanted = sanitize_triggers([part.strip() for part in raw.split(",") if part.strip()])
                self.settings["shuffle_triggers"] = wanted
                self.settings["random_enabled"] = "timer" in wanted
                self.settings["random_on_start"] = "startup" in wanted
                self.save_settings()
                self._arm_timer()
                self._on_triggers_changed()
                self._update_status_indicator()
                reply = "TRIGGERS:" + ",".join(wanted)
            elif cmd.startswith("SETPIN:"):
                # SETPIN:<role>=<theme_id> to pin, SETPIN:<role>= to unpin.
                spec = cmd.split(":", 1)[1].strip()
                role, _, pin_theme = spec.partition("=")
                role, pin_theme = role.strip(), pin_theme.strip()
                pins = sanitize_pinned_roles(self.settings.get("pinned_roles"))
                if role not in CANONICAL_ROLES:
                    reply = "ERROR:unknown-role"
                elif pin_theme:
                    pins[role] = pin_theme
                    self.settings["pinned_roles"] = pins
                    self.save_settings()
                    self._rebuild_pin_combos()
                    self._on_triggers_changed()
                    reply = f"PIN:{role}={pin_theme}"
                else:
                    pins.pop(role, None)
                    self.settings["pinned_roles"] = pins
                    self.save_settings()
                    self._rebuild_pin_combos()
                    self._on_triggers_changed()
                    reply = f"UNPIN:{role}"
            elif cmd == "STATUS":
                bag_len = len(self.settings.get("shuffle_bag", []))
                trig_str = ",".join(sanitize_triggers(self.settings.get("shuffle_triggers"))) or "-"
                reply = (
                    f"THEME={self.current_id or 'none'} SIZE={self.size.value()} BAG={bag_len} "
                    f"AUTO={int(self.timer.isActive())} TRIGGERS={trig_str} "
                    f"CLICK={int(self.settings.get('shuffle_click_counter', 0) or 0)}"
                    f"/{int(self.settings.get('clicks_per_shuffle', 5) or 5)}"
                )
            elif cmd == "SHOW":
                self._restore_from_tray()
                reply = "SHOWN"
            sock.write(reply.encode("utf-8"))
            sock.flush()
            sock.disconnectFromServer()

    # --- UI Construction ---
    def build_ui(self) -> None:
        root_container = QWidget()
        root_vbox = QVBoxLayout(root_container)
        root_vbox.setContentsMargins(0, 0, 0, 0)
        root_vbox.setSpacing(0)
        self.setCentralWidget(root_container)

        header = QFrame()
        header.setObjectName("headerBar")
        hl = QHBoxLayout(header)
        hl.setContentsMargins(18, 10, 18, 10)
        hl.setSpacing(10)

        lbl_title = QLabel(APP_NAME)
        lbl_title.setObjectName("appTitle")

        hl.addWidget(lbl_title)
        hl.addStretch(1)

        switcher_frame = QFrame()
        switcher_frame.setObjectName("viewSwitcher")
        sw_layout = QHBoxLayout(switcher_frame)
        sw_layout.setContentsMargins(3, 3, 3, 3)
        sw_layout.setSpacing(3)

        self.view_group = QButtonGroup(self)
        self.view_group.setExclusive(True)
        tab_labels = (
            self.tr_key("tab_library"),
            self.tr_key("tab_automation"),
            self.tr_key("tab_about"),
        )
        for idx, text in enumerate(tab_labels):
            btn = QPushButton(text)
            btn.setObjectName("viewTabBtn")
            btn.setCheckable(True)
            btn.setChecked(idx == 0)
            self.view_group.addButton(btn, idx)
            sw_layout.addWidget(btn)

        hl.addWidget(switcher_frame)
        hl.addStretch(1)

        self.active_badge = QLabel(f"{self.tr_key('active_prefix')}: —")
        self.active_badge.setObjectName("activeBadge")

        hdr_rand_btn = QPushButton(self.tr_key("btn_random_now"))
        hdr_rand_btn.setObjectName("accentGhostBtn")
        hdr_rand_btn.clicked.connect(self.randomize)

        hl.addWidget(self.active_badge)
        hl.addWidget(hdr_rand_btn)
        root_vbox.addWidget(header)

        # Toast / banner feedback (apply & import success, per-click counts…)
        self.toast_bar = QFrame()
        self.toast_bar.setObjectName("toastBar")
        self.toast_bar.setProperty("kind", "success")
        toast_layout = QHBoxLayout(self.toast_bar)
        toast_layout.setContentsMargins(4, 2, 4, 2)
        toast_layout.setSpacing(4)
        self.toast_lbl = QLabel("")
        self.toast_lbl.setObjectName("toastText")
        self.toast_lbl.setWordWrap(True)
        self.toast_close_btn = QPushButton("\u00d7")
        self.toast_close_btn.setObjectName("toastCloseBtn")
        self.toast_close_btn.setToolTip("Dismiss")
        self.toast_close_btn.clicked.connect(self.hide_toast)
        toast_layout.addWidget(self.toast_lbl, 1)
        toast_layout.addWidget(self.toast_close_btn)
        self.toast_bar.setVisible(False)
        self._toast_timer = QTimer(self)
        self._toast_timer.setSingleShot(True)
        self._toast_timer.timeout.connect(self.hide_toast)
        root_vbox.addWidget(self.toast_bar)

        self.pages = QStackedWidget()
        root_vbox.addWidget(self.pages, 1)

        # === PAGE 1: LIBRARY ===
        home = QWidget()
        home_layout = QHBoxLayout(home)
        home_layout.setContentsMargins(0, 0, 0, 0)
        home_layout.setSpacing(0)

        sidebar = QFrame()
        sidebar.setObjectName("sidebarPanel")
        sidebar.setMinimumWidth(340)
        sidebar.setMaximumWidth(400)
        left = QVBoxLayout(sidebar)
        left.setContentsMargins(16, 16, 16, 14)
        left.setSpacing(10)

        lib_heading = _make_section_title(self._t("library_heading", "Theme Library"))
        left.addWidget(lib_heading)

        filter_row = QHBoxLayout()
        filter_row.setSpacing(8)
        self.search = QLineEdit()
        self.search.setPlaceholderText(self.tr_key("search_placeholder"))
        self.search.setClearButtonEnabled(True)
        self.search.textChanged.connect(self.filter_themes)

        self.source_filter = QComboBox()
        self.source_filter.addItems(
            [
                self.tr_key("filter_all"),
                self.tr_key("filter_user"),
                self.tr_key("filter_system"),
                self.tr_key("filter_pool"),
            ]
        )
        self.source_filter.currentIndexChanged.connect(lambda _: self.filter_themes(self.search.text()))
        filter_row.addWidget(self.search, 3)
        filter_row.addWidget(self.source_filter, 2)
        left.addLayout(filter_row)

        self.list = ThemeLibraryList()
        self.list.setItemDelegate(ThemeItemDelegate(self.list))
        self.list.setIconSize(QSize(26, 26))
        self.list.setSpacing(2)
        self.list.currentItemChanged.connect(self.show_details)
        self.list.itemChanged.connect(self._on_list_item_checked)
        self.list.itemDoubleClicked.connect(lambda _: self.apply_selected())
        left.addWidget(self.list, 1)

        row1 = QHBoxLayout()
        row1.setSpacing(8)
        btn_import = QPushButton(f"+ {self.tr_key('btn_import')}")
        btn_import.setObjectName("accentGhostBtn")
        import_menu = QMenu(btn_import)
        act_import_archive = QAction(self.tr_key("act_import_archive"), self)
        act_import_archive.triggered.connect(self.import_pack_archive)
        act_import_folder = QAction(self.tr_key("act_import_folder"), self)
        act_import_folder.triggered.connect(self.import_pack_folder)
        act_import_windows_zip = QAction(self.tr_key("act_import_windows_zip"), self)
        act_import_windows_zip.triggered.connect(
            lambda _checked=False: self.import_windows_pack(kind="zip")
        )
        act_import_windows_folder = QAction(self.tr_key("act_import_windows_folder"), self)
        act_import_windows_folder.triggered.connect(
            lambda _checked=False: self.import_windows_pack(kind="folder")
        )
        import_menu.addAction(act_import_archive)
        import_menu.addAction(act_import_folder)
        import_menu.addSeparator()
        import_menu.addAction(act_import_windows_zip)
        import_menu.addAction(act_import_windows_folder)
        import_menu.addSeparator()
        act_backup_create = QAction(self.tr_key("act_backup_create"), self)
        act_backup_create.triggered.connect(self.create_backup_archive)
        act_backup_restore = QAction(self.tr_key("act_backup_restore"), self)
        act_backup_restore.triggered.connect(self.restore_backup_archive)
        import_menu.addAction(act_backup_create)
        import_menu.addAction(act_backup_restore)
        import_menu.addSeparator()
        act_blz_guide = QAction(self.tr_key("blz_guide_menu"), self)
        act_blz_guide.triggered.connect(lambda _checked=False: self.show_blz_guide())
        import_menu.addAction(act_blz_guide)
        btn_import.setMenu(import_menu)

        btn_refresh = QPushButton(self.tr_key("btn_refresh"))
        btn_refresh.clicked.connect(self.refresh)

        btn_pool = QPushButton(self.tr_key("btn_pool_menu"))
        pool_menu = QMenu(btn_pool)
        act_check_user = QAction(self.tr_key("btn_select_all_user"), self)
        act_check_user.triggered.connect(self._select_all_user_in_pool)
        act_uncheck_all = QAction(self.tr_key("btn_uncheck_all"), self)
        act_uncheck_all.triggered.connect(self._clear_all_in_pool)
        pool_menu.addAction(act_check_user)
        pool_menu.addAction(act_uncheck_all)
        btn_pool.setMenu(pool_menu)

        row1.addWidget(btn_import, 2)
        row1.addWidget(btn_refresh, 1)
        row1.addWidget(btn_pool, 1)
        left.addLayout(row1)

        home_layout.addWidget(sidebar)

        right_wrap = QWidget()
        right = QVBoxLayout(right_wrap)
        right.setContentsMargins(20, 16, 20, 14)
        right.setSpacing(14)

        header_block = QVBoxLayout()
        header_block.setSpacing(4)

        title_row = QHBoxLayout()
        title_row.setSpacing(8)
        self.title = QLabel(self.tr_key("select_pack_title"))
        self.title.setStyleSheet("font-size: 20px; font-weight: 700; color: #f8fafc;")
        self.btn_pack_info = _make_info_btn("Pack metadata & file path", self._show_pack_details_dialog)
        self.btn_pack_info.setEnabled(False)
        title_row.addWidget(self.title, 1)
        title_row.addWidget(self.btn_pack_info)
        header_block.addLayout(title_row)

        self.info = QLabel(self.tr_key("scan_hint"))
        self.info.setWordWrap(True)
        self.info.setStyleSheet("color: #8b94a5; font-size: 12px;")
        header_block.addWidget(self.info)

        pack_actions = QHBoxLayout()
        pack_actions.setSpacing(8)
        pack_actions.setContentsMargins(0, 6, 0, 0)
        self.btn_open_dir = QPushButton(self.tr_key("btn_open_dir"))
        self.btn_open_dir.setStyleSheet("padding: 5px 11px; font-size: 12px;")
        self.btn_open_dir.clicked.connect(self.open_selected_folder)

        self.btn_rename = QPushButton(self.tr_key("btn_rename"))
        self.btn_rename.setStyleSheet("padding: 5px 11px; font-size: 12px;")
        self.btn_rename.clicked.connect(self.rename_pack)

        self.btn_export = QPushButton(self.tr_key("btn_export"))
        self.btn_export.setStyleSheet("padding: 5px 11px; font-size: 12px;")
        self.btn_export.clicked.connect(self.export_pack)

        self.btn_delete = QPushButton(self.tr_key("btn_delete"))
        self.btn_delete.setObjectName("dangerBtn")
        self.btn_delete.setStyleSheet("padding: 5px 11px; font-size: 12px;")
        self.btn_delete.clicked.connect(self.delete_pack)

        for b in (self.btn_open_dir, self.btn_rename, self.btn_export, self.btn_delete):
            pack_actions.addWidget(b)
        pack_actions.addStretch()
        header_block.addLayout(pack_actions)
        right.addLayout(header_block)

        self.preview = CursorPreviewWidget(
            self.i18n, inherit_enabled=bool(self.settings.get("preview_inherit_parent", True))
        )
        self.preview.inherit_toggle.toggled.connect(self._on_preview_inherit_saved)
        self.preview.mappingChanged.connect(self._on_cursor_mapping_changed)
        self.preview.restoreRequested.connect(self._on_restore_cursor_mappings)
        right.addWidget(self.preview, 1)

        size_card = _make_card()
        size_vbox = QVBoxLayout(size_card)
        size_vbox.setContentsMargins(16, 13, 16, 13)
        size_vbox.setSpacing(10)

        size_hdr = QHBoxLayout()
        self.size_title_lbl = _make_section_title(self._format_size_title(int(self.settings.get("size", 24))))
        self.instant_size_chk = QCheckBox(self.tr_key("chk_instant_size"))
        self.instant_size_chk.setStyleSheet("font-size: 12px; color: #9ca3af;")
        self.instant_size_chk.setChecked(bool(self.settings.get("instant_size_apply", True)))
        self.instant_size_chk.toggled.connect(self._on_instant_size_toggled)
        size_hdr.addWidget(self.size_title_lbl)
        size_hdr.addStretch()
        size_hdr.addWidget(self.instant_size_chk)
        size_vbox.addLayout(size_hdr)

        self.size = QSlider(Qt.Orientation.Horizontal)
        self.size.setRange(16, 64)
        self.size.setTickInterval(8)
        self.size.setValue(int(self.settings.get("size", 24)))
        self.size.valueChanged.connect(self._on_size_changed)
        self.size.sliderReleased.connect(self._on_size_released)
        size_vbox.addWidget(self.size)

        preset_row = QHBoxLayout()
        preset_row.setSpacing(6)
        self._preset_buttons: dict[int, QPushButton] = {}
        for px_val, label in ((16, "16px"), (24, "24px"), (32, "32px (Default)"), (48, "48px"), (64, "64px")):
            pbtn = QPushButton(label)
            pbtn.setObjectName("presetBtn")
            pbtn.setCheckable(True)
            pbtn.setChecked(self.size.value() == px_val)
            pbtn.clicked.connect(lambda _checked=False, v=px_val: self._select_preset_size(v))
            self._preset_buttons[px_val] = pbtn
            preset_row.addWidget(pbtn)

        preset_row.addStretch()

        self.btn_apply_size = QPushButton(self.tr_key("btn_apply_size"))
        self.btn_apply_size.setStyleSheet("padding: 5px 12px; font-size: 12px;")
        self.btn_apply_size.clicked.connect(self._apply_current_size_now)
        preset_row.addWidget(self.btn_apply_size)
        size_vbox.addLayout(preset_row)

        right.addWidget(size_card)

        action_row = QHBoxLayout()
        action_row.setSpacing(10)
        self.library_summary_lbl = QLabel("0 packs found")
        self.library_summary_lbl.setObjectName("mutedText")

        hotkey_str = self.settings.get("hotkey", "Ctrl+Alt+R")
        self.random_btn = QPushButton(f"{self.tr_key('btn_random_now')} ({hotkey_str})")
        self.random_btn.setMinimumHeight(36)
        self.random_btn.clicked.connect(self.randomize)

        self.apply_btn = QPushButton(self.tr_key("btn_apply_selected"))
        self.apply_btn.setObjectName("primaryBtn")
        self.apply_btn.setMinimumHeight(36)
        self.apply_btn.clicked.connect(self.apply_selected)

        action_row.addWidget(self.library_summary_lbl)
        action_row.addStretch()
        action_row.addWidget(self.random_btn)
        action_row.addWidget(self.apply_btn)
        right.addLayout(action_row)

        home_layout.addWidget(right_wrap, 1)
        self.pages.addWidget(home)

        # === PAGE 2: AUTOMATION & SYSTEM INTEGRATION TOGGLES ===
        auto_scroll, auto_vbox = _make_clamped_scroll(760)

        auto_vbox.addWidget(_make_section_title(self.tr_key("grp_shuffle")))
        g_rand = _make_card()
        f_rand = QFormLayout(g_rand)
        f_rand.setContentsMargins(18, 16, 18, 16)
        f_rand.setSpacing(12)

        # --- Trigger situations (Cursor Shuffle 2.1) ---
        self.trigger_checks: dict[str, QCheckBox] = {}

        def _trig_row(trig_id: str, label_key: str) -> QCheckBox:
            chk = QCheckBox(self.tr_key(label_key))
            if trig_id in sanitize_triggers(self.settings.get("shuffle_triggers")):
                chk.setChecked(True)
            chk.toggled.connect(lambda _on, _tid=trig_id: self._on_triggers_changed())
            self.trigger_checks[trig_id] = chk
            return chk

        hint_lbl = QLabel(self.tr_key("lbl_triggers_hint"))
        hint_lbl.setObjectName("mutedText")
        hint_lbl.setWordWrap(True)

        interval_row = QHBoxLayout()
        interval_row.setSpacing(12)
        self.interval = QSpinBox()
        self.interval.setRange(1, 1440)
        self.interval.setSuffix(self.tr_key("suffix_minutes"))
        self.interval.setValue(max(1, int(self.settings.get("interval_minutes", 30))))
        self.interval.valueChanged.connect(lambda _v: self._on_triggers_changed())
        self.countdown_lbl = QLabel(self.tr_key("status_off"))
        self.countdown_lbl.setStyleSheet("color: #8cb8ea; font-weight: 600;")
        interval_row.addWidget(self.interval)
        interval_row.addWidget(self.countdown_lbl)
        interval_row.addStretch()

        clicks_row = QHBoxLayout()
        clicks_row.setSpacing(12)
        self.clicks_per_shuffle = QSpinBox()
        self.clicks_per_shuffle.setRange(1, 100)
        self.clicks_per_shuffle.setValue(max(1, int(self.settings.get("clicks_per_shuffle", 5))))
        self.clicks_per_shuffle.valueChanged.connect(lambda _v: self._on_triggers_changed())
        self.click_counter_lbl = QLabel("")
        self.click_counter_lbl.setObjectName("mutedText")
        self.clicks_unsupported_lbl = QLabel("")
        self.clicks_unsupported_lbl.setObjectName("mutedText")
        clicks_supported, _ = can_listen_global_mouse_clicks()
        if not clicks_supported:
            self.clicks_unsupported_lbl.setText(self.tr_key("clicks_unsupported_note"))
        clicks_row.addWidget(self.clicks_per_shuffle)
        clicks_row.addWidget(self.click_counter_lbl)
        clicks_row.addWidget(self.clicks_unsupported_lbl)
        clicks_row.addStretch()

        schedule_row = QHBoxLayout()
        schedule_row.setSpacing(12)
        self.schedule_times_edit = QLineEdit(str(self.settings.get("schedule_times", "08:00,12:00,18:00")))
        self.schedule_times_edit.setPlaceholderText("08:00,12:00,18:00")
        schedule_row.addWidget(self.schedule_times_edit, 1)

        idle_row = QHBoxLayout()
        idle_row.setSpacing(12)
        self.idle_minutes_spin = QSpinBox()
        self.idle_minutes_spin.setRange(1, 480)
        self.idle_minutes_spin.setSuffix(self.tr_key("suffix_minutes"))
        self.idle_minutes_spin.setValue(max(1, int(self.settings.get("idle_minutes", 5))))
        idle_row.addWidget(self.idle_minutes_spin)
        idle_row.addStretch()

        startup_delay_row = QHBoxLayout()
        startup_delay_row.setSpacing(12)
        self.startup_delay_spin = QSpinBox()
        self.startup_delay_spin.setRange(0, 60)
        self.startup_delay_spin.setSuffix(self.tr_key("suffix_seconds"))
        self.startup_delay_spin.setValue(
            max(0, min(60, int(self.settings.get("startup_delay_seconds", 1))))
        )
        startup_delay_row.addWidget(self.startup_delay_spin)
        startup_delay_row.addStretch()

        per_role_row = QHBoxLayout()
        per_role_row.setSpacing(12)
        self.per_role_percent_spin = QSpinBox()
        self.per_role_percent_spin.setRange(10, 100)
        self.per_role_percent_spin.setSuffix(" %")
        self.per_role_percent_spin.setValue(
            max(10, min(100, int(self.settings.get("per_role_random_percent", 100))))
        )
        per_role_row.addWidget(self.per_role_percent_spin)
        per_role_row.addStretch()

        self.per_role_avoid_check = QCheckBox(self.tr_key("chk_per_role_avoid_last"))
        self.per_role_avoid_check.setChecked(bool(self.settings.get("per_role_avoid_last", True)))

        cooldown_row = QHBoxLayout()
        cooldown_row.setSpacing(12)
        self.auto_cooldown_spin = QSpinBox()
        self.auto_cooldown_spin.setRange(0, 600)
        self.auto_cooldown_spin.setSuffix(self.tr_key("suffix_seconds"))
        self.auto_cooldown_spin.setValue(
            max(0, min(600, int(self.settings.get("auto_cooldown_seconds", 20))))
        )
        cooldown_row.addWidget(self.auto_cooldown_spin)
        cooldown_row.addStretch()

        self.conflict_lbl = QLabel("")
        self.conflict_lbl.setWordWrap(True)
        self.conflict_lbl.setStyleSheet("color: #e8a33d; font-weight: 600;")

        self.pool_mode_combo = QComboBox()
        self.pool_mode_combo.addItem(self.tr_key("pool_selected"), "selected")
        self.pool_mode_combo.addItem(self.tr_key("pool_user_only"), "user_only")
        self.pool_mode_combo.addItem(self.tr_key("pool_all"), "all")
        saved_mode = self.settings.get("random_pool_mode", "selected")
        idx_mode = self.pool_mode_combo.findData(saved_mode)
        if idx_mode >= 0:
            self.pool_mode_combo.setCurrentIndex(idx_mode)

        bag_row = QHBoxLayout()
        bag_row.setSpacing(10)
        self.bag_status_lbl = QLabel("Shuffle Bag: \u2014")
        self.bag_status_lbl.setObjectName("mutedText")
        btn_reset_bag = QPushButton(self.tr_key("btn_reset_bag"))
        btn_reset_bag.setStyleSheet("padding: 5px 12px; font-size: 12px;")
        btn_reset_bag.clicked.connect(self._reset_shuffle_bag)
        bag_row.addWidget(self.bag_status_lbl, 1)
        bag_row.addWidget(btn_reset_bag)

        self.reset_on_manual_check = QCheckBox(self.tr_key("chk_reset_manual"))
        self.reset_on_manual_check.setChecked(bool(self.settings.get("reset_timer_on_manual", True)))

        f_rand.addRow(hint_lbl)
        f_rand.addRow(_trig_row("timer", "trig_timer"))
        f_rand.addRow(self.tr_key("lbl_interval"), interval_row)
        f_rand.addRow(_trig_row("clicks", "trig_clicks"))
        f_rand.addRow(self.tr_key("lbl_clicks_per"), clicks_row)
        f_rand.addRow(_trig_row("startup", "trig_startup"))
        f_rand.addRow(self.tr_key("lbl_startup_delay"), startup_delay_row)
        f_rand.addRow(_trig_row("schedule", "trig_schedule"))
        f_rand.addRow(self.tr_key("lbl_schedule_times"), schedule_row)
        f_rand.addRow(_trig_row("per_role", "trig_per_role"))
        f_rand.addRow(self.tr_key("lbl_per_role_percent"), per_role_row)
        f_rand.addRow(self.per_role_avoid_check)
        idle_chk = _trig_row("idle", "trig_idle")
        f_rand.addRow(idle_chk)
        if not idle_supported():
            idle_chk.setChecked(False)
            idle_chk.setEnabled(False)
            idle_note = QLabel(self.tr_key("trig_idle_unavailable"))
            idle_note.setObjectName("mutedText")
            idle_note.setWordWrap(True)
            f_rand.addRow(idle_note)
        f_rand.addRow(self.tr_key("lbl_idle_minutes"), idle_row)
        f_rand.addRow(self.tr_key("lbl_cooldown"), cooldown_row)
        f_rand.addRow(self.conflict_lbl)
        f_rand.addRow(self.tr_key("lbl_pool_source"), self.pool_mode_combo)
        f_rand.addRow(self.tr_key("lbl_bag_progress"), bag_row)
        f_rand.addRow(self.reset_on_manual_check)
        auto_vbox.addWidget(g_rand)

        # --- Pin a fixed pack per cursor role ---
        auto_vbox.addWidget(_make_section_title(self.tr_key("grp_pin_roles")))
        g_pin = _make_card()
        f_pin = QFormLayout(g_pin)
        f_pin.setContentsMargins(18, 16, 18, 16)
        f_pin.setSpacing(12)
        pin_hint = QLabel(self.tr_key("lbl_pin_hint"))
        pin_hint.setObjectName("mutedText")
        pin_hint.setWordWrap(True)
        f_pin.addRow(pin_hint)
        pin_grid = QGridLayout()
        pin_grid.setHorizontalSpacing(12)
        pin_grid.setVerticalSpacing(6)
        pin_grid.addWidget(QLabel(self.tr_key("lbl_pin_role")), 0, 0)
        pin_grid.addWidget(QLabel(self.tr_key("lbl_pin_theme")), 0, 1)
        self.pin_combos: dict[str, QComboBox] = {}
        self._populating_pins = False
        for row_idx, role in enumerate(CANONICAL_ROLES, start=1):
            pin_grid.addWidget(QLabel(role), row_idx, 0)
            combo = QComboBox()
            combo.currentIndexChanged.connect(lambda _i, _r=role: self._on_pin_changed(_r))
            self.pin_combos[role] = combo
            pin_grid.addWidget(combo, row_idx, 1)
        pin_grid.setColumnStretch(1, 1)
        pin_widget = QWidget()
        pin_widget.setLayout(pin_grid)
        f_pin.addRow(pin_widget)
        auto_vbox.addWidget(g_pin)

        self._on_triggers_changed()

        auto_vbox.addWidget(_make_section_title(self.tr_key("grp_toggles")))
        g_toggles = _make_card()
        f_toggles = QFormLayout(g_toggles)
        f_toggles.setContentsMargins(18, 16, 18, 16)
        f_toggles.setSpacing(12)

        self.autostart_toggle = QCheckBox(self.tr_key("chk_autostart"))
        self.autostart_toggle.toggled.connect(self._on_autostart_toggled)

        self.gnome_shortcut_toggle = QCheckBox(self.tr_key("chk_global_shortcut"))
        self.gnome_shortcut_toggle.toggled.connect(self._on_gnome_shortcut_toggled)

        gnome_sc_row = QHBoxLayout()
        gnome_sc_row.setSpacing(8)
        self.gnome_accel = QLineEdit(self.settings.get("gnome_shortcut", "<Primary><Alt>r"))
        self.gnome_accel.setPlaceholderText("<Primary><Alt>r")
        btn_update_gnome = QPushButton(self.tr_key("btn_update_accel"))
        btn_update_gnome.setObjectName("accentGhostBtn")
        btn_update_gnome.clicked.connect(self._on_update_gnome_accel)
        gnome_sc_row.addWidget(self.gnome_accel, 1)
        gnome_sc_row.addWidget(btn_update_gnome)

        self.flatpak_override_toggle = QCheckBox(self.tr_key("chk_flatpak_override"))
        self.flatpak_override_toggle.setEnabled(is_flatpak_override_supported())
        self.flatpak_override_toggle.toggled.connect(self._on_flatpak_override_toggled)

        self.hotkey = QLineEdit(self.settings.get("hotkey", "Ctrl+Alt+R"))
        self.hotkey.setPlaceholderText("Ctrl+Alt+R")

        cli_row = QHBoxLayout()
        cli_row.setSpacing(8)
        cli_hint = QLineEdit(build_cli_command("--random"))
        cli_hint.setReadOnly(True)
        cli_hint.setStyleSheet("color: #8b94a5; font-family: monospace; font-size: 12px;")
        self.btn_desktop_launcher = QPushButton(self.tr_key("btn_install_desktop"))
        self.btn_desktop_launcher.setVisible(not IS_FLATPAK)
        self.btn_desktop_launcher.clicked.connect(self._on_toggle_desktop_launcher)
        cli_row.addWidget(cli_hint, 1)
        cli_row.addWidget(self.btn_desktop_launcher)

        f_toggles.addRow(self.autostart_toggle)
        f_toggles.addRow(self.gnome_shortcut_toggle)
        f_toggles.addRow(self.tr_key("lbl_gnome_accel"), gnome_sc_row)
        f_toggles.addRow(self.flatpak_override_toggle)
        f_toggles.addRow(self.tr_key("lbl_app_hotkey"), self.hotkey)
        f_toggles.addRow(self.tr_key("lbl_cli_cmd"), cli_row)
        auto_vbox.addWidget(g_toggles)

        auto_vbox.addWidget(_make_section_title(self.tr_key("grp_tray")))
        g_tray = _make_card()
        f_tray = QFormLayout(g_tray)
        f_tray.setContentsMargins(18, 16, 18, 16)
        f_tray.setSpacing(12)

        tray_info = QLabel(f"{self.tr_key('lbl_tray_status')}: {self.tray_status_msg}")
        tray_info.setStyleSheet("color: #54b882;" if self.tray_supported else "color: #d8b46c;")

        self.close_behavior_combo = QComboBox()
        self.close_behavior_combo.addItem(self.tr_key("close_auto"), "auto")
        self.close_behavior_combo.addItem(self.tr_key("close_tray"), "tray")
        self.close_behavior_combo.addItem(self.tr_key("close_minimize"), "minimize")
        self.close_behavior_combo.addItem(self.tr_key("close_quit"), "quit")
        cb_idx = self.close_behavior_combo.findData(self.settings.get("close_behavior", "auto"))
        if cb_idx >= 0:
            self.close_behavior_combo.setCurrentIndex(cb_idx)

        self.lang_combo = QComboBox()
        self.lang_combo.addItem(self.tr_key("lang_auto"), "auto")
        self.lang_combo.addItem("Tiếng Việt", "vi")
        self.lang_combo.addItem("English", "en")
        l_idx = self.lang_combo.findData(self.settings.get("language", "auto"))
        if l_idx >= 0:
            self.lang_combo.setCurrentIndex(l_idx)

        f_tray.addRow(tray_info)
        f_tray.addRow(self.tr_key("lbl_close_action"), self.close_behavior_combo)
        f_tray.addRow(self.tr_key("lbl_language"), self.lang_combo)
        auto_vbox.addWidget(g_tray)

        save_row = QHBoxLayout()
        save_btn = QPushButton(self.tr_key("btn_save_all"))
        save_btn.setObjectName("primaryBtn")
        save_btn.setMinimumHeight(36)
        save_btn.clicked.connect(self.save_preferences)
        save_row.addStretch()
        save_row.addWidget(save_btn)
        auto_vbox.addLayout(save_row)
        auto_vbox.addStretch()

        self.pages.addWidget(auto_scroll)

        # === PAGE 3: ABOUT & DIAGNOSTICS ===
        about_scroll, al = _make_clamped_scroll(760)

        hero = QWidget()
        hero_vbox = QVBoxLayout(hero)
        hero_vbox.setContentsMargins(0, 6, 0, 6)
        hero_vbox.setSpacing(6)
        hero_vbox.setAlignment(Qt.AlignmentFlag.AlignCenter)

        h_about = QLabel(APP_NAME)
        h_about.setAlignment(Qt.AlignmentFlag.AlignCenter)
        h_about.setStyleSheet("font-size: 20px; font-weight: 700; color: #f8fafc;")
        hero_vbox.addWidget(h_about)

        ver_pill = QLabel(f"v{APP_VERSION}  ·  {APP_ID}")
        ver_pill.setObjectName("versionPill")
        ver_pill.setAlignment(Qt.AlignmentFlag.AlignCenter)
        hero_vbox.addWidget(ver_pill, alignment=Qt.AlignmentFlag.AlignCenter)

        sub_about = QLabel(self.tr_key("app_subtitle"))
        sub_about.setObjectName("mutedText")
        sub_about.setAlignment(Qt.AlignmentFlag.AlignCenter)
        hero_vbox.addWidget(sub_about)
        al.addWidget(hero)

        al.addWidget(_make_section_title(self.tr_key("about_diag_title")))
        diag_box = _make_card()
        df = QFormLayout(diag_box)
        df.setContentsMargins(18, 16, 18, 16)
        df.setSpacing(10)
        df.addRow(self.tr_key("about_diag_distro"), QLabel(distro_label()))
        df.addRow(self.tr_key("about_diag_desktop"), QLabel(f"{self.de_name} ({self.display_proto})"))
        df.addRow(
            self.tr_key("about_diag_flatpak"),
            QLabel(self.tr_key("about_flatpak_active") if IS_FLATPAK else self.tr_key("about_host_native")),
        )
        df.addRow(self.tr_key("about_diag_tray"), QLabel(self.tray_status_msg))
        df.addRow(self.tr_key("about_diag_user_dirs"), QLabel(", ".join(str(path) for path in get_user_theme_dirs())))
        df.addRow(self.tr_key("about_diag_system_dirs"), QLabel(", ".join(str(p) for p in get_system_theme_dirs())))
        df.addRow(self.tr_key("about_diag_config"), QLabel(str(CONFIG_FILE)))
        al.addWidget(diag_box)

        how_row = QHBoxLayout()
        btn_how = QPushButton(self.tr_key("how_it_works_btn"))
        btn_how.clicked.connect(self._show_how_it_works_dialog)
        how_row.addStretch()
        how_row.addWidget(btn_how)
        how_row.addStretch()
        al.addLayout(how_row)
        al.addStretch()
        self.pages.addWidget(about_scroll)

        self.status_left_lbl = QLabel()
        self.status_left_lbl.setStyleSheet("color: #9ca3af;")
        self.statusBar().addWidget(self.status_left_lbl, 1)

        self.status_right_lbl = QLabel()
        self.status_right_lbl.setStyleSheet("color: #7c8596;")
        self.statusBar().addPermanentWidget(self.status_right_lbl)

        self._update_status_indicator()
        self.view_group.idClicked.connect(self._on_view_switched)

    def _on_view_switched(self, idx: int) -> None:
        self.pages.setCurrentIndex(idx)
        self._sync_system_toggles()

    # --- 2-Way System Toggle Sync & Handlers ---
    def _sync_system_toggles(self) -> None:
        self._syncing_toggles = True
        try:
            self.autostart_toggle.setChecked(is_autostart_enabled())
            self.gnome_shortcut_toggle.setChecked(is_gnome_shortcut_registered())
            if is_flatpak_override_supported():
                self.flatpak_override_toggle.setChecked(is_flatpak_cursor_override_enabled())
            if not IS_FLATPAK:
                installed = is_desktop_launcher_installed()
                self.btn_desktop_launcher.setText(
                    self.tr_key("btn_remove_desktop") if installed else self.tr_key("btn_install_desktop")
                )
        finally:
            self._syncing_toggles = False
        self._update_status_indicator()

    def _on_autostart_toggled(self, checked: bool) -> None:
        if self._syncing_toggles:
            return
        ok, msg = set_autostart_enabled(checked)
        self.statusBar().showMessage(msg, 4500)
        if not ok:
            self._syncing_toggles = True
            self.autostart_toggle.setChecked(not checked)
            self._syncing_toggles = False
            QMessageBox.warning(self, APP_NAME, msg)
        self._update_status_indicator()

    def _on_gnome_shortcut_toggled(self, checked: bool) -> None:
        if self._syncing_toggles:
            return
        if checked:
            accel = self.gnome_accel.text().strip() or "<Primary><Alt>r"
            self.settings["gnome_shortcut"] = accel
            self.save_settings()
            ok, msg = register_gnome_custom_shortcut(accel)
        else:
            ok, msg = unregister_gnome_custom_shortcut()
        self.statusBar().showMessage(msg, 4500)
        if not ok:
            self._syncing_toggles = True
            self.gnome_shortcut_toggle.setChecked(not checked)
            self._syncing_toggles = False
            QMessageBox.warning(self, APP_NAME, msg)

    def _on_update_gnome_accel(self) -> None:
        accel = self.gnome_accel.text().strip() or "<Primary><Alt>r"
        self.settings["gnome_shortcut"] = accel
        self.save_settings()
        ok, msg = register_gnome_custom_shortcut(accel)
        if ok:
            self._syncing_toggles = True
            self.gnome_shortcut_toggle.setChecked(True)
            self._syncing_toggles = False
            QMessageBox.information(self, APP_NAME, msg)
        else:
            QMessageBox.warning(self, APP_NAME, msg)

    def _on_flatpak_override_toggled(self, checked: bool) -> None:
        if self._syncing_toggles:
            return
        ok, msg = set_flatpak_cursor_override(checked)
        self.statusBar().showMessage(msg, 4500)
        if not ok:
            self._syncing_toggles = True
            self.flatpak_override_toggle.setChecked(not checked)
            self._syncing_toggles = False
            QMessageBox.warning(self, APP_NAME, msg)

    def _on_toggle_desktop_launcher(self) -> None:
        currently = is_desktop_launcher_installed()
        ok, msg = set_desktop_launcher_installed(not currently)
        self._sync_system_toggles()
        if ok:
            QMessageBox.information(self, APP_NAME, msg)
        else:
            QMessageBox.warning(self, APP_NAME, msg)

    def _on_preview_inherit_saved(self, checked: bool) -> None:
        self.settings["preview_inherit_parent"] = checked
        self.save_settings()

    def _cursor_mappings_for(self, theme_id: str) -> dict[str, str]:
        all_mappings = self.settings.get("cursor_mappings", {})
        if not isinstance(all_mappings, dict):
            return {}
        mappings = all_mappings.get(theme_id, {})
        if not isinstance(mappings, dict):
            return {}
        return {
            target: source
            for target, source in mappings.items()
            if isinstance(target, str) and isinstance(source, str)
        }

    def _on_cursor_mapping_changed(self, target: str, source: str) -> None:
        theme = self.selected()
        if theme is None:
            return
        all_mappings = self.settings.setdefault("cursor_mappings", {})
        if not isinstance(all_mappings, dict):
            all_mappings = {}
            self.settings["cursor_mappings"] = all_mappings
        mappings = all_mappings.setdefault(theme["id"], {})
        if not isinstance(mappings, dict):
            mappings = {}
            all_mappings[theme["id"]] = mappings
        if target == source:
            mappings.pop(target, None)
        else:
            mappings[target] = source
        if not mappings:
            all_mappings.pop(theme["id"], None)
        self.save_settings()
        self.statusBar().showMessage(self.tr_key("preview_mapping_pending"), 4000)

    def _on_restore_cursor_mappings(self) -> None:
        theme = self.selected()
        if theme is None:
            return
        all_mappings = self.settings.get("cursor_mappings", {})
        if isinstance(all_mappings, dict):
            all_mappings.pop(theme["id"], None)
        self.save_settings()
        self._apply_by_id(theme["id"], show_dialog=False)

    def _on_instant_size_toggled(self, checked: bool) -> None:
        self.settings["instant_size_apply"] = checked
        self.save_settings()

    # --- Size & Status Helpers ---
    def _format_size_title(self, px: int) -> str:
        if px <= 24:
            scale = "Compact"
        elif px <= 36:
            scale = "Standard"
        elif px <= 48:
            scale = "Large"
        else:
            scale = "Extra Large"
        return f"{self.tr_key('size_group')}: {px} px ({scale})"

    def _sync_preset_buttons(self, px: int) -> None:
        for val, btn in self._preset_buttons.items():
            btn.setChecked(val == px)

    def _select_preset_size(self, px: int) -> None:
        self.size.setValue(px)
        self._sync_preset_buttons(px)
        if self.settings.get("instant_size_apply", True):
            self._apply_current_size_now()

    def _on_size_changed(self, value: int) -> None:
        self.size_title_lbl.setText(self._format_size_title(value))
        self._sync_preset_buttons(value)
        t = self.selected()
        if t:
            self.preview.load_theme(Path(t["path"]), value, self._cursor_mappings_for(t["id"]))

    def _on_size_released(self) -> None:
        if self.settings.get("instant_size_apply", True):
            self._apply_current_size_now()

    def _apply_current_size_now(self) -> None:
        target_id = self.current_id
        if not target_id:
            t = self.selected()
            if t:
                target_id = t["id"]
        if target_id:
            custom_base_id = (
                self.settings.get("custom_cursor_base_id", "")
                if target_id == self.current_id
                else ""
            )
            self._apply_by_id(
                target_id,
                show_dialog=False,
                custom_base_id=custom_base_id,
            )
        else:
            self.settings["size"] = self.size.value()
            self.save_settings()
            self._update_status_indicator()

    def _format_countdown_short(self) -> str:
        if not self.timer.isActive() or self._next_random_ts <= 0:
            return self.tr_key("status_off")
        rem = max(0, int(self._next_random_ts - time.time()))
        mins, secs = divmod(rem, 60)
        hours, mins = divmod(mins, 60)
        if hours > 0:
            return f"{hours:02d}:{mins:02d}:{secs:02d}"
        return f"{mins:02d}:{secs:02d}"

    def _shuffle_status_text(self) -> str:
        """Short trigger-aware progress string for the bag row + status bar."""
        triggers = sanitize_triggers(self.settings.get("shuffle_triggers"))
        bag = self.settings.get("shuffle_bag", []) or []
        parts: list[str] = []
        if "clicks" in triggers:
            needed = int(self.settings.get("clicks_per_shuffle", 5) or 5)
            counter = int(self.settings.get("shuffle_click_counter", 0) or 0)
            parts.append(f"{counter}/{needed}")
        if "per_role" in triggers:
            assignments = self.settings.get("per_role_last_assignments", {}) or {}
            distinct = len(set(assignments.values())) if isinstance(assignments, dict) else 0
            parts.append(f"{distinct} theme(s) mixed" if distinct else "\u2014")
        parts.append(self.tr_key("bag_remaining", n=len(bag)))
        return " \u00b7 ".join(parts)

    def _update_status_indicator(self) -> None:
        theme_txt = self.current_id or self.tr_key("active_unset")
        px = self.size.value()
        self._set_label_if_changed(
            self.active_badge, f"{self.tr_key('active_prefix')}: {theme_txt} · {px}px"
        )

        bag = self.settings.get("shuffle_bag", [])
        self._set_label_if_changed(self.bag_status_lbl, self._shuffle_status_text())
        if hasattr(self, "trigger_checks"):
            self._on_triggers_changed()

        total_packs = len(self.themes)
        pool_count = len(get_shuffle_pool(self.themes, self.settings)) if self.themes else len(
            self.settings.get("random_included", [])
        )
        self._set_label_if_changed(
            self.library_summary_lbl, f"{total_packs} packs found ({pool_count} in shuffle pool)"
        )

        if hasattr(self, "source_filter") and self.source_filter.count() > 0:
            base_all = self.tr_key("filter_all")
            label = f"{base_all} ({total_packs})"
            if self.source_filter.itemText(0) != label:
                self.source_filter.setItemText(0, label)

        cd_str = self._format_countdown_short()
        self._set_label_if_changed(
            self.status_left_lbl,
            f"● {self.tr_key('active_prefix')}: {theme_txt} ({px} px)   |   "
            f"{self._shuffle_status_text()}   |   Next rotation: {cd_str}",
        )
        autostart_str = "Enabled" if is_autostart_enabled() else "Disabled"
        hotkey_str = self.settings.get("hotkey", "Ctrl+Alt+R")
        self._set_label_if_changed(
            self.status_right_lbl,
            f"Platform: {self.de_name} ({self.display_proto})   |   Autostart: {autostart_str}   |   Hotkey: {hotkey_str}",
        )

    def _tick_countdown(self) -> None:
        if not self.timer.isActive() or self._next_random_ts <= 0:
            self._set_label_if_changed(self.countdown_lbl, self.tr_key("status_off"))
            if self.countdown_ticker.interval() != 5000:
                self.countdown_ticker.setInterval(5000)
        else:
            prefix = self.tr_key("status_next_in")
            self._set_label_if_changed(
                self.countdown_lbl, f"{prefix}: {self._format_countdown_short()}"
            )
            if self.countdown_ticker.interval() != 1000 and self.isVisible():
                self.countdown_ticker.setInterval(1000)
        self._update_status_indicator()

    def _reset_shuffle_bag(self) -> None:
        self.settings["shuffle_bag"] = []
        self.settings["role_bags"] = {}
        self.settings["shuffle_click_counter"] = 0
        self.save_settings()
        self._update_status_indicator()
        self.show_toast(self.tr_key("toast_bag_reshuffled"), kind="info", timeout_ms=3000)

    # --- Pinned roles: one fixed pack per cursor function ---
    def _rebuild_pin_combos(self) -> None:
        """Refresh the pin dropdowns from the current theme library."""
        if not hasattr(self, "pin_combos"):
            return
        self._populating_pins = True
        pins = sanitize_pinned_roles(self.settings.get("pinned_roles"))
        for role, combo in self.pin_combos.items():
            combo.blockSignals(True)
            combo.clear()
            combo.addItem(self.tr_key("pin_none"), "")
            for theme in self.themes:
                combo.addItem(theme["name"], theme["id"])
            idx = combo.findData(pins.get(role, ""))
            combo.setCurrentIndex(max(0, idx))
            combo.blockSignals(False)
        self._populating_pins = False

    def _on_pin_changed(self, role: str) -> None:
        if getattr(self, "_populating_pins", False) or not hasattr(self, "pin_combos"):
            return
        combo = self.pin_combos.get(role)
        if combo is None:
            return
        theme_id = combo.currentData() or ""
        pins = sanitize_pinned_roles(self.settings.get("pinned_roles"))
        if theme_id:
            pins[role] = theme_id
        else:
            pins.pop(role, None)
        self.settings["pinned_roles"] = pins
        self.save_settings()
        self._on_triggers_changed()
        if theme_id:
            name = next((th["name"] for th in self.themes if th["id"] == theme_id), theme_id)
            self.show_toast(self.tr_key("pin_applied_toast", role=role, name=name), kind="success")
        else:
            self.show_toast(self.tr_key("pin_cleared_toast", role=role), kind="info")
        if pins and self.themes:
            self._apply_pins_now()

    def _apply_pins_now(self) -> bool:
        """Materialise base + pinned roles as a mixed theme and apply it now."""
        by_id_all = {th["id"]: Path(th["path"]) for th in self.themes}
        pins = {r: tid for r, tid in sanitize_pinned_roles(self.settings.get("pinned_roles")).items()
                if tid in by_id_all}
        if not pins or not by_id_all:
            return False
        pool = get_shuffle_pool(self.themes, self.settings) or list(self.themes)
        base_id = self.current_id if self.current_id in by_id_all else pool[0]["id"]
        assignments = {role: base_id for role in CANONICAL_ROLES}
        assignments.update(pins)
        sources = {base_id: by_id_all[base_id]}
        for tid in pins.values():
            sources[tid] = by_id_all[tid]
        try:
            mixed_id, _mixed_path = generate_mixed_cursor_theme(
                sources, assignments, USER_THEMES, display_label="Pinned",
            )
        except (OSError, ValueError) as exc:
            self.show_toast(str(exc), kind="error")
            return False
        self.settings["per_role_last_assignments"] = dict(assignments)
        self._apply_by_id(mixed_id, show_dialog=False, custom_base_id=base_id)
        return True

    # --- System Tray ---
    def setup_tray(self) -> None:
        self.tray: QSystemTrayIcon | None = None
        if not QSystemTrayIcon.isSystemTrayAvailable():
            return

        self.tray = QSystemTrayIcon(self._build_tray_icon(), self)
        self.tray.setToolTip(APP_NAME)
        self.tray.activated.connect(self._on_tray_activated)

        self.tray_menu = QMenu()
        act_show = QAction(f"Open {APP_NAME}", self)
        act_show.triggered.connect(self._restore_from_tray)

        act_rand = QAction(self.tr_key("btn_random_now"), self)
        act_rand.triggered.connect(self.randomize)

        self.tray_quick_menu = QMenu("Quick Apply", self.tray_menu)

        act_quit = QAction("Quit", self)
        act_quit.triggered.connect(self._quit_application)

        self.tray_menu.addAction(act_show)
        self.tray_menu.addAction(act_rand)
        act_blz_guide = QAction(self.tr_key("blz_guide_menu"), self)
        act_blz_guide.triggered.connect(lambda _checked=False: self.show_blz_guide())
        self.tray_menu.addAction(act_blz_guide)
        self.tray_menu.addMenu(self.tray_quick_menu)
        self.tray_menu.addSeparator()
        self.tray_menu.addAction(act_quit)

        self.tray.setContextMenu(self.tray_menu)
        self.tray.show()

    def _build_tray_icon(self) -> QIcon:
        if self.current_id:
            for root in (*get_user_theme_dirs(), *get_system_theme_dirs()):
                cfile = root / self.current_id / "cursors" / "left_ptr"
                if cfile.is_file():
                    frames = parse_xcursor(cfile, 32)
                    if frames:
                        return QIcon(QPixmap.fromImage(frames[0][0]))

        pix = QPixmap(32, 32)
        pix.fill(Qt.GlobalColor.transparent)
        p = QPainter(pix)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        p.setBrush(QColor("#3584e4"))
        p.setPen(QColor("#1c1c1c"))
        p.drawPolygon(
            [
                QPoint(7, 4),
                QPoint(7, 25),
                QPoint(13, 20),
                QPoint(18, 28),
                QPoint(21, 26),
                QPoint(16, 18),
                QPoint(24, 18),
            ]
        )
        p.end()
        return QIcon(pix)

    def _rebuild_tray_quick_menu(self) -> None:
        if not self.tray:
            return
        self.tray_quick_menu.clear()
        user_list = [t for t in self.themes if t["user"]]
        display_list = user_list if user_list else self.themes[:12]
        for t in display_list[:15]:
            act = QAction(t["name"], self.tray_quick_menu)
            act.setCheckable(True)
            act.setChecked(
                t["id"] == self.current_id
                or t["id"] == self.settings.get("custom_cursor_base_id")
            )
            tid = t["id"]
            act.triggered.connect(lambda _checked=False, theme_id=tid: self._apply_by_id(theme_id))
            self.tray_quick_menu.addAction(act)
        self.tray.setIcon(self._build_tray_icon())

    def _on_tray_activated(self, reason: QSystemTrayIcon.ActivationReason) -> None:
        if reason in (
            QSystemTrayIcon.ActivationReason.Trigger,
            QSystemTrayIcon.ActivationReason.DoubleClick,
        ):
            if self.isVisible() and not self.isMinimized():
                self.hide()
            else:
                self._restore_from_tray()

    def _restore_from_tray(self) -> None:
        self.showNormal()
        self.raise_()
        self.activateWindow()

    def _quit_application(self) -> None:
        self._quitting = True
        if self.tray:
            self.tray.hide()
        QApplication.quit()

    def closeEvent(self, event) -> None:
        if self._quitting:
            super().closeEvent(event)
            return

        behavior = self.settings.get("close_behavior", "auto")
        if behavior == "auto":
            if self.tray is not None and self.tray.isVisible() and self.tray_supported:
                behavior = "tray"
            elif self.timer.isActive():
                behavior = "minimize"
            else:
                behavior = "quit"

        if behavior == "tray" and self.tray is not None and self.tray.isVisible():
            event.ignore()
            self.hide()
            return
        if behavior == "minimize":
            event.ignore()
            self.showMinimized()
            return

        super().closeEvent(event)

    # --- Theme Library & Pool Checkboxes ---
    def refresh(self, *, blocking: bool = False, after=None) -> None:
        """Rescan theme library. Non-blocking by default (worker thread);
        ``after`` (if given) runs on the GUI thread once the list is ready."""
        if blocking:
            self._populate_themes(scan_themes())
            if after is not None:
                after()
            return
        if self._scan_running:
            if after is not None:
                self._pending_refresh_after = after
            return
        self._scan_running = True
        self._pending_refresh_after = after
        if hasattr(self, "status_left_lbl"):
            self.status_left_lbl.setText(self.tr_key("status_scanning"))
        task = _BackgroundTask(lambda _progress: scan_themes(), self)
        self._background_tasks.append(task)

        def _done(themes) -> None:
            self._scan_running = False
            callback, self._pending_refresh_after = self._pending_refresh_after, None
            if task in self._background_tasks:
                self._background_tasks.remove(task)
            self._populate_themes(themes)
            if callback is not None:
                callback()

        def _failed(message: str) -> None:
            self._scan_running = False
            self._pending_refresh_after = None
            if task in self._background_tasks:
                self._background_tasks.remove(task)
            self.statusBar().showMessage(self.tr_key("toast_scan_failed", message=message), 6000)

        task.succeeded.connect(_done)
        task.failed.connect(_failed)
        task.cancelled.connect(lambda: _failed("cancelled"))
        task.start()

    def _populate_themes(self, themes: list[dict]) -> None:
        # Hide app-generated packs (Cursor Shuffle - Mixed/Pinned/custom
        # copies): they are implementation artifacts, not real library packs.
        # Keep the currently applied one so its Active badge stays visible.
        themes = [
            t
            for t in themes
            if not str(t.get("id", "")).startswith("CursorShuffle")
            or t.get("id") == self.current_id
        ]
        self.themes = themes
        if not self.settings.get("random_included_initialized", False):
            user_ids = [t["id"] for t in self.themes if t["user"]]
            self.settings["random_included"] = user_ids if user_ids else [t["id"] for t in self.themes]
            self.settings["random_included_initialized"] = True
            self.save_settings()

        included_set = set(self.settings.get("random_included", []))

        self._populating_list = True
        self.list.clear()
        for t in self.themes:
            item = QListWidgetItem(t["name"])
            item.setToolTip(f"{t['id']} ({'User' if t['user'] else 'System'})")
            item.setData(Qt.ItemDataRole.UserRole, t["id"])
            item.setData(Qt.ItemDataRole.UserRole + 1, t["user"])
            item.setData(Qt.ItemDataRole.UserRole + 2, t["count"])
            item.setData(
                Qt.ItemDataRole.UserRole + 3,
                t["id"] == self.current_id
                or t["id"] == self.settings.get("custom_cursor_base_id"),
            )
            item.setData(Qt.ItemDataRole.UserRole + 4, t["path"])
            item.setFlags(item.flags() | Qt.ItemFlag.ItemIsUserCheckable)
            item.setCheckState(
                Qt.CheckState.Checked if t["id"] in included_set else Qt.CheckState.Unchecked
            )
            icon = get_thumbnail_if_cached(Path(t["path"]), 26)
            if icon is not None and not icon.isNull():
                item.setIcon(icon)
            self.list.addItem(item)
        self._populating_list = False

        self.filter_themes(self.search.text())
        selected_row = -1
        preferred_id = self.current_id
        if preferred_id not in {theme["id"] for theme in self.themes}:
            preferred_id = self.settings.get("custom_cursor_base_id", "")
        for i in range(self.list.count()):
            if self.list.item(i).data(Qt.ItemDataRole.UserRole) == preferred_id:
                selected_row = i
                break
        if selected_row >= 0:
            self.list.setCurrentRow(selected_row)
        elif self.list.count() > 0:
            self.list.setCurrentRow(0)
        else:
            self.preview.clear_preview()
            self.info.setText(self.tr_key("no_themes_found"))
        self._rebuild_tray_quick_menu()
        self._rebuild_pin_combos()
        self._update_status_indicator()
        self._prime_thumbnails_async(self.themes)

    def _on_list_item_checked(self, item: QListWidgetItem) -> None:
        if self._populating_list:
            return
        included: list[str] = []
        for i in range(self.list.count()):
            it = self.list.item(i)
            if it.checkState() == Qt.CheckState.Checked:
                included.append(it.data(Qt.ItemDataRole.UserRole))
        self.settings["random_included"] = included
        self.save_settings()
        self.list.viewport().update()
        self._update_status_indicator()
        if self.source_filter.currentIndex() == 3:
            self.filter_themes(self.search.text())

    def _select_all_user_in_pool(self) -> None:
        self._populating_list = True
        included: list[str] = []
        for i in range(self.list.count()):
            it = self.list.item(i)
            is_user = bool(it.data(Qt.ItemDataRole.UserRole + 1))
            it.setCheckState(Qt.CheckState.Checked if is_user else Qt.CheckState.Unchecked)
            if is_user:
                included.append(it.data(Qt.ItemDataRole.UserRole))
        self._populating_list = False
        self.settings["random_included"] = included
        self.settings["shuffle_bag"] = []
        self.save_settings()
        self.list.viewport().update()
        self._update_status_indicator()
        self.filter_themes(self.search.text())

    def _clear_all_in_pool(self) -> None:
        self._populating_list = True
        for i in range(self.list.count()):
            self.list.item(i).setCheckState(Qt.CheckState.Unchecked)
        self._populating_list = False
        self.settings["random_included"] = []
        self.settings["shuffle_bag"] = []
        self.save_settings()
        self.list.viewport().update()
        self._update_status_indicator()
        self.filter_themes(self.search.text())

    def filter_themes(self, text: str) -> None:
        q = text.lower().strip()
        mode = self.source_filter.currentIndex()
        for i in range(self.list.count()):
            item = self.list.item(i)
            is_user = bool(item.data(Qt.ItemDataRole.UserRole + 1))
            is_checked = item.checkState() == Qt.CheckState.Checked
            match_source = (
                mode == 0
                or (mode == 1 and is_user)
                or (mode == 2 and not is_user)
                or (mode == 3 and is_checked)
            )
            match_text = q in item.text().lower() or q in str(item.data(Qt.ItemDataRole.UserRole) or "").lower()
            item.setHidden(not (match_source and match_text))

    def selected(self) -> dict | None:
        item = self.list.currentItem()
        if not item:
            return None
        tid = item.data(Qt.ItemDataRole.UserRole)
        return next((t for t in self.themes if t["id"] == tid), None)

    def show_details(self, current: QListWidgetItem | None, previous: QListWidgetItem | None = None) -> None:
        t = self.selected()
        if not t:
            self.preview.clear_preview()
            for btn in (self.btn_pack_info, self.btn_open_dir, self.btn_export, self.btn_rename, self.btn_delete):
                btn.setEnabled(False)
            return
        self.btn_pack_info.setEnabled(True)
        self.btn_open_dir.setEnabled(True)
        self.btn_export.setEnabled(True)
        self.btn_rename.setEnabled(bool(t["user"]))
        self.btn_delete.setEnabled(bool(t["user"]))
        self.title.setText(t["name"])

        kind = self.tr_key("kind_user") if t["user"] else self.tr_key("kind_system")
        inherits_txt = t["inherits"] or self.tr_key("none")
        self.info.setText(f"{kind}  ·  {t['path']}  ·  {t['count']} Cursors  ·  Inherits: {inherits_txt}")
        self.preview.load_theme(
            Path(t["path"]),
            self.size.value(),
            self._cursor_mappings_for(t["id"]),
        )

    def _show_pack_details_dialog(self) -> None:
        t = self.selected()
        if not t:
            return
        kind = self.tr_key("kind_user") if t["user"] else self.tr_key("kind_system")
        comment_block = f"\n{self.tr_key('detail_desc')}: {t['comment']}" if t["comment"] else ""
        line1 = self.tr_key(
            "detail_line1",
            id=t["id"],
            count=t["count"],
            inherits=t["inherits"] or self.tr_key("none"),
        )
        line2 = self.tr_key("detail_line2", kind=kind, path=t["path"])
        QMessageBox.information(self, t["name"], f"{line1}\n{line2}{comment_block}")

    def _show_how_it_works_dialog(self) -> None:
        apply_line = self.tr_key(
            "how_works_apply_dconf" if IS_FLATPAK else "how_works_apply"
        )
        import_line = self.tr_key(
            "how_works_import_flatpak" if IS_FLATPAK else "how_works_import"
        )
        QMessageBox.information(
            self,
            self.tr_key("how_it_works_btn"),
            "\n\n".join(
                [
                    self.tr_key("how_works_apply_header", detail=apply_line),
                    self.tr_key("how_works_modes"),
                    self.tr_key("how_works_import_header", detail=import_line),
                    self.tr_key("how_works_cli"),
                ]
            ),
        )

    def open_selected_folder(self) -> None:
        t = self.selected()
        if not t:
            return
        url = QUrl.fromLocalFile(t["path"])
        if not QDesktopServices.openUrl(url) and shutil.which("xdg-open"):
            subprocess.Popen(["xdg-open", t["path"]])

    def _update_list_active_labels(self) -> None:
        self._populating_list = True
        for i in range(self.list.count()):
            it = self.list.item(i)
            tid = it.data(Qt.ItemDataRole.UserRole)
            it.setData(
                Qt.ItemDataRole.UserRole + 3,
                tid == self.current_id
                or tid == self.settings.get("custom_cursor_base_id"),
            )
        self._populating_list = False
        self.list.viewport().update()

    def _apply_by_id(
        self,
        theme_id: str,
        show_dialog: bool = False,
        custom_base_id: str = "",
    ) -> None:
        ok, errors = apply_theme(theme_id, self.size.value())
        self.current_id = theme_id
        self.settings["custom_cursor_base_id"] = custom_base_id
        self.settings["active_theme"] = self.current_id
        self.settings["size"] = self.size.value()
        self.save_settings()
        self._update_list_active_labels()
        self._rebuild_tray_quick_menu()
        self._update_status_indicator()

        for i in range(self.list.count()):
            if self.list.item(i).data(Qt.ItemDataRole.UserRole) == theme_id:
                self.list.setCurrentRow(i)
                break

        self.statusBar().showMessage(f"{self.tr_key('active_prefix')}: {theme_id} ({self.size.value()} px)", 5000)
        if errors:
            detail = "\n".join(errors[:5])
            self.show_toast(f"{self.tr_key('msg_applied_title')}: {detail}", kind="error")
            if show_dialog:
                QMessageBox.warning(
                    self, self.tr_key("msg_applied_title"),
                    self.tr_key("msg_applied_body") + "\n\n" + detail,
                )
        elif show_dialog:
            self.show_toast(self.tr_key("toast_applied", name=theme_id), kind="success")

    def apply_selected(self) -> None:
        t = self.selected()
        if not t:
            return
        mappings = self._cursor_mappings_for(t["id"])
        if mappings:
            custom_id, _custom_path = generate_custom_cursor_theme(
                Path(t["path"]),
                mappings,
                USER_THEMES,
                CONFIG_DIR / "cursor-originals",
            )
            self._apply_by_id(
                custom_id,
                show_dialog=True,
                custom_base_id=t["id"],
            )
        else:
            self._apply_by_id(t["id"], show_dialog=True)

    def randomize(
        self,
        *_args,
        manual_trigger: bool = True,
        trigger: str | None = None,
    ) -> bool:
        """Fire THE shuffle mechanism for one trigger situation.

        ``trigger`` is one of TRIGGER_IDS or ``"manual"`` (Shuffle button /
        tray / hotkey / ``--random``). When omitted it derives from
        ``manual_trigger`` for back-compat. Manual presses feed the clicks
        counter when that trigger is enabled; automatic triggers respect
        the cooldown enforced inside :func:`plan_shuffle`. Extra positional
        args (Qt ``clicked`` checked-state) are accepted and ignored.
        Returns True when a rotation actually happened.
        """
        if trigger is None:
            trigger = "manual" if manual_trigger else "timer"
        is_manual = trigger == "manual"
        if not self.themes:
            if is_manual:
                self.show_toast(self.tr_key("shuffle_pool_empty"), kind="info")
            return False

        plan = plan_shuffle(self.themes, self.settings, trigger=trigger)
        self.settings["shuffle_bag"] = plan["shuffle_bag"]
        self.settings["role_bags"] = plan["role_bags"]
        self.settings["shuffle_click_counter"] = plan["click_counter"]

        if not plan["pool_size"] or plan["reason"] == "empty_pool":
            self.save_settings()
            self._update_status_indicator()
            if is_manual:
                self.show_toast(self.tr_key("shuffle_pool_empty"), kind="info")
            return False

        if not plan["triggered"]:
            # clicks situation: press counted, not yet time to rotate.
            self.save_settings()
            self._update_status_indicator()
            self._on_triggers_changed()
            if plan["reason"] == "counted" and is_manual:
                self.show_toast(
                    self.tr_key(
                        "toast_shuffle_counted",
                        n=plan["click_counter"],
                        total=plan["clicks_needed"],
                    ),
                    kind="info",
                )
            return False

        self.settings["last_random_at"] = time.time()

        if plan.get("role_assignments"):
            by_id = {x["id"]: Path(x["path"]) for x in self.themes}
            assignments = plan["role_assignments"]
            sources = {tid: by_id[tid] for tid in set(assignments.values()) if tid in by_id}
            try:
                mixed_id, _mixed_path = generate_mixed_cursor_theme(
                    sources, assignments, USER_THEMES, display_label="Mixed",
                )
            except (OSError, ValueError) as exc:
                self.save_settings()
                self.show_toast(str(exc), kind="error")
                return False
            self.settings["per_role_last_assignments"] = dict(assignments)
            base_id = plan["choice"]["id"] if plan.get("choice") else ""
            record_shuffle_outcome(self.settings, mixed_id)
            self._apply_by_id(mixed_id, show_dialog=False, custom_base_id=base_id)
            choice_name = mixed_id
        else:
            choice = plan.get("choice")
            if not choice:
                self.save_settings()
                if is_manual:
                    self.show_toast(self.tr_key("shuffle_pool_empty"), kind="info")
                return False
            record_shuffle_outcome(self.settings, choice["id"])
            self._apply_by_id(choice["id"], show_dialog=False)
            choice_name = choice.get("name", choice["id"])

        remaining = len(plan["shuffle_bag"])
        if trigger == "timer" or (is_manual and self.settings.get("reset_timer_on_manual", True)):
            self._arm_timer()

        self._update_status_indicator()
        self._on_triggers_changed()
        if is_manual:
            self.show_toast(
                self.tr_key("toast_shuffled", name=choice_name), kind="success", timeout_ms=3500
            )
        else:
            self.statusBar().showMessage(f"{choice_name} ({remaining} left)", 5000)
        return True

    def restore_schedule(self) -> None:
        triggers = sanitize_triggers(self.settings.get("shuffle_triggers"))
        if "startup" in triggers:
            delay_ms = max(0, int(self.settings.get("startup_delay_seconds", 1) or 0)) * 1000
            QTimer.singleShot(delay_ms, lambda: self.randomize(trigger="startup"))

        self._arm_timer()
        self._update_status_indicator()
        self._tick_countdown()

    def save_preferences(self) -> None:
        old_lang = self.settings.get("language", "auto")
        new_lang = self.lang_combo.currentData()
        new_hotkey = self.hotkey.text().strip() or "Ctrl+Alt+R"
        new_triggers = self._collect_triggers()
        triggers_changed = new_triggers != sanitize_triggers(self.settings.get("shuffle_triggers"))
        self.settings.update(
            {
                "shuffle_triggers": new_triggers,
                "random_enabled": "timer" in new_triggers,
                "random_on_start": "startup" in new_triggers,
                "interval_minutes": self.interval.value(),
                "clicks_per_shuffle": self.clicks_per_shuffle.value(),
                "schedule_times": self.schedule_times_edit.text().strip() or "08:00,12:00,18:00",
                "idle_minutes": self.idle_minutes_spin.value(),
                "startup_delay_seconds": self.startup_delay_spin.value(),
                "per_role_random_percent": self.per_role_percent_spin.value(),
                "per_role_avoid_last": self.per_role_avoid_check.isChecked(),
                "auto_cooldown_seconds": self.auto_cooldown_spin.value(),
                "random_pool_mode": self.pool_mode_combo.currentData(),
                "reset_timer_on_manual": self.reset_on_manual_check.isChecked(),
                "close_behavior": self.close_behavior_combo.currentData(),
                "hotkey": new_hotkey,
                "gnome_shortcut": self.gnome_accel.text().strip() or "<Primary><Alt>r",
                "size": self.size.value(),
                "language": new_lang,
            }
        )
        if triggers_changed:
            self.settings["shuffle_click_counter"] = 0
        self.save_settings()
        self.random_btn.setText(f"{self.tr_key('btn_random_now')} ({new_hotkey})")

        self._arm_timer()

        try:
            self.shortcut.setKey(QKeySequence(self.settings["hotkey"]))
        except Exception:
            pass
        self._update_status_indicator()
        self._tick_countdown()
        set_default_language(new_lang)
        self.i18n.set_preference(new_lang)
        msg = self.tr_key("msg_saved_body")
        if new_lang != old_lang:
            msg += "\n(Restart app to apply interface language change)"
            QMessageBox.information(self, self.tr_key("msg_saved_title"), msg)
        else:
            self.show_toast(f"{self.tr_key('msg_saved_title')}: {msg}", kind="success")
        self._on_triggers_changed()

    # --- Import / Rename / Delete / Export ---
    def _install_theme_dirs(
        self,
        candidates: list[Path],
        *,
        interactive: bool = True,
        progress=None,
    ) -> list[str]:
        """Copy Xcursor theme dirs into USER_THEMES.

        ``interactive=True`` (legacy GUI path) asks before overwriting a
        duplicate name. Worker-thread callers must pass ``interactive=False``
        — duplicates then receive a unique ``-2``/``-3``… suffix instead of
        popping a dialog from the wrong thread.
        """
        USER_THEMES.mkdir(parents=True, exist_ok=True)
        installed: list[str] = []
        included = list(self.settings.get("random_included", []))
        total = max(1, len(candidates))
        for idx, src in enumerate(candidates):
            if progress is not None:
                progress(20 + int(70 * idx / total), self.tr_key("import_progress_installing_theme", name=src.name))
            validate_internal_symlinks(src)
            dest_name = src.name
            dest = USER_THEMES / dest_name
            if dest.exists() and interactive:
                new_name, ok = QInputDialog.getText(
                    self,
                    "Duplicate theme folder",
                    f"Theme '{dest_name}' already exists in {USER_THEMES}.\nEnter a new folder name (or keep to overwrite):",
                    text=f"{dest_name}-imported",
                )
                if not ok:
                    continue
                cleaned = new_name.strip().replace("/", "_").replace("\\", "_")
                if not cleaned or cleaned in (".", ".."):
                    continue
                dest_name = cleaned
                dest = USER_THEMES / dest_name
                if dest.exists():
                    shutil.rmtree(dest)
            elif dest.exists():
                suffix = 2
                while (USER_THEMES / f"{dest_name}-{suffix}").exists():
                    suffix += 1
                dest_name = f"{dest_name}-{suffix}"
                dest = USER_THEMES / dest_name

            shutil.copytree(src, dest, symlinks=True)
            installed.append(dest_name)
            if dest_name not in included:
                included.append(dest_name)

        self.settings["random_included"] = included
        self.save_settings()
        return installed

    def _after_import_done(self, installed_ids: list[str]) -> None:
        if not installed_ids:
            return
        self.current_id = installed_ids[0]
        first_id = installed_ids[0]

        def _select() -> None:
            self._select_theme_by_id(first_id)
            self.show_toast(
                self.tr_key("toast_imported", name=first_id, n=len(installed_ids)),
                kind="success",
            )

        self.refresh(after=_select)

    def import_pack_archive(self) -> None:
        path, _ = QFileDialog.getOpenFileName(
            self,
            "Select ZIP/TAR pack",
            "",
            "Archive (*.zip *.tar *.tar.gz *.tgz *.tar.xz *.tar.bz2);;Windows ZIP (*.zip);;All files (*)",
        )
        if not path:
            return
        archive_path = Path(path)
        staging = CONFIG_DIR / "import-staging"

        def _work(progress):
            progress(5, self.tr_key("import_progress_reading"))
            try:
                candidates = extract_themes_safely(archive_path, staging)
            except ValueError:
                # Not an Xcursor archive — maybe a Windows .cur/.ani ZIP.
                if archive_path.suffix.lower() == ".zip":
                    result = build_windows_theme(
                        archive_path, USER_THEMES, progress=progress
                    )
                    return [result.theme_id]
                raise
            progress(15, self.tr_key("import_progress_extracting"))
            return self._install_theme_dirs(candidates, interactive=False, progress=progress)

        def _cleanup(_result=None) -> None:
            shutil.rmtree(staging, ignore_errors=True)

        def _done(installed: list[str]) -> None:
            _cleanup()
            if installed:
                self._after_import_done(installed)

        def _failed(message: str) -> None:
            _cleanup()
            self._handle_import_failure(message)

        def _cancelled() -> None:
            _cleanup()
            self.show_toast(self.tr_key("import_windows_cancelled"), kind="info")

        self._run_background_with_progress(
            self.tr_key("btn_import"), _work, _done, on_cancelled=_cancelled, on_failed=_failed
        )

    def import_pack_folder(self) -> None:
        folder = QFileDialog.getExistingDirectory(self, "Select cursor theme folder")
        if not folder:
            return
        fp = Path(folder)
        candidates: list[Path] = []
        if (fp / "index.theme").is_file() and (fp / "cursors").is_dir():
            candidates.append(fp)
        else:
            for child in fp.iterdir():
                if child.is_dir() and (child / "index.theme").is_file() and (child / "cursors").is_dir():
                    candidates.append(child)

        if not candidates:
            # No Xcursor theme here — treat it as a Windows .cur/.ani folder.
            has_windows = any(
                child.is_file() and child.suffix.lower() in (".cur", ".ani")
                for child in fp.iterdir()
            )
            if has_windows:
                self._import_windows_from_path(fp)
                return
            QMessageBox.warning(self, APP_NAME, self.tr_key("no_themes_found"))
            return

        def _work(progress):
            progress(15, self.tr_key("import_progress_installing"))
            return self._install_theme_dirs(candidates, interactive=False, progress=progress)

        def _done(installed: list[str]) -> None:
            if installed:
                self._after_import_done(installed)

        self._run_background_with_progress(
            self.tr_key("btn_import"), _work, _done,
            on_cancelled=lambda: self.show_toast(self.tr_key("import_windows_cancelled"), kind="info"),
        )

    def import_windows_pack(self, kind: str = "zip") -> None:
        """Import a Windows cursor pack: ZIP archive or folder of .cur/.ani."""
        win2xcur_path = self.ensure_win2xcur()
        if win2xcur_path is None:
            return  # setup guide shown; user can re-open Import after installing
        if kind == "folder":
            chosen = QFileDialog.getExistingDirectory(
                self,
                self.tr_key("act_import_windows_folder"),
                "",
                QFileDialog.Option.ShowDirsOnly,
            )
            if not chosen:
                return
            source = Path(chosen)
        else:
            chosen, _filter = QFileDialog.getOpenFileName(
                self,
                self.tr_key("act_import_windows_zip"),
                "",
                "Windows cursor ZIP (*.zip);;All files (*)",
            )
            if not chosen:
                return
            source = Path(chosen)
        self._import_windows_from_path(source, win2xcur_path=win2xcur_path)

    def show_blz_guide(self) -> None:
        """Show the BLZ download guide (non-modal); closing it marks it seen."""
        existing = getattr(self, "_blz_guide_dialog", None)
        if existing is not None:
            existing.show()
            existing.raise_()
            return
        dialog = BlzGuideDialog(self, i18n=self.i18n)
        self._blz_guide_dialog = dialog

        def _mark_seen(*_args) -> None:
            if not self.settings.get("blz_guide_seen", False):
                self.settings["blz_guide_seen"] = True
                self.save_settings()
            self._blz_guide_dialog = None

        dialog.finished.connect(_mark_seen)
        dialog.show()

    def _maybe_show_blz_guide_first_run(self) -> None:
        if not self.settings.get("blz_guide_seen", False):
            self.show_blz_guide()

    def ensure_win2xcur(self) -> Path | None:
        """Return win2xcur path, or show the setup guide and return its result.

        Called as soon as the user asks for a Windows-cursor import, so a
        machine without win2xcur gets the friendly in-app guide immediately
        instead of a failed conversion after picking a file.
        """
        found = find_win2xcur()
        if found is not None:
            return found
        return self.show_win2xcur_setup_dialog()

    def show_win2xcur_setup_dialog(self, error_detail: str | None = None) -> Path | None:
        dialog = Win2xcurSetupDialog(self, i18n=self.i18n, error_detail=error_detail)
        dialog.exec()
        return dialog.win2xcur_path

    def _handle_import_failure(self, message: str) -> None:
        """Route win2xcur problems to the setup guide; everything else as a dialog."""
        lowered = (message or "").lower()
        if "win2xcur" in lowered or "magickwand" in lowered or "libmagick" in lowered:
            self.show_win2xcur_setup_dialog(error_detail=message)
        else:
            QMessageBox.critical(self, APP_NAME, message)

    def _import_windows_from_path(self, source: Path, win2xcur_path: Path | None = None) -> None:
        win2xcur_exe = win2xcur_path or self.ensure_win2xcur()
        if win2xcur_exe is None:
            return

        def _work(progress):
            return build_windows_theme(
                source, USER_THEMES, progress=progress, win2xcur_path=win2xcur_exe
            )

        def _done(result) -> None:
            included = list(self.settings.get("random_included", []))
            if result.theme_id not in included:
                included.append(result.theme_id)
                self.settings["random_included"] = included
                self.save_settings()
            self.current_id = result.theme_id
            theme_id = result.theme_id
            display = result.display_name
            roles_n = len(getattr(result, "roles_found", []) or [])

            def _select() -> None:
                self._select_theme_by_id(theme_id)
                self.show_toast(
                    self.tr_key("toast_imported", name=display, n=roles_n), kind="success"
                )

            self.refresh(after=_select)
            warnings = getattr(result, "warnings", []) or []
            if warnings:
                QMessageBox.information(
                    self,
                    self.tr_key("import_windows_title"),
                    display + "\n\n" + "\n".join(f"• {w}" for w in warnings[:16]),
                )

        self._run_background_with_progress(
            self.tr_key("import_windows_title"), _work, _done,
            on_failed=self._handle_import_failure,
        )

    def rename_pack(self) -> None:
        t = self.selected()
        if not t or not t["user"]:
            return
        new_title, ok = QInputDialog.getText(
            self,
            self.tr_key("btn_rename"),
            "New display Name in index.theme:",
            text=t["name"],
        )
        if not ok or not new_title.strip():
            return
        try:
            idx_path = Path(t["path"]) / "index.theme"
            update_ini_section(idx_path, "[Icon Theme]", {"Name": new_title.strip()})
            self.refresh()
        except OSError as e:
            QMessageBox.critical(self, APP_NAME, str(e))

    def delete_pack(self) -> None:
        t = self.selected()
        if not t or not t["user"]:
            return
        answer = QMessageBox.question(
            self,
            self.tr_key("btn_delete"),
            f"Delete '{t['name']}' ({t['id']}) from {Path(t['path']).parent}?",
        )
        if answer != QMessageBox.StandardButton.Yes:
            return
        try:
            shutil.rmtree(Path(t["path"]))
            if self.current_id == t["id"]:
                self.current_id = ""
                self.settings["active_theme"] = ""
            self.settings["random_included"] = [
                x for x in self.settings.get("random_included", []) if x != t["id"]
            ]
            self.settings["shuffle_bag"] = [
                x for x in self.settings.get("shuffle_bag", []) if x != t["id"]
            ]
            self.save_settings()
            self.refresh()
        except OSError as e:
            QMessageBox.critical(self, APP_NAME, str(e))

    def export_pack(self) -> None:
        t = self.selected()
        if not t:
            return
        dest, _ = QFileDialog.getSaveFileName(self, self.tr_key("btn_export"), f"{t['id']}.zip", "ZIP (*.zip)")
        if not dest:
            return
        try:
            export_theme_zip(Path(t["path"]), Path(dest))
            QMessageBox.information(self, APP_NAME, f"Exported to:\n{dest}")
        except OSError as e:
            QMessageBox.critical(self, APP_NAME, str(e))

    # --- Backup / Restore (portable across distros and machines) ---
    def create_backup_archive(self) -> None:
        stamp = time.strftime("%Y%m%d-%H%M%S")
        default_path = str(Path.home() / f"cursor-shuffle-backup-{stamp}.zip")
        dest, _ = QFileDialog.getSaveFileName(
            self, self.tr_key("act_backup_create"), default_path, "ZIP (*.zip)"
        )
        if not dest:
            return
        dest_path = Path(dest)
        settings_snapshot = dict(self.settings)
        active_theme = self.current_id

        def _work(progress):
            progress(5, self.tr_key("import_progress_backup"))
            return create_backup(
                USER_THEMES,
                settings_snapshot,
                dest_path,
                active_theme=active_theme,
                app_version=APP_VERSION,
                progress=progress,
            )

        def _done(manifest) -> None:
            QMessageBox.information(
                self,
                self.tr_key("backup_done_title"),
                self.tr_key(
                    "backup_done_body",
                    path=dest_path,
                    themes=len(manifest.get("themes", [])),
                ),
            )

        def _failed(message: str) -> None:
            QMessageBox.critical(self, self.tr_key("backup_error_title"), message)

        self._run_background_with_progress(
            self.tr_key("act_backup_create"), _work, _done, on_failed=_failed
        )

    def _apply_restored_settings_to_ui(self) -> None:
        """Push restored settings into widgets that were built once at startup."""
        if hasattr(self, "size"):
            self.size.setValue(max(16, min(64, int(self.settings.get("size", 24) or 24))))
        if hasattr(self, "instant_size_chk"):
            self.instant_size_chk.setChecked(bool(self.settings.get("instant_size_apply", True)))
        if hasattr(self, "interval"):
            self.interval.setValue(max(1, int(self.settings.get("interval_minutes", 30) or 30)))
        if hasattr(self, "clicks_per_shuffle"):
            self.clicks_per_shuffle.setValue(
                max(1, int(self.settings.get("clicks_per_shuffle", 5) or 5))
            )
        if hasattr(self, "schedule_times_edit"):
            self.schedule_times_edit.setText(
                str(self.settings.get("schedule_times", "08:00,12:00,18:00"))
            )
        if hasattr(self, "idle_minutes_spin"):
            self.idle_minutes_spin.setValue(max(1, int(self.settings.get("idle_minutes", 5) or 5)))
        if hasattr(self, "startup_delay_spin"):
            self.startup_delay_spin.setValue(
                max(0, min(60, int(self.settings.get("startup_delay_seconds", 1) or 0)))
            )
        if hasattr(self, "per_role_percent_spin"):
            self.per_role_percent_spin.setValue(
                max(10, min(100, int(self.settings.get("per_role_random_percent", 100) or 100)))
            )
        if hasattr(self, "per_role_avoid_check"):
            self.per_role_avoid_check.setChecked(bool(self.settings.get("per_role_avoid_last", True)))
        if hasattr(self, "auto_cooldown_spin"):
            self.auto_cooldown_spin.setValue(
                max(0, min(600, int(self.settings.get("auto_cooldown_seconds", 20) or 0)))
            )
        if hasattr(self, "pool_mode_combo"):
            idx = self.pool_mode_combo.findData(self.settings.get("random_pool_mode", "selected"))
            if idx >= 0:
                self.pool_mode_combo.setCurrentIndex(idx)
        if hasattr(self, "reset_on_manual_check"):
            self.reset_on_manual_check.setChecked(
                bool(self.settings.get("reset_timer_on_manual", True))
            )
        if hasattr(self, "close_behavior_combo"):
            idx = self.close_behavior_combo.findData(
                self.settings.get("close_behavior", "auto")
            )
            if idx >= 0:
                self.close_behavior_combo.setCurrentIndex(idx)
        if hasattr(self, "hotkey"):
            hotkey_val = self.settings.get("hotkey", "Ctrl+Alt+R")
            self.hotkey.setText(hotkey_val)
            try:
                self.shortcut.setKey(QKeySequence(hotkey_val))
            except Exception:
                pass
            if hasattr(self, "random_btn"):
                self.random_btn.setText(f"{self.tr_key('btn_random_now')} ({hotkey_val})")
        if hasattr(self, "gnome_accel"):
            self.gnome_accel.setText(self.settings.get("gnome_shortcut", "<Primary><Alt>r"))
        if hasattr(self, "lang_combo"):
            idx = self.lang_combo.findData(self.settings.get("language", "auto"))
            if idx >= 0:
                self.lang_combo.setCurrentIndex(idx)
                set_default_language(self.settings.get("language", "auto"))
                self.i18n.set_preference(self.settings.get("language", "auto"))
        if hasattr(self, "trigger_checks"):
            active_triggers = set(sanitize_triggers(self.settings.get("shuffle_triggers")))
            for tid, chk in self.trigger_checks.items():
                chk.blockSignals(True)
                chk.setChecked(tid in active_triggers)
                chk.blockSignals(False)
        if hasattr(self, "preview") and hasattr(self.preview, "inherit_toggle"):
            self.preview.inherit_toggle.blockSignals(True)
            self.preview.inherit_toggle.setChecked(
                bool(self.settings.get("preview_inherit_parent", True))
            )
            self.preview.inherit_toggle.blockSignals(False)
            self.preview._inherit_enabled = bool(
                self.settings.get("preview_inherit_parent", True)
            )

    def restore_backup_archive(self) -> None:
        chosen, _filter = QFileDialog.getOpenFileName(
            self,
            self.tr_key("act_backup_restore"),
            str(Path.home()),
            "Cursor Shuffle backup (*.zip);;All files (*)",
        )
        if not chosen:
            return
        archive_path = Path(chosen)
        try:
            manifest = inspect_backup(archive_path)
        except (OSError, ValueError) as exc:
            QMessageBox.critical(self, self.tr_key("backup_error_title"), str(exc))
            return
        theme_count = len(manifest.get("themes") or [])
        answer = QMessageBox.question(
            self,
            self.tr_key("backup_restore_confirm_title"),
            self.tr_key(
                "backup_restore_confirm_body",
                themes=theme_count,
                size=self.size.value(),
            ),
        )
        if answer != QMessageBox.StandardButton.Yes:
            return
        settings_snapshot = dict(self.settings)
        active_theme = self.current_id

        def _work(progress):
            # Safety copy of the current setup, taken off the GUI thread.
            try:
                safety_zip = (
                    CONFIG_DIR
                    / "backups"
                    / f"pre-restore-{time.strftime('%Y%m%d-%H%M%S')}.zip"
                )
                create_backup(
                    USER_THEMES,
                    settings_snapshot,
                    safety_zip,
                    active_theme=active_theme,
                    app_version=APP_VERSION,
                )
            except (OSError, ValueError):
                pass
            progress(5, self.tr_key("import_progress_restoring"))
            return restore_backup(archive_path, USER_THEMES, progress=progress)

        def _done(result) -> None:
            restored = result.get("restored_themes") or []
            restored_settings = result.get("settings") or {}
            for key, value in restored_settings.items():
                if key in (
                    "active_theme",
                    "shuffle_bag",
                    "role_bags",
                    "shuffle_click_counter",
                    "last_random_at",
                    "per_role_last_assignments",
                ):
                    continue
                self.settings[key] = value
            pool = list(self.settings.get("random_included") or [])
            for tid in restored:
                if tid not in pool:
                    pool.append(tid)
            self.settings["random_included"] = pool
            self.save_settings()
            if restored:
                body = self.tr_key("backup_restored", themes=len(restored))
            else:
                body = self.tr_key("backup_restore_no_themes")
            QMessageBox.information(self, self.tr_key("act_backup_restore"), body)
            self._apply_restored_settings_to_ui()
            self._on_triggers_changed()
            self._sync_system_toggles()
            self.restore_schedule()
            self.refresh(blocking=True)

        def _failed(message: str) -> None:
            QMessageBox.critical(self, self.tr_key("backup_error_title"), message)

        self._run_background_with_progress(
            self.tr_key("act_backup_restore"), _work, _done, on_failed=_failed
        )
