<div align="center">

# Cursor Shuffle

**Manage, preview and *shuffle* Xcursor themes on Linux — with native Windows cursor (.cur/.ani) import built right into the app.**

[![Release](https://img.shields.io/github/v/release/tx207/cursor-shuffle?style=flat-square&color=3584e4)](https://github.com/tx207/cursor-shuffle/releases)
[![License: GPL-3.0](https://img.shields.io/badge/license-GPL--3.0-blue?style=flat-square)](LICENSE)
[![Python 3.10+](https://img.shields.io/badge/python-3.10%2B-3776AB?style=flat-square&logo=python&logoColor=white)](https://www.python.org/)
[![Platform](https://img.shields.io/badge/platform-Linux%20(GNOME%20Wayland%20%2F%20X11)-brightgreen?style=flat-square&logo=linux)](https://github.com/tx207/cursor-shuffle)
[![PySide6](https://img.shields.io/badge/PySide6-Qt6-41CD52?style=flat-square&logo=qt&logoColor=white)](https://doc.qt.io/qtforpython-6/)

![Cursor Shuffle main window](assets/screenshot-main.png)

*Main window — theme library, live cursor previews and the main actions.*

</div>

## BLZ cursor packs — where to download

Cursor Shuffle ships without bundled themes. The packs used most with this app are the cursor sets by **BLZ** — grab them from the official channels below, then use **Import** in the app to add them to your library (Windows `.cur`/`.ani` packs are converted automatically):

**Official BLZ channels**

- **X (Twitter) — Pixel & Cursor:** [x.com/BLZ_pixel](https://x.com/BLZ_pixel) — BLZ's dedicated side account for pixel art and mouse cursor sets. This is the canonical address to DM for permission and to link credit directly for packs you use.
- **Pixiv:** [pixiv.net/users/5180178](https://www.pixiv.net/users/5180178) — the `BLZ_部落長` page, a full archive of cursor sets with preview images and the original download links (usually in each post's description or in pinned posts on X).

**Third-party aggregators (unofficial)**

- [ko-fi.com/blz_404](https://ko-fi.com/blz_404)
- **VSThemes:** [vsthemes.org/en/user/BLZ/](https://vsthemes.org/en/user/BLZ/) — a community archive that re-uploads BLZ's cursor sets. Use it only to look up which packs exist; credits/links inside Cursor Shuffle should point straight to the original posts on [X](https://x.com/BLZ_pixel) or Pixiv.

> On first launch, Cursor Shuffle also shows a short guide box with these links and the import steps — you can reopen it any time via **Import ▸ Download BLZ cursor packs…** or the tray menu.

> **Coming from Cursor Manager 1.x?** This release is **v1.0.0** under the new name **Cursor Shuffle**. Legacy config in `~/.config/cursorpack-manager/` is **auto-migrated** to `~/.config/cursor-shuffle/` on first run — no themes or settings are lost.
> **No bundled cursor packs** — Cursor Shuffle ships **without any themes or cursor packs included**. You must import BLZ cursor packs (via the links above) or Windows `.cur`/`.ani` packs using the **Import** button. The app converts Windows cursors to Xcursor automatically.

## Highlights

- **One single random mechanism + 6 selectable trigger situations** — the Shuffle Bag (draw without repetition) is always how the next theme is picked; *you* choose when it fires: on a time interval, after N Shuffle presses, at startup, at fixed times of day, per cursor function, or when the machine is idle. Several situations can be on at once, and the app flags pairs that can conflict.
- **Pin a fixed cursor per role** — pick one pack for each cursor role (pointer, text, wait, …) to always use that pack's cursor for that role, whatever the current draw picks.
- **Built-in Windows cursor import** — pick a `.zip` or folder of `.cur`/`.ani` files (with `install.inf` if present); the app converts them to Xcursor, builds all 15 canonical roles with symlink aliases and an `index.theme`, and installs straight into `~/.local/share/icons`.
- **Previews that look like the real desktop** — cursor images render at the true scaled size in their tile, hovering a preview tile uses that very cursor (hotspot and animation included), with light/dark background toggle and parent-theme inheritance.
- **Smooth even with huge libraries** — theme scanning, preview frame decoding and Windows conversion all run on background threads with a progress bar; thumbnails/frames are LRU-cached so the UI never freezes.
- **Deep GNOME & Flatpak integration** — applies via `gsettings` for GNOME Shell (Wayland/X11), syncs GTK 3/4, KDE, XFCE, Hyprland and `~/.Xresources`; background autostart, system-wide GNOME shortcut, autostart entry, system tray.
- **Backup & restore across distros** — **Import ▸ Create backup (ZIP)** packs every user theme plus your settings into one portable archive; **Import ▸ Restore from backup…** brings it back on any other distribution or machine (settings are sanitized so only portable values travel).
- **Instant feedback** — toasts/banners on apply and import success, countdown to the next rotation, clear import/convert status with a Cancel button.

## One random mechanism — six trigger situations

There is exactly **one** random mechanism: the **Shuffle Bag** — every theme in the pool (the themes ticked in the library, or per the *Pool source* option) is used exactly once in random order before the bag is reshuffled, and the active theme is never drawn back-to-back. What you choose instead is **which situation fires it** — open the **Automation** tab and tick any combination. **Every situation can be toggled independently and has its own tunable parameters** (intervals, press counts, clock times, mix ratio, …), all clamped to safe ranges so a bad value can't break anything:

| Situation | How it works | Extra tuning |
|---|---|---|
| **Time interval** | Rotates once every N minutes; the countdown shows right on the Automation tab. | *Interval* (minutes); optional reset of the countdown on manual shuffle |
| **After N Shuffle presses** | Only really rotates after every **N** presses of *Shuffle now* / in-app hotkey / tray / `--random`; progress shows as `x/N`. | *Presses per rotation* (1–100) |
| **On app startup** | Rotates once shortly after Cursor Shuffle launches. | *Wait after launch* (0–60 seconds) |
| **At fixed times of day** | Rotates when the clock hits the times you enter. | Comma-separated `HH:MM` list, e.g. `08:00,12:00,18:00` |
| **Randomise per cursor function** | On every activation, each cursor role (default, link, text, wait, resize directions, …) is drawn **independently** from a different pool theme and merged into a mixed theme. | *Share of roles randomised each time* (10–100%; the rest keep the base theme) and *never reuse the previous mix's source* toggle |
| **When the machine is idle** | Rotates after N minutes without mouse/keyboard activity (read via `xprintidle`, X11 only). | *Idle after* (minutes) |

**Conflicting situation pairs** are flagged right in the UI (with an explanation):

- *Per-function random* + *pinned cursors*: pinned roles stay fixed to their chosen pack and skip the per-function draw.
- *Very short interval* + *tiny press count*: the cursor may change dizzyingly often.
- *Idle / fixed times* + *time interval*: two independent schedules can fire back-to-back — the app enforces a minimum gap between automatic rotations (default 20 s, adjustable under *Minimum gap*, 0–600 s) to avoid that.

> **Note on the “After N Shuffle presses” situation:** Wayland deliberately does **not** let regular apps track system-wide mouse clicks (for security reasons), so Cursor Shuffle counts *shuffle requests* (Shuffle button, hotkey, tray, CLI) instead of clicks across the whole desktop. It is the only approach that behaves consistently on both GNOME Wayland and X11.

## Pin a fixed cursor per role

In the **Automation** tab, under *Pin a fixed cursor per role*: choose one pack for each cursor role (all 15 canonical roles) to **always** use that pack's cursor for that role — even when Shuffle draws a different theme, or when randomising per function. Changes take effect and are applied to the desktop immediately; pick *Not pinned* to unpin a role.

## Windows cursor import — no manual conversion

1. Click **Import ▸ Windows cursor (.zip of .cur/.ani)** or **… (folder of .cur/.ani)**.
2. Choose your Windows cursor pack (folder or ZIP — it may contain an `install.inf`).
3. The app works in the background: it reads the role mapping from `install.inf` (or infers it from file names like `Arrow.cur`, `Wait.ani`, `Hand.cur`…), converts `.cur`/`.ani` to Xcursor with [`win2xcur`](https://pypi.org/project/win2xcur/) (multiple sizes, hotspot and animation preserved), builds all 15 canonical roles with symlink aliases and an `index.theme`, and installs into `~/.local/share/icons`.

*Screen recording of importing a Windows pack: background progress, then a confirmation toast and the new theme ready in the library.*

### Installing `win2xcur` (Required for Windows Cursor Import)

Cursor Shuffle converts `.cur`/`.ani` with the [`win2xcur`](https://pypi.org/project/win2xcur/) tool installed on your machine (a **one-time** install). If it is missing, the app shows a setup guide as soon as you click Import — the dialog pre-selects the distribution it detects from `os-release`, lets you copy each command or browse straight to an already-installed `win2xcur` binary, and its **Re-check** button unlocks Import without restarting the app.

> **Flatpak note:** the Flatpak sandbox cannot run the host's `win2xcur`, so Windows `.cur`/`.ani` import is only available in native installs (AppImage, source, distro package). The Flatpak build still imports Xcursor themes (ZIP/TAR/folder) and can create/restore backups.

```bash
# Ubuntu / Debian / Kali / Mint / Pop!_OS — Step 1: image libraries + pipx
sudo apt update && sudo apt install -y pipx imagemagick
# Step 2: install win2xcur
pipx install win2xcur
```

```bash
# Fedora / RHEL / Rocky / Alma — Step 1
sudo dnf install -y pipx ImageMagick ImageMagick-libs
# Step 2
pipx install win2xcur
```

```bash
# Arch / Manjaro / EndeavourOS — Step 1
sudo pacman -S --needed pipx imagemagick
# Step 2
pipx install win2xcur
```

```bash
# openSUSE Tumbleweed / Leap — Step 1
sudo zypper install -y pipx ImageMagick
# Step 2
pipx install win2xcur
```

```bash
# Alpine Linux — Step 1
sudo apk add pipx imagemagick imagemagick-jpeg
# Step 2
pipx install win2xcur
```

On any other distribution (Void, NixOS, Gentoo, …) install ImageMagick (`libMagickWand`) and `pipx` with your package manager, then run `pipx install win2xcur` — the guide dialog's *Other / unknown distribution* entry shows the generic fallback commands, and the **Select win2xcur binary…** button accepts any executable path.

**Quick fixes:**

- **Missing `libMagickWand`** (win2xcur errors while converting a file): install your distro's ImageMagick package from Step 1 above (`imagemagick` on Ubuntu/Debian, plus `ImageMagick-libs` on Fedora), then retry the import — no need to reinstall `win2xcur`.
- **The app says `win2xcur` is not found even though you installed it with pipx**: an AppImage launched from GNOME does not inherit your terminal's `PATH`. Cursor Shuffle searches in the order `PATH` → `~/.local/bin/win2xcur` → `/usr/local/bin/win2xcur` → `/usr/bin/win2xcur`, so just press **Re-check** in the guide dialog; if it still isn't found, verify with `ls ~/.local/bin/win2xcur` in a terminal.

Import also supports the familiar Xcursor formats: **ZIP/TAR archives** and **theme folders** — all extracted safely (path traversal and symlinks escaping the target folder are blocked).

![Automation tab with shuffle situations](assets/screenshot-automation.png)

*Automation tab: shuffle trigger situations, per-role pinning, GNOME/Flatpak integration and the system tray.*

## Installation

### AppImage (recommended)

```bash
chmod +x Cursor_Shuffle-*-x86_64.AppImage
./Cursor_Shuffle-*-x86_64.AppImage
```

The AppImage uses a **static FUSE 3 runtime**, so it runs on newer distros that only ship FUSE 3 (Ubuntu 24.04+, Fedora…) without needing `libfuse2`. On a machine with no FUSE at all, run it with:

```bash
APPIMAGE_EXTRACT_AND_RUN=1 ./Cursor_Shuffle-*-x86_64.AppImage
```

On first run from the AppImage file, the app installs a shortcut into the GNOME App Grid by itself.

> **No bundled cursor packs** — The AppImage/Flatpak/source install does **not** include any cursor packs or themes. On first launch, use **Import ▸ Download BLZ cursor packs…** to add cursor sets from the official BLZ channels, or import Windows `.cur`/`.ani` packs.

### Flatpak (from source)

The manifest lives at [`flatpak/io.github.tx207.cursor-shuffle.yml`](flatpak/io.github.tx207.cursor-shuffle.yml) (before publishing, update the manifest's `tag`/`commit` to the release):

```bash
flatpak-builder --user --install --force-clean build-dir \
  flatpak/io.github.tx207.cursor-shuffle.yml
flatpak run io.github.tx207.cursor-shuffle
```

### Run from source

Needs Python ≥ 3.10. Fastest way:

```bash
git clone https://github.com/tx207/cursor-shuffle.git
cd cursor-shuffle
./run.sh            # creates a .venv and installs PySide6 if needed
```

Or manually:

```bash
python3 -m venv .venv
. .venv/bin/activate
pip install -r requirements.txt
python3 main.py
```

## Quick usage

- **Tick themes** in the left column to put them in the shuffle pool; use the *User / System / Shuffle pool* filters and the *Random ▾* menu to quickly select all user themes or none.
- **Hover a preview tile** to try the exact cursor image (animation included) inside the app; the grid below shows every cursor of the theme, including what is inherited from the parent theme.
- **Apply a theme** with the *Apply theme* button (or double-click it) — the app syncs GNOME/GTK/KDE/… and shows a confirmation toast.
- **Change size** with the slider or the 16/24/32/48/64 px stops; turn on *Instant* to apply while dragging.
- **Remap a single cursor role**: pick a *Cursor role* → *Use image* in the preview pane (e.g. use the `pointer` image for `default`), *Default* to restore that one role, *Restore originals* to clear every remap.

### Shortcuts & CLI

| Action | How |
|---|---|
| Shuffle now (counts toward N when the *After N presses* situation is on) | *Shuffle now* button, in-window shortcut `Ctrl+Alt+R` (editable), tray, or `cursor-shuffle --random` |
| Rotate immediately, ignoring the counter | `cursor-shuffle --shuffle-force` |
| Toggle shuffle situations from the terminal | `cursor-shuffle --set-triggers timer,clicks` (ids: `timer`, `clicks`, `startup`, `schedule`, `per_role`, `idle`); list them with `--list-triggers`. The legacy `--set-mode per_click` is still accepted and maps to the matching situation |
| Apply a theme by id | `cursor-shuffle --apply <theme-id>` |
| Set size | `cursor-shuffle --size 32` |
| Show status | `cursor-shuffle --status` |
| Run in background (at login) | `cursor-shuffle --background` |
| GNOME global shortcut | Enable on the Automation tab — registers a system shortcut so you can shuffle even while the app window is hidden |

The app is **single-instance**: invoking `cursor-shuffle` again brings the running window to the front instead of opening a new one.

## Configuration & data

| Location | Contents |
|---|---|
| `~/.config/cursor-shuffle/settings.json` | All settings (shuffle situations, pinned roles, pool, size, shortcuts…) |
| `~/.cache/cursor-shuffle/` | Cache for background tasks (import staging lives in the config dir) |
| `~/.local/share/icons/<Theme>/` | User themes — where Windows and Xcursor imports are installed |
| `~/.config/cursor-shuffle/cursor-originals/` | Backup of original cursors made when you remap individual roles |

On Flatpak these paths live inside the sandbox data dir; the app uses `--filesystem=xdg-data/icons:create` and `~/.icons` (optional override) so themes show up correctly on the host.

### Backup, restore & moving between distros

**Import ▸ Create backup (ZIP)…** writes a self-describing archive (`cursor-shuffle-backup/manifest.json`, `settings.json`, `themes/<id>/…`) containing every valid user theme in `~/.local/share/icons` plus all portable settings. Keep it next to your dotfiles or transfer it to another laptop: on the target machine, install Cursor Shuffle and use **Import ▸ Restore from backup…** — theme folders are replaced or added, settings are applied (session-bound keys such as the active theme and shuffle bag are intentionally left out), and a safety backup of the current setup is created under `~/.config/cursor-shuffle/backups/` first. Relative symlinks inside a theme are preserved; absolute links or paths escaping a theme are rejected while creating and restoring the archive.

## Development & packaging

```bash
# Tests (headless Qt)
QT_QPA_PLATFORM=offscreen python3 -m pytest tests/ -q

# Build the AppImage: needs a .venv with PySide6 + PyInstaller
pip install pyinstaller
./build-appimage.sh        # -> Cursor_Shuffle-<version>-x86_64.AppImage
```

The bundle is aggressively slimmed down: the PyInstaller spec drops unused Qt modules (WebEngine, QML/Quick, 3D, SQL, Multimedia…), strips all binaries/libraries, and removes `__pycache__`/tests/headers/spare translations from the AppDir. The AppImage is compressed with **zstd** — the static FUSE 3 runtime can only mount gzip/zstd, not xz, so xz would make the AppImage fail to start on FUSE3-only distros. If you build your own xz-capable runtime, force it with `APPIMAGE_COMP=xz ./build-appimage.sh`.

Build-time environment variables: `APPIMAGETOOL` (path to appimagetool), `APPIMAGETOOL_RUNTIME_FILE` (explicit FUSE 3 runtime), `APPIMAGE_COMP`.

### Compact architecture

```
main.py                     thin entrypoint (--version needs no Qt)
cursor_shuffle/
├── app.py                  CLI + GUI bootstrap (lazy Qt imports)
├── ui.py                   PySide6 UI (toasts, progress, async previews)
├── randomizer.py           Shuffle Bag + trigger situations + role pins + config migration
├── windows_cursor.py       .cur/.ani conversion + install.inf -> Xcursor
├── xcursor.py              Xcursor parser (QImage for threads), LRU cache, scanner
├── cursor_customization.py theme remapping + per-role mixed themes
├── backup.py               portable backup/restore (manifest + themes + settings)
├── distro_info.py          os-release based distribution detection
├── platform_backend.py     gsettings/dconf/GTK/KDE/Hyprland, autostart, IPC
└── gnome_cursor_theme.py   generates cursors_scalable for GNOME Shell
```

## Troubleshooting

- **Cursor doesn't change in some old windows** — a few already-open Flatpak/XWayland windows need to be closed and reopened to pick up the new theme or size.
- **No tray icon on GNOME** — GNOME hides the tray by default; enable the *App Indicator* extension or use the “Minimize to Dock” close behavior.
- **Windows import reports missing `win2xcur` / `libMagickWand`** — see [Installing `win2xcur`](#installing-win2xcur-required-for-windows-cursor-import) above.
- **A theme doesn't show in the library** — a valid theme needs an `index.theme` and a `cursors/` folder; press *Refresh* to rescan after copying a theme into `~/.local/share/icons` by hand.

## License

GPL-3.0

---
<div align="center">

Press ⭐ if Cursor Shuffle makes your desktop feel more alive every day.

</div>
