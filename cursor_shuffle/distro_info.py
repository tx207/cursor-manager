"""Read the host distribution from os-release (also under Flatpak)."""
from __future__ import annotations

from pathlib import Path

from .xcursor import IS_FLATPAK

_OS_RELEASE_PATHS = (
    (Path("/run/host/os-release"),) if IS_FLATPAK else ()
) + (Path("/etc/os-release"), Path("/usr/lib/os-release"))

# os-release ID / ID_LIKE -> key in WIN2XCUR_SETUP_COMMANDS
_FAMILY_MAP: dict[str, str] = {
    "debian": "debian",
    "ubuntu": "debian",
    "linuxmint": "debian",
    "kali": "debian",
    "pop": "debian",
    "elementary": "debian",
    "zorin": "debian",
    "devuan": "debian",
    "raspbian": "debian",
    "fedora": "fedora",
    "rhel": "fedora",
    "centos": "fedora",
    "rocky": "fedora",
    "almalinux": "fedora",
    "nobara": "fedora",
    "bazzite": "fedora",
    "arch": "arch",
    "manjaro": "arch",
    "endeavouros": "arch",
    "garuda": "arch",
    "artix": "arch",
    "cachyos": "arch",
    "opensuse": "opensuse",
    "opensuse-tumbleweed": "opensuse",
    "opensuse-leap": "opensuse",
    "sles": "opensuse",
    "suse": "opensuse",
    "alpine": "alpine",
    "postmarketos": "alpine",
}


def _parse_os_release(path: Path) -> dict[str, str]:
    values: dict[str, str] = {}
    try:
        text = path.read_text(encoding="utf-8", errors="replace")
    except OSError:
        return values
    for line in text.splitlines():
        line = line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, _, raw = line.partition("=")
        values[key.strip()] = raw.strip().strip('"').strip("'")
    return values


def os_release_path() -> Path | None:
    for candidate in _OS_RELEASE_PATHS:
        try:
            if candidate.is_file():
                return candidate
        except OSError:
            continue
    return None


def distro_info() -> dict[str, str]:
    path = os_release_path()
    data = _parse_os_release(path) if path else {}
    distro_id = (data.get("ID") or "").lower()
    id_like = (data.get("ID_LIKE") or "").lower().replace(",", " ").split()
    return {
        "id": distro_id,
        "id_like": " ".join(id_like),
        "name": data.get("NAME") or data.get("PRETTY_NAME") or "Linux",
        "pretty": data.get("PRETTY_NAME") or data.get("NAME") or "Linux",
    }


def distro_setup_key() -> str:
    """Return the key of WIN2XCUR_SETUP_COMMANDS matching this machine."""
    info = distro_info()
    candidates = [info["id"], *info["id_like"].split()]
    for candidate in candidates:
        mapped = _FAMILY_MAP.get(candidate)
        if mapped:
            return mapped
    return "other"


def distro_label() -> str:
    info = distro_info()
    return info["pretty"] or info["name"] or "Linux"
