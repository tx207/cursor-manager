"""Full backup / restore of user cursor themes + settings as a portable ZIP.

The archive is self-describing (``manifest.json`` with a format version) so
it can be restored on another machine or distribution — themes are plain
Xcursor directories and settings are filtered to portable keys.

Layout::

    cursor-shuffle-backup/
      manifest.json            # {"format": "cursor-shuffle-backup", "version": 1, ...}
      settings.json            # portable subset of settings
      themes/<theme-id>/...    # each user theme (index.theme + cursors/)
"""
from __future__ import annotations

import json
import os
import shutil
import tempfile
import time
import zipfile
from pathlib import Path

from .archive_safe import validate_internal_symlinks
from .i18n import tr

BACKUP_FORMAT = "cursor-shuffle-backup"
BACKUP_VERSION = 1
MANIFEST_NAME = "manifest.json"
SETTINGS_NAME = "settings.json"
THEMES_DIR = "themes"


def _validate_theme_entries(theme_dir: Path) -> None:
    """Allow relative symlinks inside the theme; reject escapes/absolute links."""
    validate_internal_symlinks(theme_dir)

# Settings that are tied to one machine/session and must not travel:
# window/session state, shuffle bag/counters, absolute paths, cached state.
_NON_PORTABLE_KEYS = frozenset(
    {
        "active_theme",
        "shuffle_bag",
        "role_bags",
        "shuffle_click_counter",
        "last_random_at",
        "shuffle_history",
        "shuffle_stats",
        "per_role_last_assignments",
        "custom_cursor_base_id",
        "cursor_mappings",
        "blz_guide_seen",
        "triggers_migrated",
        "random_included_initialized",
    }
)


def portable_settings(settings: dict) -> dict:
    out: dict = {}
    for key, value in settings.items():
        if key in _NON_PORTABLE_KEYS:
            continue
        if key == "random_included":
            # Theme IDs are restored with the themes; keep the list so the
            # restored library has the same shuffle pool selection.
            if isinstance(value, list):
                out[key] = [str(v) for v in value if isinstance(v, str)]
            continue
        if isinstance(value, (str, int, float, bool, list, dict)) or value is None:
            out[key] = value
    return out


def create_backup(
    themes_root: Path,
    settings: dict,
    dest_zip: Path,
    *,
    active_theme: str = "",
    app_version: str = "",
    progress=None,
) -> dict:
    """Write all user themes + portable settings into ``dest_zip``.

    Returns the manifest dict that was stored in the archive.
    """
    dest_zip = Path(dest_zip)
    dest_zip.parent.mkdir(parents=True, exist_ok=True)
    theme_dirs: list[Path] = []
    if themes_root.is_dir():
        for child in sorted(themes_root.iterdir(), key=lambda p: p.name.lower()):
            if child.is_symlink() or not child.is_dir():
                continue
            if (child / "index.theme").is_file() and (child / "cursors").is_dir():
                theme_dirs.append(child)

    manifest = {
        "format": BACKUP_FORMAT,
        "version": BACKUP_VERSION,
        "created_at": time.strftime("%Y-%m-%dT%H:%M:%S%z"),
        "app_version": app_version,
        "active_theme": active_theme,
        "themes": [d.name for d in theme_dirs],
        "settings": portable_settings(settings),
    }

    tmp_zip = dest_zip.with_suffix(dest_zip.suffix + ".tmp")
    try:
        with zipfile.ZipFile(tmp_zip, "w", zipfile.ZIP_DEFLATED) as zf:
            zf.writestr(
                f"cursor-shuffle-backup/{MANIFEST_NAME}",
                json.dumps(manifest, indent=2, ensure_ascii=False) + "\n",
            )
            total = max(1, len(theme_dirs))
            for index, theme_dir in enumerate(theme_dirs):
                if progress is not None:
                    progress(10 + int(80 * index / total), tr("import_progress_backup"))
                _validate_theme_entries(theme_dir)
                for entry in sorted(theme_dir.rglob("*")):
                    rel = entry.relative_to(theme_dir.parent).as_posix()
                    arcname = f"cursor-shuffle-backup/{THEMES_DIR}/{rel}"
                    if entry.is_symlink():
                        zi = zipfile.ZipInfo(arcname)
                        zi.external_attr = (0o120777 << 16)
                        zf.writestr(zi, os.readlink(entry).encode("utf-8"))
                    elif entry.is_file():
                        zf.write(entry, arcname)
        os.replace(tmp_zip, dest_zip)
    except BaseException:
        try:
            tmp_zip.unlink()
        except OSError:
            pass
        raise
    return manifest


def inspect_backup(archive_path: Path) -> dict:
    """Validate the archive structure and return the parsed manifest."""
    archive_path = Path(archive_path)
    if not zipfile.is_zipfile(archive_path):
        raise ValueError(tr("err_backup_invalid"))
    with zipfile.ZipFile(archive_path) as zf:
        names = zf.namelist()
        manifest_name = next(
            (n for n in names if n.endswith(f"/{MANIFEST_NAME}") or n == MANIFEST_NAME),
            None,
        )
        if manifest_name is None:
            raise ValueError(tr("err_backup_no_manifest"))
        try:
            manifest = json.loads(zf.read(manifest_name).decode("utf-8"))
        except (KeyError, ValueError, UnicodeDecodeError) as exc:
            raise ValueError(tr("err_backup_invalid")) from exc
    if not isinstance(manifest, dict) or manifest.get("format") != BACKUP_FORMAT:
        raise ValueError(tr("err_backup_invalid"))
    version = manifest.get("version")
    if not isinstance(version, int) or version > BACKUP_VERSION:
        raise ValueError(tr("err_backup_unsupported", version=version))
    themes = manifest.get("themes")
    if not isinstance(themes, list):
        manifest["themes"] = []
    return manifest


def _safe_extract_backup(archive_path: Path, stage: Path) -> Path:
    stage.mkdir(parents=True, exist_ok=True)
    stage_resolved = stage.resolve()
    with zipfile.ZipFile(archive_path) as zf:
        for info in zf.infolist():
            target = (stage / info.filename).resolve()
            if not target.is_relative_to(stage_resolved):
                raise ValueError(tr("err_backup_unsafe_path"))
            mode = (info.external_attr >> 16) & 0xF000
            if mode == 0xA000:
                link_target = zf.read(info.filename).decode("utf-8", errors="replace")
                link_path = Path(link_target)
                if link_path.is_absolute() or not (target.parent / link_path).resolve().is_relative_to(stage_resolved):
                    raise ValueError(tr("err_backup_unsafe_symlink", name=info.filename))
        zf.extractall(stage)
        for info in zf.infolist():
            mode = (info.external_attr >> 16) & 0xF000
            if mode == 0xA000:
                link_target = zf.read(info.filename).decode("utf-8", errors="replace")
                target = stage / info.filename
                try:
                    target.unlink(missing_ok=True)
                    os.symlink(link_target, target)
                except OSError:
                    pass
    for root in stage.iterdir():
        if root.is_dir() and (root / MANIFEST_NAME).is_file():
            return root
    return stage


def restore_backup(
    archive_path: Path,
    themes_root: Path,
    *,
    settings: dict | None = None,
    progress=None,
) -> dict:
    """Restore themes + portable settings from ``archive_path``.

    Returns ``{"manifest": ..., "restored_themes": [...], "settings": {...}}``.
    Existing theme folders with the same id are replaced; untouched themes stay.
    """
    archive_path = Path(archive_path)
    manifest = inspect_backup(archive_path)
    stage = Path(tempfile.mkdtemp(prefix="cursor-shuffle-backup-"))
    try:
        root = _safe_extract_backup(archive_path, stage)
        themes_dir = root / THEMES_DIR
        restored: list[str] = []
        if themes_dir.is_dir():
            themes_root.mkdir(parents=True, exist_ok=True)
            candidates = sorted(
                (p for p in themes_dir.iterdir() if p.is_dir()),
                key=lambda p: p.name.lower(),
            )
            total = max(1, len(candidates))
            for index, src in enumerate(candidates):
                if progress is not None:
                    progress(15 + int(70 * index / total), tr("import_progress_restoring"))
                if src.is_symlink():
                    continue
                if not ((src / "index.theme").is_file() and (src / "cursors").is_dir()):
                    continue
                validate_internal_symlinks(src)
                if not src.name or src.name in (".", "..") or "/" in src.name:
                    continue
                dest = themes_root / src.name
                if dest.is_symlink():
                    continue
                if dest.exists():
                    shutil.rmtree(dest)
                shutil.copytree(src, dest, symlinks=True)
                restored.append(src.name)
        restored_settings = manifest.get("settings")
        if not isinstance(restored_settings, dict):
            restored_settings = {}
        if settings is not None and restored_settings:
            for key, value in restored_settings.items():
                if key in _NON_PORTABLE_KEYS:
                    continue
                settings[key] = value
        return {
            "manifest": manifest,
            "restored_themes": restored,
            "settings": restored_settings,
        }
    finally:
        shutil.rmtree(stage, ignore_errors=True)
