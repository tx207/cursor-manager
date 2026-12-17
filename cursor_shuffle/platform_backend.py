"""Desktop integration: GNOME dconf/gsettings, Flatpak sandbox, Autostart, Shortcuts & IPC."""
from __future__ import annotations

import ast
import getpass
import os
import shlex
import shutil
import subprocess
import sys
from pathlib import Path

from PySide6.QtNetwork import QLocalSocket
from PySide6.QtWidgets import QSystemTrayIcon

from . import APP_ID, APP_NAME
from .gnome_cursor_theme import ensure_scalable_cursor_theme
from .i18n import tr
from .xcursor import IS_FLATPAK, LOCAL_SHARE_THEMES, get_user_theme_dirs, scan_themes

IPC_SERVER_NAME = f"cursor-shuffle-{getpass.getuser()}"
HOME = Path.home()
XDG_CONFIG_HOME = Path(os.environ.get("XDG_CONFIG_HOME", HOME / ".config"))
XDG_DATA_HOME = Path(os.environ.get("XDG_DATA_HOME", HOME / ".local" / "share"))
AUTOSTART_FILE = XDG_CONFIG_HOME / "autostart" / f"{APP_ID}.desktop"
USER_APP_DESKTOP = XDG_DATA_HOME / "applications" / f"{APP_ID}.desktop"

GNOME_MEDIA_SCHEMA = "org.gnome.settings-daemon.plugins.media-keys"
GNOME_CUSTOM_BASE = "/org/gnome/settings-daemon/plugins/media-keys/custom-keybindings"
GNOME_CUSTOM_SLOT = f"{GNOME_CUSTOM_BASE}/cursor-shuffle-random/"


_DCONF_GIO_MODULE_PATHS = (
    "/app/lib/gio/modules/libdconfsettings.so",
    "/app/lib/x86_64-linux-gnu/gio/modules/libdconfsettings.so",
    "/app/lib/aarch64-linux-gnu/gio/modules/libdconfsettings.so",
)


def _flatpak_dconf_module_available() -> bool:
    return any(Path(p).is_file() for p in _DCONF_GIO_MODULE_PATHS)


def run(args: list[str], timeout: float = 5.0) -> tuple[bool, str]:
    env = os.environ.copy()
    if IS_FLATPAK and args:
        exe = Path(args[0]).name
        if exe == "gsettings":
            env["GSETTINGS_BACKEND"] = "dconf"
            env["XDG_CONFIG_HOME"] = str(HOME / ".config")
            if not _flatpak_dconf_module_available():
                return False, tr("msg_flatpak_dconf_missing")
        elif exe == "dconf":
            # Reads/writes the host dconf database mounted at ~/.config/dconf.
            env["XDG_CONFIG_HOME"] = str(HOME / ".config")
    try:
        p = subprocess.run(args, text=True, capture_output=True, timeout=timeout, env=env)
        return p.returncode == 0, (p.stdout + p.stderr).strip()
    except (OSError, subprocess.TimeoutExpired) as e:
        return False, str(e)


def desktop_environment() -> str:
    return (
        os.environ.get("XDG_CURRENT_DESKTOP", "")
        + " "
        + os.environ.get("DESKTOP_SESSION", "")
    ).lower()


def session_display_info() -> tuple[str, str]:
    env = desktop_environment()
    if "gnome" in env:
        de_name = "GNOME"
    elif "kde" in env or "plasma" in env:
        de_name = "KDE Plasma"
    elif "xfce" in env:
        de_name = "XFCE"
    elif "cinnamon" in env:
        de_name = "Cinnamon"
    elif "hyprland" in env:
        de_name = "Hyprland"
    else:
        raw = os.environ.get("XDG_CURRENT_DESKTOP", "").strip()
        de_name = raw if raw else "Linux Desktop"

    stype = os.environ.get("XDG_SESSION_TYPE", "").strip().lower()
    if stype == "wayland" or os.environ.get("WAYLAND_DISPLAY"):
        proto = "Wayland"
    elif stype == "x11" or os.environ.get("DISPLAY"):
        proto = "X11"
    else:
        proto = "Headless"

    if IS_FLATPAK:
        proto = f"{proto} · Flatpak"
    return de_name, proto


def detect_gnome_tray_support() -> tuple[bool, str]:
    de_name, _ = session_display_info()
    if de_name != "GNOME":
        avail = QSystemTrayIcon.isSystemTrayAvailable()
        return avail, tr("tray_available") if avail else tr("tray_unavailable")

    if shutil.which("gdbus"):
        ok, out = run(
            [
                "gdbus",
                "call",
                "--session",
                "--dest",
                "org.freedesktop.DBus",
                "--object-path",
                "/org/freedesktop/DBus",
                "--method",
                "org.freedesktop.DBus.NameHasOwner",
                "org.kde.StatusNotifierWatcher",
            ],
            timeout=2.0,
        )
        if ok and "true" in out.lower():
            return True, tr("tray_gnome_indicator_active")

    if shutil.which("gsettings"):
        ok, out = run(["gsettings", "get", "org.gnome.shell", "enabled-extensions"], timeout=2.0)
        if ok and ("appindicator" in out.lower() or "tray" in out.lower()):
            return True, tr("tray_gnome_extension_enabled")

    return False, tr("tray_gnome_hidden")


def update_ini_section(target: Path, section_header: str, updates: dict[str, str]) -> None:
    target.parent.mkdir(parents=True, exist_ok=True)
    lines = target.read_text(errors="replace").splitlines() if target.exists() else []
    if section_header not in lines:
        if lines and lines[-1].strip():
            lines.append("")
        lines.append(section_header)

    i = lines.index(section_header) + 1
    keys_prefix = tuple(f"{k}=" for k in updates)
    while i < len(lines) and not lines[i].startswith("["):
        if lines[i].startswith(keys_prefix):
            lines.pop(i)
        else:
            i += 1
    lines[i:i] = [f"{k}={v}" for k, v in updates.items()]
    target.write_text("\n".join(lines) + "\n", encoding="utf-8")


def apply_theme(theme_id: str, size: int) -> tuple[bool, list[str]]:
    """Apply Xcursor theme across GNOME (Wayland/X11), GTK3/4, KDE, XFCE, Hyprland & Xresources."""
    ok_any = False
    errors: list[str] = []
    env = desktop_environment()

    config_root = XDG_CONFIG_HOME
    is_kde = "kde" in env or "plasma" in env
    is_xfce = "xfce" in env

    # 1. GNOME / Cinnamon / MATE via gsettings (works inside Flatpak with ca.desrt.dconf permission)
    if any(de in env for de in ("gnome", "cinnamon", "mate")) or shutil.which("gsettings"):
        if "gnome" in env:
            theme = next(
                (item for item in scan_themes(include_custom=True) if item["id"] == theme_id),
                None,
            )
            if theme:
                compatible, message = ensure_scalable_cursor_theme(
                    Path(theme["path"]),
                    theme_id,
                    int(size),
                    LOCAL_SHARE_THEMES.parent,
                )
                if not compatible:
                    errors.append(message)

        if IS_FLATPAK and shutil.which("dconf"):
            # dconf CLI needs no GSettings schema (the KDE runtime ships none)
            # and talks to the host ca.desrt.dconf service through the portal.
            ok1, msg1 = run(["dconf", "write", "/org/gnome/desktop/interface/cursor-theme", f"'{theme_id}'"])
            ok2, msg2 = run(["dconf", "write", "/org/gnome/desktop/interface/cursor-size", str(int(size))])
        else:
            ok1, msg1 = run(["gsettings", "set", "org.gnome.desktop.interface", "cursor-theme", theme_id])
            ok2, msg2 = run(["gsettings", "set", "org.gnome.desktop.interface", "cursor-size", str(int(size))])
        if ok1 or ok2:
            ok_any = True
        if not ok1 and msg1:
            errors.append(f"gsettings theme: {msg1}")
        if not ok2 and msg2:
            errors.append(f"gsettings size: {msg2}")

    # 2. GTK 3 & GTK 4 settings.ini (essential for Flatpak & standalone GTK apps)
    for gtk_ver in ("gtk-3.0", "gtk-4.0"):
        gtk_ini = config_root / gtk_ver / "settings.ini"
        try:
            if gtk_ini.exists() or "gnome" in env or IS_FLATPAK:
                update_ini_section(
                    gtk_ini,
                    "[Settings]",
                    {
                        "gtk-cursor-theme-name": theme_id,
                        "gtk-cursor-theme-size": str(int(size)),
                    },
                )
                ok_any = True
        except OSError as e:
            errors.append(f"{gtk_ver}: {e}")

    # 3. XFCE (host-only tooling: unavailable inside the Flatpak sandbox)
    if is_xfce or shutil.which("xfconf-query"):
        if IS_FLATPAK:
            errors.append(tr("backend_flatpak_unsupported", de="XFCE"))
        else:
            for prop, val, typ in (
                ("/Gtk/CursorThemeName", theme_id, "string"),
                ("/Gtk/CursorThemeSize", str(int(size)), "int"),
            ):
                ok, msg = run(["xfconf-query", "-c", "xsettings", "-p", prop, "-s", val])
                if not ok:
                    ok, msg = run(
                        ["xfconf-query", "-c", "xsettings", "-p", prop, "--create", "-t", typ, "-s", val]
                    )
                if ok:
                    ok_any = True
                elif msg:
                    errors.append(f"xfconf {prop}: {msg}")

    # 4. KDE Plasma (config files + KWin reload are host-only: unavailable in Flatpak)
    if is_kde or shutil.which("plasma-apply-cursortheme"):
        if IS_FLATPAK:
            errors.append(tr("backend_flatpak_unsupported", de="KDE Plasma"))
        else:
            if shutil.which("plasma-apply-cursortheme"):
                ok, msg = run(["plasma-apply-cursortheme", theme_id, "-s", str(int(size))])
                if ok:
                    ok_any = True
                elif msg:
                    errors.append(f"plasma-apply-cursortheme: {msg}")
            try:
                update_ini_section(config_root / "kdeglobals", "[Icons]", {"Theme": theme_id})
                update_ini_section(
                    config_root / "kcminputrc",
                    "[Mouse]",
                    {"cursorTheme": theme_id, "cursorSize": str(int(size))},
                )
                ok_any = True
                for qdbus_bin in ("qdbus6", "qdbus"):
                    if shutil.which(qdbus_bin):
                        run([qdbus_bin, "org.kde.KWin", "/KWin", "reconfigure"])
                        break
            except OSError as e:
                errors.append(f"KDE config: {e}")

    # 5. Hyprland (host-only tooling)
    if shutil.which("hyprctl") and os.environ.get("HYPRLAND_INSTANCE_SIGNATURE"):
        if IS_FLATPAK:
            errors.append(tr("backend_flatpak_unsupported", de="Hyprland"))
        else:
            ok, msg = run(["hyprctl", "setcursor", theme_id, str(int(size))])
            if ok:
                ok_any = True
            elif msg:
                errors.append(f"hyprctl: {msg}")

    # 6. Standard Xcursor default fallbacks in the user icon directories
    for base_dir in get_user_theme_dirs():
        try:
            update_ini_section(base_dir / "default" / "index.theme", "[Icon Theme]", {"Inherits": theme_id})
            ok_any = True
        except OSError as e:
            errors.append(f"{base_dir}/default: {e}")

    # 7. Xresources fallback for X11 / XWayland clients (skipped inside Flatpak: no home access)
    if not IS_FLATPAK:
        try:
            xr = HOME / ".Xresources"
            old = xr.read_text(errors="replace") if xr.exists() else ""
            rows = [x for x in old.splitlines() if not x.startswith(("Xcursor.theme:", "Xcursor.size:"))]
            rows += [f"Xcursor.theme: {theme_id}", f"Xcursor.size: {int(size)}"]
            xr.write_text("\n".join(rows) + "\n", encoding="utf-8")
            if shutil.which("xrdb") and os.environ.get("DISPLAY"):
                run(["xrdb", "-merge", str(xr)])
            ok_any = True
        except OSError as e:
            errors.append(f"Xresources: {e}")


    os.environ["XCURSOR_THEME"] = theme_id
    os.environ["XCURSOR_SIZE"] = str(int(size))
    return ok_any, errors


def build_cli_command(extra_flag: str = "--random", entry_script: Path | None = None) -> str:
    """Return safe executable CLI command string for either Flatpak or native Python execution."""
    if IS_FLATPAK:
        flatpak_id = os.environ.get("FLATPAK_ID", APP_ID)
        return f"flatpak run {shlex.quote(flatpak_id)} {extra_flag}".strip()
    if entry_script is None:
        entry_script = Path(__file__).resolve().parent.parent / "main.py"
    return f"{shlex.quote(sys.executable)} {shlex.quote(str(entry_script.resolve()))} {extra_flag}".strip()


# --- 2-Way GNOME Global Shortcut Toggle ---
def is_gnome_shortcut_registered() -> bool:
    if not shutil.which("gsettings"):
        return False
    ok, raw = run(["gsettings", "get", GNOME_MEDIA_SCHEMA, "custom-keybindings"], timeout=2.0)
    if not ok:
        return False
    return GNOME_CUSTOM_SLOT in raw


def register_gnome_custom_shortcut(
    accel: str = "<Primary><Alt>r", entry_script: Path | None = None
) -> tuple[bool, str]:
    if not shutil.which("gsettings"):
        return False, tr("gnome_gsettings_missing")

    ok, raw = run(["gsettings", "get", GNOME_MEDIA_SCHEMA, "custom-keybindings"])
    if not ok:
        return False, tr("gnome_shortcut_read_failed", detail=raw)

    cleaned = raw.strip()
    if cleaned.startswith("@as "):
        cleaned = cleaned[4:].strip()
    try:
        paths = list(ast.literal_eval(cleaned)) if cleaned else []
    except Exception:
        paths = []

    if GNOME_CUSTOM_SLOT not in paths:
        paths.append(GNOME_CUSTOM_SLOT)
        formatted_list = "[" + ", ".join(f"'{p}'" for p in paths) + "]"
        ok_set, err_set = run(["gsettings", "set", GNOME_MEDIA_SCHEMA, "custom-keybindings", formatted_list])
        if not ok_set:
            return False, tr("gnome_shortcut_update_failed", detail=err_set)

    item_schema = f"{GNOME_MEDIA_SCHEMA}.custom-keybinding:{GNOME_CUSTOM_SLOT}"
    cmd = build_cli_command("--random", entry_script=entry_script)

    for key, val in (
        ("name", tr("gnome_shortcut_name")),
        ("command", cmd),
        ("binding", accel),
    ):
        ok_k, err_k = run(["gsettings", "set", item_schema, key, val])
        if not ok_k:
            return False, tr("gnome_shortcut_key_failed", key=key, detail=err_k)

    return True, tr("gnome_shortcut_registered", accel=accel, cmd=cmd)


def unregister_gnome_custom_shortcut() -> tuple[bool, str]:
    if not shutil.which("gsettings"):
        return False, tr("gnome_gsettings_missing")
    ok, raw = run(["gsettings", "get", GNOME_MEDIA_SCHEMA, "custom-keybindings"])
    if not ok:
        return False, raw
    cleaned = raw.strip()
    if cleaned.startswith("@as "):
        cleaned = cleaned[4:].strip()
    try:
        paths = [p for p in ast.literal_eval(cleaned) if p != GNOME_CUSTOM_SLOT] if cleaned else []
    except Exception:
        paths = []
    formatted_list = "[" + ", ".join(f"'{p}'" for p in paths) + "]" if paths else "@as []"
    ok_set, err_set = run(["gsettings", "set", GNOME_MEDIA_SCHEMA, "custom-keybindings", formatted_list])
    item_schema = f"{GNOME_MEDIA_SCHEMA}.custom-keybinding:{GNOME_CUSTOM_SLOT}"
    for key in ("name", "command", "binding"):
        run(["gsettings", "reset", item_schema, key])
    if not ok_set:
        return False, err_set
    return True, tr("gnome_shortcut_removed")


# --- 2-Way XDG Autostart & Background Portal ---
def _flatpak_autostart_portal(enable: bool) -> tuple[bool, str]:
    """Request background/autostart through the XDG Background portal (QtDBus)."""
    try:
        from PySide6.QtDBus import QDBus, QDBusConnection, QDBusMessage
    except ImportError:
        return False, tr("autostart_gdbus_missing")
    bus = QDBusConnection.sessionBus()
    if not bus.isConnected():
        return False, tr("autostart_portal_error", detail="D-Bus session bus unavailable")
    message = QDBusMessage.createMethodCall(
        "org.freedesktop.portal.Desktop",
        "/org/freedesktop/portal/desktop",
        "org.freedesktop.portal.Background",
        "RequestBackground",
    )
    message.setArguments(
        [
            "",
            {
                "reason": "Rotate Xcursor themes in background",
                "autostart": bool(enable),
                "commandline": ["cursor-shuffle", "--background"],
            },
        ]
    )
    reply = bus.call(message, QDBus.CallMode.Block, 5000)
    if reply.type() == QDBusMessage.MessageType.ErrorMessage:
        return False, tr("autostart_portal_error", detail="; ".join(str(a) for a in reply.arguments()))
    return True, tr("autostart_portal_sent")


def is_autostart_enabled() -> bool:
    return AUTOSTART_FILE.is_file()


def set_autostart_enabled(enabled: bool, entry_script: Path | None = None) -> tuple[bool, str]:
    if IS_FLATPAK:
        # The portal writes the host's ~/.config/autostart/<app-id>.desktop, exposed
        # inside the sandbox through --filesystem=xdg-config/autostart.
        return _flatpak_autostart_portal(enabled)

    try:
        if enabled:
            AUTOSTART_FILE.parent.mkdir(parents=True, exist_ok=True)
            cmd = build_cli_command("--background", entry_script=entry_script)
            content = (
                "[Desktop Entry]\n"
                "Type=Application\n"
                f"Name={APP_NAME}\n"
                "Comment=Rotate Xcursor themes in background\n"
                f"Exec={cmd}\n"
                f"Icon={APP_ID}\n"
                "Terminal=false\n"
                "X-GNOME-Autostart-enabled=true\n"
            )
            AUTOSTART_FILE.write_text(content, encoding="utf-8")
            return True, tr("autostart_file_created", path=AUTOSTART_FILE)
        else:
            if AUTOSTART_FILE.exists():
                AUTOSTART_FILE.unlink()
            return True, tr("autostart_disabled")
    except OSError as e:
        return False, str(e)


# --- Desktop App Grid Launcher Installer (Native) ---
def is_desktop_launcher_installed() -> bool:
    if IS_FLATPAK:
        return True
    return USER_APP_DESKTOP.is_file()


def set_desktop_launcher_installed(enabled: bool, entry_script: Path | None = None) -> tuple[bool, str]:
    if IS_FLATPAK:
        return True, tr("launcher_flatpak_managed")
    try:
        if enabled:
            USER_APP_DESKTOP.parent.mkdir(parents=True, exist_ok=True)
            cmd = build_cli_command("", entry_script=entry_script)
            project_root = (entry_script or Path(__file__).resolve().parent.parent / "main.py").resolve().parent
            svg_src = project_root / "data" / "icons" / "hicolor" / "scalable" / "apps" / f"{APP_ID}.svg"
            icon_val = APP_ID
            if svg_src.is_file():
                icon_dest = XDG_DATA_HOME / "icons" / "hicolor" / "scalable" / "apps" / f"{APP_ID}.svg"
                icon_dest.parent.mkdir(parents=True, exist_ok=True)
                shutil.copy2(svg_src, icon_dest)
            content = (
                "[Desktop Entry]\n"
                "Type=Application\n"
                f"Name={APP_NAME}\n"
                "Comment=Manage and rotate Linux Xcursor themes\n"
                f"Exec={cmd}\n"
                f"Icon={icon_val}\n"
                "Terminal=false\n"
                "Categories=Settings;DesktopSettings;Utility;\n"
                "Keywords=cursor;mouse;pointer;xcursor;theme;gnome;\n"
            )
            USER_APP_DESKTOP.write_text(content, encoding="utf-8")
            if shutil.which("update-desktop-database"):
                run(["update-desktop-database", str(USER_APP_DESKTOP.parent)], timeout=2.0)
            return True, tr("launcher_installed", path=USER_APP_DESKTOP)
        else:
            if USER_APP_DESKTOP.exists():
                USER_APP_DESKTOP.unlink()
            return True, tr("launcher_removed")
    except OSError as e:
        return False, str(e)


# --- 2-Way Flatpak User Override Toggle (for other Flatpak apps on host) ---
def is_flatpak_override_supported() -> bool:
    return (not IS_FLATPAK) and bool(shutil.which("flatpak"))


def is_flatpak_cursor_override_enabled() -> bool:
    if not is_flatpak_override_supported():
        return False
    ok, out = run(["flatpak", "override", "--user", "--show"], timeout=3.0)
    if not ok:
        return False
    return "xdg-data/icons:ro" in out or "~/.icons:ro" in out


def set_flatpak_cursor_override(enabled: bool) -> tuple[bool, str]:
    if not is_flatpak_override_supported():
        return False, tr("flatpak_cli_missing")
    if enabled:
        ok, out = run(
            [
                "flatpak",
                "override",
                "--user",
                "--filesystem=~/.icons:ro",
                "--filesystem=xdg-data/icons:ro",
                "--filesystem=xdg-config/gtk-3.0:ro",
                "--filesystem=xdg-config/gtk-4.0:ro",
            ],
            timeout=5.0,
        )
        return ok, tr("flatpak_override_granted") if ok else out
    else:
        ok, out = run(
            [
                "flatpak",
                "override",
                "--user",
                "--nofilesystem=~/.icons",
                "--nofilesystem=xdg-data/icons",
                "--nofilesystem=xdg-config/gtk-3.0",
                "--nofilesystem=xdg-config/gtk-4.0",
            ],
            timeout=5.0,
        )
        return ok, tr("flatpak_override_revoked") if ok else out


def send_ipc_command(command: str, timeout_ms: int = 350) -> tuple[bool, str]:
    sock = QLocalSocket()
    sock.connectToServer(IPC_SERVER_NAME)
    if not sock.waitForConnected(timeout_ms):
        return False, ""
    sock.write(command.encode("utf-8"))
    sock.flush()
    if sock.waitForReadyRead(1000):
        resp = bytes(sock.readAll()).decode("utf-8", errors="replace").strip()
    else:
        resp = "OK"
    sock.disconnectFromServer()
    return True, resp
