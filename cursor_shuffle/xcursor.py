"""Binary Xcursor parser, caches, theme scanner & Inherits= resolver.

Threading contract (Cursor Shuffle 2.0 performance work):
* :func:`parse_xcursor_images` returns ``QImage`` frames and is safe to run on
  worker threads (each call owns its images).
* :func:`parse_xcursor` (legacy API) additionally wraps frames in ``QPixmap``
  and must therefore only be called from the GUI thread.
* Thumbnail/frame caches are guarded by a lock; the QIcon cache itself is
  only populated on the GUI thread via :func:`get_thumbnail_if_cached`.
"""
from __future__ import annotations

import os
import struct
import threading
from collections import OrderedDict
from pathlib import Path

from PySide6.QtGui import QIcon, QImage, QPixmap

from . import APP_ID

IS_FLATPAK = Path("/.flatpak-info").exists()
HOME = Path.home()
LEGACY_USER_THEMES = HOME / ".icons"
if IS_FLATPAK:
    # Inside the sandbox $XDG_DATA_HOME is ~/.var/app/<id>/data; Flatpak
    # bind-mounts the host's xdg-data/icons there (--filesystem=xdg-data/icons).
    _XDG_DATA_HOME = os.environ.get("XDG_DATA_HOME", "")
    if _XDG_DATA_HOME.startswith("/"):
        LOCAL_SHARE_THEMES = Path(_XDG_DATA_HOME) / "icons"
    else:
        LOCAL_SHARE_THEMES = HOME / ".var" / "app" / APP_ID / "data" / "icons"
else:
    XDG_DATA_HOME = Path(os.environ.get("XDG_DATA_HOME") or HOME / ".local" / "share")
    LOCAL_SHARE_THEMES = XDG_DATA_HOME / "icons"
USER_THEMES = LOCAL_SHARE_THEMES

# Custom-theme markers: current name first, legacy Cursor Manager name second.
CUSTOM_THEME_MARKERS = (
    ".cursor-shuffle-custom-theme.json",
    ".cursorpack-manager-custom-theme.json",
)


def get_user_theme_dirs() -> tuple[Path, ...]:
    roots = [USER_THEMES]
    if not IS_FLATPAK and LEGACY_USER_THEMES not in roots:
        roots.append(LEGACY_USER_THEMES)
    return tuple(roots)


def get_system_theme_dirs() -> tuple[Path, ...]:
    if IS_FLATPAK:
        return (Path("/run/host/share/icons"), Path("/run/host/user-share/icons"))
    return (Path("/usr/share/icons"), Path("/usr/local/share/icons"))


_CACHE_LOCK = threading.Lock()
_THUMBNAIL_CACHE: dict[tuple[str, int, int], QIcon] = {}
_THUMBNAIL_IMAGE_CACHE: OrderedDict[tuple[str, int, int], QImage] = OrderedDict()
_FRAME_CACHE: OrderedDict[str, list[tuple[QImage, int, int, int]]] = OrderedDict()
_THUMBNAIL_LIMIT = 256
_FRAME_CACHE_LIMIT = 384


def _image_frame_key(cursor_path: Path, preferred_size: int) -> str | None:
    try:
        st = cursor_path.stat()
    except OSError:
        return None
    return f"{cursor_path}|{st.st_mtime_ns}|{st.st_size}|{preferred_size}"


def parse_xcursor_images(
    cursor_path: Path, preferred_size: int = 32, max_frames: int = 32
) -> list[tuple[QImage, int, int, int]]:
    """Parse an Xcursor file into ``(QImage, xhot, yhot, delay_ms)`` frames.

    Safe to call from worker threads: no QPixmap is created here.
    """
    try:
        with open(cursor_path, "rb") as f:
            header = f.read(16)
            if len(header) < 16:
                return []
            magic, header_size, _version, ntoc = struct.unpack("<4sIII", header)
            if magic != b"Xcur" or ntoc == 0 or ntoc > 4096:
                return []

            f.seek(header_size)
            toc_data = f.read(ntoc * 12)
            if len(toc_data) < ntoc * 12:
                return []

            img_entries: list[tuple[int, int]] = []
            for i in range(ntoc):
                ctype, subtype, pos = struct.unpack_from("<III", toc_data, i * 12)
                if ctype == 0xFFFD0002:
                    img_entries.append((subtype, pos))

            if not img_entries:
                return []

            sizes = {s for s, _ in img_entries}
            best_size = min(sizes, key=lambda s: (abs(s - preferred_size), -s))
            selected_positions = [pos for s, pos in img_entries if s == best_size]

            frames: list[tuple[QImage, int, int, int]] = []
            for pos in selected_positions[:max_frames]:
                f.seek(pos)
                chunk_hdr = f.read(36)
                if len(chunk_hdr) < 36:
                    continue
                (
                    _hdr_len,
                    ctype,
                    _csub,
                    _cver,
                    width,
                    height,
                    xhot,
                    yhot,
                    delay,
                ) = struct.unpack("<IIIIIIIII", chunk_hdr)
                if ctype != 0xFFFD0002 or width == 0 or height == 0 or width > 256 or height > 256:
                    continue

                byte_count = width * height * 4
                pixels = f.read(byte_count)
                if len(pixels) != byte_count:
                    continue

                img = QImage(
                    pixels,
                    width,
                    height,
                    width * 4,
                    QImage.Format.Format_ARGB32_Premultiplied,
                ).copy()
                frames.append((img, int(xhot), int(yhot), max(25, int(delay) or 60)))
            return frames
    except OSError:
        return []


def get_cached_xcursor_images(
    cursor_path: Path, preferred_size: int = 32
) -> list[tuple[QImage, int, int, int]]:
    """LRU-cached variant of :func:`parse_xcursor_images` (thread-safe)."""
    key = _image_frame_key(cursor_path, preferred_size)
    if key is not None:
        with _CACHE_LOCK:
            hit = _FRAME_CACHE.get(key)
            if hit is not None:
                _FRAME_CACHE.move_to_end(key)
                return list(hit)
    frames = parse_xcursor_images(cursor_path, preferred_size)
    if key is not None and frames:
        with _CACHE_LOCK:
            _FRAME_CACHE[key] = frames
            _FRAME_CACHE.move_to_end(key)
            while len(_FRAME_CACHE) > _FRAME_CACHE_LIMIT:
                _FRAME_CACHE.popitem(last=False)
    return frames


def clear_xcursor_caches() -> None:
    with _CACHE_LOCK:
        _FRAME_CACHE.clear()
        _THUMBNAIL_IMAGE_CACHE.clear()
        _THUMBNAIL_CACHE.clear()


def parse_xcursor(cursor_path: Path, preferred_size: int = 32) -> list[tuple[QPixmap, int, int, int]]:
    """Parse Xcursor into QPixmap frames. GUI thread only (creates QPixmaps)."""
    frames: list[tuple[QPixmap, int, int, int]] = []
    for img, xhot, yhot, delay in get_cached_xcursor_images(cursor_path, preferred_size):
        pix = QPixmap.fromImage(img)
        pix.setDevicePixelRatio(1.0)
        if not pix.isNull():
            frames.append((pix, xhot, yhot, delay))
    return frames


def _thumbnail_source(theme_path: Path) -> Path | None:
    for name in ("left_ptr", "default", "arrow"):
        cfile = theme_path / "cursors" / name
        try:
            if cfile.is_file():
                return cfile
        except OSError:
            continue
    return None


def prime_thumbnail_cache(theme_path: Path, size: int = 24) -> bool:
    """Decode a theme's pointer thumbnail into the QImage cache. Worker-safe."""
    cfile = _thumbnail_source(theme_path)
    if cfile is None:
        return False
    try:
        mtime_ns = cfile.stat().st_mtime_ns
    except OSError:
        return False
    key = (str(cfile), mtime_ns, size)
    with _CACHE_LOCK:
        if key in _THUMBNAIL_IMAGE_CACHE or key in _THUMBNAIL_CACHE:
            return True
    frames = get_cached_xcursor_images(cfile, size)
    if not frames:
        return False
    with _CACHE_LOCK:
        _THUMBNAIL_IMAGE_CACHE[key] = frames[0][0]
        _THUMBNAIL_IMAGE_CACHE.move_to_end(key)
        while len(_THUMBNAIL_IMAGE_CACHE) > _THUMBNAIL_LIMIT:
            _THUMBNAIL_IMAGE_CACHE.popitem(last=False)
    return True


def get_thumbnail_if_cached(theme_path: Path, size: int = 24) -> QIcon | None:
    """Non-blocking thumbnail lookup for paint paths. None = not decoded yet."""
    cfile = _thumbnail_source(theme_path)
    if cfile is None:
        return None
    try:
        mtime_ns = cfile.stat().st_mtime_ns
    except OSError:
        return None
    key = (str(cfile), mtime_ns, size)
    with _CACHE_LOCK:
        icon = _THUMBNAIL_CACHE.get(key)
        if icon is not None:
            return icon
        image = _THUMBNAIL_IMAGE_CACHE.get(key)
        if image is not None:
            _THUMBNAIL_IMAGE_CACHE.move_to_end(key)
    if image is None:
        return None  # cache miss: caller paints a placeholder / primes async
    pix = QPixmap.fromImage(image)  # GUI thread (paint): safe
    pix.setDevicePixelRatio(1.0)
    icon = QIcon(pix)
    with _CACHE_LOCK:
        _THUMBNAIL_CACHE[key] = icon
        while len(_THUMBNAIL_CACHE) > _THUMBNAIL_LIMIT:
            _THUMBNAIL_CACHE.pop(next(iter(_THUMBNAIL_CACHE)))
    return icon


def get_cached_thumbnail(theme_path: Path, size: int = 24) -> QIcon:
    """Blocking thumbnail (GUI thread). Prefer the non-blocking pair in paint code."""
    cached = get_thumbnail_if_cached(theme_path, size)
    if cached is not None:
        return cached
    if prime_thumbnail_cache(theme_path, size):
        cached = get_thumbnail_if_cached(theme_path, size)
        if cached is not None:
            return cached
    return QIcon()


def load_theme_info(path: Path) -> dict | None:
    if path.name == "default":
        return None
    idx = path / "index.theme"
    cursors_dir = path / "cursors"
    if not idx.is_file() or not cursors_dir.is_dir():
        return None

    name, comment, inherits = path.name, "", ""
    section = ""
    try:
        for line in idx.read_text(errors="replace").splitlines():
            line = line.strip()
            if line.startswith("["):
                section = line
            elif "=" in line and section == "[Icon Theme]":
                k, v = line.split("=", 1)
                key = k.strip()
                if key == "Name":
                    name = v.strip()
                elif key == "Comment":
                    comment = v.strip()
                elif key == "Inherits":
                    inherits = v.strip()
    except OSError:
        pass

    try:
        count = 0
        with os.scandir(cursors_dir) as it:
            for entry in it:
                try:
                    if entry.is_file():
                        count += 1
                except OSError:
                    continue
    except OSError:
        count = 0

    is_user = any(path == root or root in path.parents for root in get_user_theme_dirs())
    return {
        "id": path.name,
        "name": name or path.name,
        "comment": comment,
        "inherits": inherits,
        "path": str(path),
        "count": count,
        "user": is_user,
        "customized": any((path / marker).is_file() for marker in CUSTOM_THEME_MARKERS),
    }


def scan_themes(include_custom: bool = False) -> list[dict]:
    found: dict[str, dict] = {}
    for root in [*get_system_theme_dirs(), *get_user_theme_dirs()]:
        if not root.is_dir():
            continue
        try:
            children = list(root.iterdir())
        except OSError:
            continue
        for p in children:
            if p.is_dir():
                info = load_theme_info(p)
                if (
                    info
                    and (include_custom or not info["customized"])
                    and (info["id"] not in found or info["user"])
                ):
                    found[info["id"]] = info
    return sorted(found.values(), key=lambda x: (not x["user"], x["name"].lower()))


def resolve_theme_inheritance_chain(theme_path: Path, max_depth: int = 5) -> list[Path]:
    """Resolve theme directory followed by parent theme directories from Inherits=."""
    search_roots = [*get_user_theme_dirs(), *get_system_theme_dirs()]
    chain: list[Path] = []
    visited: set[str] = set()
    queue: list[Path] = [theme_path]

    while queue and len(chain) < max_depth:
        curr = queue.pop(0)
        key = curr.name
        if key in visited or not curr.is_dir():
            continue
        visited.add(key)
        chain.append(curr)

        idx = curr / "index.theme"
        if not idx.is_file():
            continue
        inherits_raw = ""
        section = ""
        try:
            for line in idx.read_text(errors="replace").splitlines():
                s = line.strip()
                if s.startswith("["):
                    section = s
                elif "=" in s and section == "[Icon Theme]":
                    k, v = s.split("=", 1)
                    if k.strip() == "Inherits":
                        inherits_raw = v.strip()
                        break
        except OSError:
            pass

        for parent_id in [x.strip() for x in inherits_raw.replace(";", ",").split(",") if x.strip()]:
            if parent_id in visited:
                continue
            for root in search_roots:
                cand = root / parent_id
                if (cand / "cursors").is_dir():
                    queue.append(cand)
                    break

    return chain
