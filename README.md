<div align="center">

# Cursor Shuffle

**Manage, preview and shuffle cursor themes on Linux and Windows.**

[![Release](https://img.shields.io/github/v/release/tx207/cursor-shuffle?style=flat-square&color=3584e4)](https://github.com/tx207/cursor-shuffle/releases)
[![License: GPL-3.0](https://img.shields.io/badge/license-GPL--3.0-blue?style=flat-square)](LICENSE)
[![Python 3.10+](https://img.shields.io/badge/python-3.10%2B-3776AB?style=flat-square&logo=python&logoColor=white)](https://www.python.org/)
[![Platform](https://img.shields.io/badge/platform-Linux%20%7C%20Windows-brightgreen?style=flat-square)](https://github.com/tx207/cursor-shuffle)

![Cursor Shuffle main window](assets/screenshot-main.png)

</div>

## Quick start

Download an asset whose filename matches the release you selected. If a release does not yet contain a Windows asset, use the source/build instructions below rather than an artifact from an older release.

### Windows

- **Installer:** run `Cursor_Shuffle_Setup_1.1.0_x64.exe`. Installation is per-user; administrator rights are not required.
- **Portable:** extract `Cursor_Shuffle_Portable_1.1.0_x64.zip` and run `cursor-shuffle.exe`.

### Linux

```bash
chmod +x Cursor_Shuffle-1.1.0-x86_64.AppImage
./Cursor_Shuffle-1.1.0-x86_64.AppImage
```

### From source

**Linux**

```bash
python3 -m venv .venv
.venv/bin/pip install -r requirements.txt
.venv/bin/python main.py
```

**Windows (PowerShell)**

```powershell
python -m venv .venv
.venv\Scripts\pip.exe install -r requirements.txt
.venv\Scripts\python.exe main.py
```

Cursor Shuffle does not bundle cursor packs.

## BLZ cursor packs

The app's **Import → Download BLZ cursor packs…** dialog lists the same channels. **Both Ko-fi links are deliberately highlighted with a star, a bordered pink panel and a stronger button**, above the other BLZ links.

### Official channels

- **X / Pixel & Cursor:** [x.com/BLZ_pixel](https://x.com/BLZ_pixel) — contact BLZ for permission and credit.
- **Pixiv:** [pixiv.net/users/5180178](https://www.pixiv.net/users/5180178) — packs, previews and original download links.
- ⭐ **Ko-fi:** [**ko-fi.com/blz_404**](https://ko-fi.com/blz_404) — highlighted in the app.
- ⭐ **Ko-fi shop:** [**ko-fi.com/blz_404/shop**](https://ko-fi.com/blz_404/shop) — also highlighted in the app.

### Unofficial aggregators

- **VSThemes:** [example community listing](https://vsthemes.org/en/cursors/anime/72070-vivian-zzz.html). Credit and link back to the original BLZ post whenever possible.

## Features

- One Shuffle Bag with timer, N shuffle-button presses, startup, scheduled local times, per-role and idle triggers.
- Automatic cooldown for background triggers; manual and force requests bypass it.
- Independent per-role bags, pinned roles and deterministic mixed themes.
- Asynchronous Xcursor/CUR/ANI previews with hotspots and animation delays.
- Native Windows Registry backend and Linux GNOME/KDE/XFCE/Hyprland integration.
- Validated backup/restore, single instance, tray, autostart and global shortcut.

“After N presses” counts **Shuffle requests in Cursor Shuffle** (button, hotkey or CLI); it is not a system-wide mouse hook and therefore works the same way on Wayland and X11.

## Importing cursor themes

A theme uses this shared layout:

```text
<Theme>/
├── index.theme
└── cursors/
    ├── default        # Xcursor on Linux
    ├── default.cur    # or native CUR/ANI on Windows
    └── ...
```

### Windows CUR/ANI packs

1. Choose **Import → Windows cursor ZIP** or **Windows cursor folder**.
2. The importer reads registry-style or simple `install.inf` mappings, including `[Strings]` before or after references, UTF-8/UTF-16 INF files and common filename aliases.
3. On Windows, original `.cur`/`.ani` files are validated and copied into `%LOCALAPPDATA%\cursor-shuffle\themes\<Theme>\cursors\`. **No `win2xcur`, symlink privilege or administrator rights are needed.**
4. Select the imported theme and choose **Apply**. Apply writes the full native file paths to `HKCU\Control Panel\Cursors` and notifies Windows.

On Linux, the same importer converts files to Xcursor with **win2xcur + ImageMagick/libMagickWand**. If win2xcur is missing, the setup dialog shows distro-specific commands, copy buttons, a browse action and a re-check button. Flatpak can only see converter tools included in or explicitly exposed to its sandbox.

### Xcursor archives

ZIP, TAR, TAR.GZ and TGZ archives are extracted into a staging directory. Absolute paths, `..` traversal, unsafe links and special files are rejected before installation. Existing themes are not silently overwritten; a numeric suffix is added.

## Backup and restore

Backups contain a versioned manifest, portable settings, theme payloads and validated internal-link metadata. Restore validates the complete archive before changing the destination and moves replaced themes into a safety-backup directory.

- Settings and preferences are portable across machines.
- Cursor payloads retain their original format. An Xcursor-only backup is not a native Windows CUR/ANI theme; keep the original CUR/ANI pack when moving from Linux to Windows.
- Machine-specific state such as the active theme, shuffle bags, counters and schedule fire history is not restored.

### Data locations

**Windows**

```text
%APPDATA%\cursor-shuffle\             settings.json, safety backups
%LOCALAPPDATA%\cursor-shuffle\themes\ imported themes
%LOCALAPPDATA%\cursor-shuffle\cache\  cache
```

**Linux**

```text
~/.config/cursor-shuffle/             settings.json, originals, safety backups
~/.local/share/icons/<Theme>/         user themes
~/.cache/cursor-shuffle/              cache
```

## CLI

| Action | Command |
|---|---|
| Show version | `cursor-shuffle --version` |
| Shuffle, respecting the press counter | `cursor-shuffle --random` |
| Force a shuffle | `cursor-shuffle --shuffle-force` |
| Apply a theme | `cursor-shuffle --apply <theme-id>` |
| Set cursor size | `cursor-shuffle --size 32` |
| Set triggers | `cursor-shuffle --set-triggers timer,clicks` |
| Show JSON status | `cursor-shuffle --status` |
| Run in background | `cursor-shuffle --background` |

Trigger IDs: `timer`, `clicks`, `startup`, `schedule`, `per_role`, `idle`. Per-role CLI shuffles create and apply a mixed theme; they do not require the GUI.

## Development

### Tests

```bash
python -m pip install -r requirements.txt pytest
QT_QPA_PLATFORM=offscreen python -m pytest tests/ -q
```

Linux Qt runtime packages typically include `libgl1`, `libegl1`, `libdbus-1-3`, `libxkbcommon0` and `libxkbcommon-x11-0`. The Validate workflow runs the suite on Ubuntu and Windows. A Linux result is not a substitute for testing Registry, hotkeys, autostart or an installer on a real Windows desktop.

### AppImage

```bash
python3 -m venv .venv
.venv/bin/pip install -r requirements.txt pyinstaller
./build-appimage.sh
```

`appimagetool` can be supplied with `APPIMAGETOOL`; `APPIMAGETOOL_RUNTIME_FILE` can select an explicit FUSE 3 runtime. Build artifacts stay in ignored paths.

### Windows installer and portable ZIP

Run on Windows in PowerShell:

```powershell
python -m venv .venv
.venv\Scripts\pip.exe install -r requirements.txt pyinstaller pillow
.\build-windows.ps1 -Version 1.1.0 -Arch x64
```

The script generates the multi-size ICO from the SVG, runs PyInstaller, creates the portable ZIP and builds NSIS installer. Useful variants:

```powershell
.\build-windows.ps1 -SkipNSIS                 # portable ZIP; NSIS not required
.\build-windows.ps1 -SkipPyInstaller          # package an existing dist build
.\build-windows.ps1 -SkipPortable             # NSIS installer only
```

Missing tools or a nonzero PyInstaller/NSIS exit code fail the build. The script does not print success based on a stale artifact.

## Project layout

```text
main.py                               thin source entry point
cursor_shuffle/
├── app.py                            CLI + GUI bootstrap
├── platform_factory.py               runtime backend selection
├── platform_backend.py               Linux integration
├── windows/platform_backend.py       Windows Registry/Win32 integration
├── ui.py                             UI, async previews and automation
├── randomizer.py                     Shuffle Bag, triggers and settings
├── windows_cursor.py                 INF mapping and pack installer
├── cur_image.py                      bounded CUR/ANI decoder
├── xcursor.py                        shared scanner/resolver/Xcursor decoder
├── cursor_customization.py           role mapping and mixed themes
├── backup.py                         validated portable backup/restore
├── archive_safe.py                   safe ZIP/TAR handling
├── distro_info.py                    Linux setup-command detection
├── gnome_cursor_theme.py             scalable GNOME theme generation
└── i18n.py                           English/Vietnamese strings
scripts/generate-windows-icon.py       reproducible SVG → ICO step
```

## Troubleshooting

| Issue | What to check |
|---|---|
| Theme is absent | It needs `index.theme` and `cursors/`; press **Refresh** after a manual copy. |
| Linux Windows-pack import fails | Install win2xcur and ImageMagick/libMagickWand, then use **Re-check** in the setup dialog. |
| CUR/ANI preview is blank | The file may use an unsupported compressed DIB variant; native Windows can still consume a valid original file. |
| Cursor does not change in one app | Restart that app; Explorer, Flatpak and XWayland clients can cache cursors. |
| Windows artifact is missing | Check that the Windows release workflow completed for the same tag; older releases may contain only AppImage assets. |

## License

GPL-3.0-only — see [LICENSE](LICENSE).
