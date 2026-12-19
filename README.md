<div align="center">

# Cursor Shuffle

**Manage, preview and *shuffle* Xcursor themes on Linux — with native Windows cursor (.cur/.ani) import built right into the app.**

[![Release](https://img.shields.io/github/v/release/tx207/cursor-shuffle?style=flat-square&color=3584e4)](https://github.com/tx207/cursor-shuffle/releases)
[![License: GPL-3.0](https://img.shields.io/badge/license-GPL--3.0-blue?style=flat-square)](LICENSE)
[![Python 3.10+](https://img.shields.io/badge/python-3.10%2B-3776AB?style=flat-square&logo=python&logoColor=white)](https://www.python.org/)
[![Platform](https://img.shields.io/badge/platform-Linux%20%7C%20Windows-brightgreen?style=flat-square&logo=linux)](https://github.com/tx207/cursor-shuffle)
[![PySide6](https://img.shields.io/badge/PySide6-Qt6-41CD52?style=flat-square&logo=qt&logoColor=white)](https://doc.qt.io/qtforpython-6/)

![Cursor Shuffle main window with separately downloaded BLZ cursor themes](assets/show_case.gif)

*Demo — theme library, live cursor previews and the main actions.*

**Themes shown are not bundled.** To use the BLZ cursors shown here, download a pack from [BLZ’s Ko-fi Shop](https://ko-fi.com/blz_404/shop), then choose **Import cursor ZIP…** in the library.

</div>

## 🧭 Quick Summary

> **Free, open-source mouse cursor theme manager and automatic shuffler for Linux and Windows** — preview, import, organize and rotate cursor themes automatically.

| Key fact | Details |
|---|---|
| **Best for** | An automatic cursor changer, animated previews, or a different pack per pointer role |
| **Platforms** | Linux — GNOME, KDE, XFCE, Hyprland · Windows — Registry + Win32 integration |
| **Cursor formats** | Xcursor themes and Windows `.cur`/`.ani` packs (native on Windows; `win2xcur` conversion on Linux) |
| **Automation** | One Shuffle Bag mechanism with six triggers: interval, press count, startup, scheduled times, per-role, idle |
| **Customization** | Pin a pack to pointer, text, wait, resize and other roles while shuffling the rest |
| **Bundled themes** | **None** — import your own packs or use the BLZ channels below |
| **License** | GPL-3.0-only |

It is a desktop utility, not a cursor-pack download service.

## 🎯 Quick Start

**Windows**
- **Installer (recommended):** `Cursor_Shuffle_Setup_<version>_x64.exe` from the [latest release](https://github.com/tx207/cursor-shuffle/releases/latest) — per-user install to `%LOCALAPPDATA%\Cursor Shuffle`, Start Menu shortcut, optional desktop shortcut & autostart.
- **Portable:** `Cursor_Shuffle_Portable_<version>_x64.zip` — extract anywhere and run `cursor-shuffle.exe`; no admin rights required.

**Linux (AppImage)** — download the latest AppImage from the [latest release](https://github.com/tx207/cursor-shuffle/releases/latest), then:

```bash
chmod +x /path/to/downloaded.AppImage
/path/to/downloaded.AppImage
```

First run installs a `.desktop` entry into `~/.local/share/applications` so it appears in the App Grid.

**From source**

```bash
git clone https://github.com/tx207/cursor-shuffle.git
cd cursor-shuffle
./run.sh    # Linux: creates .venv, installs PySide6, launches the app
```

```powershell
# Windows (PowerShell)
py -m venv .venv
.venv\Scripts\python.exe -m pip install -r requirements.txt
.venv\Scripts\python.exe main.py
```

> **No bundled cursor packs** — on first launch use **Download BLZ cursor packs…** in the library to add sets from the official BLZ channels, or import Windows `.cur`/`.ani` packs.

**Data locations**

```
Windows  %APPDATA%\cursor-shuffle\              settings.json, backups
         %LOCALAPPDATA%\cursor-shuffle\themes\  imported cursor themes
         %LOCALAPPDATA%\cursor-shuffle\cache\   cache files
Linux    ~/.config/cursor-shuffle/              settings.json, cursor-originals/
         ${XDG_DATA_HOME:-~/.local/share}/icons/<Theme>/  user Xcursor themes
         ~/.cache/cursor-shuffle/               cache
```

On Flatpak, cursor themes use the app's private `XDG_DATA_HOME/icons/` directory.

---

## 📥 BLZ Cursor Packs — Where to Download

The app ships **without themes**. Use **Quick add cursor themes → BLZ · Ko-fi** in the library to browse BLZ’s shop, then use **Import cursor ZIP…** to add the downloaded Windows cursor pack. For other formats, use the **Import** menu. **Windows imports `.cur`/`.ani` natively; Linux converts them to Xcursor through `win2xcur`.**

[![Support BLZ on Ko-fi](https://img.shields.io/badge/Ko--fi-Support%20BLZ-FF5E5B?logo=kofi&style=for-the-badge)](https://ko-fi.com/blz_404)
[![Browse BLZ's Ko-fi Shop](https://img.shields.io/badge/Ko--fi%20Shop-Cursor%20Packs-FF5E5B?logo=kofi&style=for-the-badge)](https://ko-fi.com/blz_404/shop)

- **BLZ Ko-fi:** <https://ko-fi.com/blz_404> · **Shop:** <https://ko-fi.com/blz_404/shop> — support BLZ directly on Ko-fi or browse purchasable cursor packs. When sharing or crediting a pack, also link to its original post on [X](https://x.com/BLZ_pixel) or [Pixiv](https://www.pixiv.net/users/5180178).

**Official BLZ channels**

- **X (Twitter):** [x.com/BLZ_pixel](https://x.com/BLZ_pixel) — BLZ's side account for pixel art and cursor sets; the canonical address to DM for permission and to link credit for packs you use.
- **Pixiv:** [pixiv.net/users/5180178](https://www.pixiv.net/users/5180178) — the `BLZ_部落長` page, an archive of cursor sets with previews and original download links.

**Third-party aggregators (unofficial)**

- **VSThemes:** [vsthemes.org/en/cursors/anime/72070-vivian-zzz.html](https://vsthemes.org/en/cursors/anime/72070-vivian-zzz.html) — example community listing; use it to discover packs, but credit the original posts on X or Pixiv.

---

## ✨ Highlights

| Feature | Description |
|---|---|
| **One random mechanism + 6 triggers** | Shuffle Bag (draw without repetition) fires on: timer, N presses, startup, scheduled times, per-role, idle |
| **Pin per cursor role** | Fix a specific pack for pointer, text, wait, resize, etc. |
| **Windows `.cur`/`.ani` import** | ZIP/folder → native CUR/ANI + Registry on Windows; Xcursor conversion via `win2xcur` on Linux |
| **Live previews** | Hover a tile to try the exact cursor (hotspot + animation) |
| **Cross-platform** | Linux: GNOME/KDE/XFCE/Hyprland · Windows: Registry + Win32 APIs |
| **Backup & restore** | Portable ZIP with themes + settings; no automatic cross-OS format conversion |
| **System tray & hotkeys** | Global shortcut (`Ctrl+Alt+R`), autostart, single-instance |

---

## 🎲 One Random Mechanism — Six Trigger Situations

There is exactly **one** random mechanism: the **Shuffle Bag** — every theme in the pool is used once in random order before reshuffling. You choose which situation fires it:

| Situation | How it works | Tuning |
|---|---|---|
| **Time interval** | Rotates every N minutes | Interval (min), reset on manual |
| **After N presses** | Rotates after N Shuffle presses | Presses per rotation (1–100) |
| **On startup** | Rotates once after launch | Delay (0–60 s) |
| **Scheduled times** | Rotates at specific clock times | `HH:MM` list (e.g. `08:00,18:00`) |
| **Per cursor function** | Each role drawn independently | % roles randomised (10–100%) |
| **When idle** | Rotates after N minutes idle | Idle threshold (1–480 min) |

**Conflicts flagged in UI:** per-role + pinned cursors, very short interval + low press count, idle + timer (auto-cooldown prevents double-fire).

> Wayland blocks system-wide click tracking, so "After N presses" counts *shuffle requests* (button, hotkey, CLI) — consistent on both Wayland and X11.

---

## 📌 Pin a Fixed Cursor Per Role

In **Automation ▸ Pin a fixed cursor per role**, choose one pack for each of the 15 canonical roles. That role *always* uses that pack's cursor, regardless of shuffle; changes apply instantly.

---

## 🪟 Windows Cursor Import — No Manual Conversion

1. Open **Import** and look under **Windows cursors (.cur / .ani)**.
2. Choose a ZIP pack, a folder (either can contain `install.inf`), or a single `.cur` / `.ani` file.
3. Roles are read from `install.inf` (or inferred from filenames like `Arrow.cur`, `Wait.ani`, `Hand.cur`) and installed to the Windows Registry (`HKCU\Control Panel\Cursors`).

- **Windows:** no `win2xcur` needed — `.cur`/`.ani` paths are written directly to the Registry; Windows handles DPI scaling.
- **Linux:** CUR/ANI files are converted with `win2xcur`, with setup guidance if it is missing.
- **Backups:** Use the separate **Backup** menu to create or restore a ZIP. It preserves stored formats; it does not convert backups between Windows and Linux.

---

## ⌨️ Shortcuts & CLI

| Action | How |
|---|---|
| Shuffle now | *Shuffle now* button, `Ctrl+Alt+R`, tray, `cursor-shuffle --random` |
| Force shuffle (ignore counter) | `cursor-shuffle --shuffle-force` |
| Set triggers | `cursor-shuffle --set-triggers timer,clicks` (ids: `timer`, `clicks`, `startup`, `schedule`, `per_role`, `idle`) |
| Apply theme by ID | `cursor-shuffle --apply <theme-id>` |
| Set cursor size | `cursor-shuffle --size 32` |
| Show status (JSON) | `cursor-shuffle --status` |
| Run in background | `cursor-shuffle --background` |
| Global hotkey (GNOME) | Enable on Automation tab |

Single-instance: invoking `cursor-shuffle` again raises the existing window.

---

## 🛠️ Development & Packaging

```bash
# Tests (headless Qt)
QT_QPA_PLATFORM=offscreen python3 -m pytest tests/ -q

# Linux: build AppImage
pip install pyinstaller
./build-appimage.sh        # -> Cursor_Shuffle-<version>-x86_64.AppImage

# Windows: build installer (on Windows or in CI)
.venv\Scripts\pip.exe install pyinstaller pillow
.venv\Scripts\python.exe -m PyInstaller cursor-shuffle-win.spec
.\build-windows.ps1        # -> Setup exe + Portable ZIP
```

**CI/CD:** GitHub Actions builds both platforms on tag push (`v*`):
- `ubuntu-latest` → AppImage (zstd compressed, FUSE 3 runtime)
- `windows-latest` → NSIS installer + Portable ZIP

---

## 📦 Compact Architecture

```
main.py                     thin entrypoint (--version needs no Qt)
cursor_shuffle/
├── app.py                  CLI + GUI bootstrap (lazy Qt imports)
├── platform_factory.py     runtime OS detection -> backend
├── platform_backend.py     Linux: gsettings/dconf/GTK/KDE/Hyprland
├── windows/
│   └── platform_backend.py Windows: Registry/Win32/hotkeys
├── ui.py                   PySide6 UI (toasts, progress, async previews)
├── randomizer.py           Shuffle Bag + triggers + pins + migration
├── cur_image.py            CUR/ANI decoder + animated frames
├── windows_cursor.py       pack import + install.inf + win2xcur
├── xcursor.py              Xcursor parser (QImage), LRU cache, scanner
├── cursor_customization.py theme remapping + per-role mixed themes
├── backup.py               portable backup/restore (manifest + themes)
├── distro_info.py          os-release based distribution detection
├── gnome_cursor_theme.py   cursors_scalable generator for GNOME Shell
├── archive_safe.py         safe ZIP/TAR extraction (path traversal protection)
└── i18n.py                 translation (vi/en)
```

---

## ❓ Troubleshooting

| Issue | Fix |
|---|---|
| **Cursor doesn't change in some windows** | Close/reopen affected apps (Flatpak/XWayland on Linux; Explorer on Windows) |
| **No tray icon on GNOME** | Enable *App Indicator* extension or use "Minimize to Dock" close behavior |
| **Windows import fails** | Ensure `.cur`/`.ani` files are valid; check `install.inf` format |
| **Theme not in library** | Needs `index.theme` + `cursors/` folder; press *Refresh* after manual copy |

---

## 📄 License

GPL-3.0 — see [LICENSE](LICENSE)

<div align="center">

⭐ **Star this repo** if Cursor Shuffle makes your desktop feel more alive every day.

</div>
