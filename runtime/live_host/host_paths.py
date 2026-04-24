"""
Ciel — Host Paths (Live Host Integration)

Resolve REAL Windows paths dynamically. Never hardcode usernames.
Fail closed if path unavailable.
"""

from __future__ import annotations

import os
import ctypes
import ctypes.wintypes
from dataclasses import dataclass
from typing import Any


# Windows KNOWNFOLDERID GUIDs
_FOLDERID_DOWNLOADS = "{374DE290-123F-4565-9164-39C4925E467B}"
_FOLDERID_DESKTOP = "{B4BFCC3A-DB2C-424C-B029-7FE99A87C641}"
_FOLDERID_DOCUMENTS = "{FDD39AD0-238F-46AF-ADB4-6C85480369C7}"
_FOLDERID_STARTUP = "{B97D20BB-F46A-4C97-BA10-5E3608430854}"


def _get_known_folder(guid_str: str) -> str | None:
    """Resolve a Windows KNOWNFOLDERID to its actual path via COM API."""
    try:
        import comtypes
        from ctypes import wintypes
        buf = ctypes.c_wchar_p()
        guid = ctypes.create_string_buffer(16)
        ctypes.windll.ole32.CLSIDFromString(guid_str, guid)
        hr = ctypes.windll.shell32.SHGetKnownFolderPath(
            guid, 0, None, ctypes.byref(buf))
        if hr == 0 and buf.value:
            return buf.value
    except Exception:
        pass

    # Fallback: use environment + known relative paths
    user_profile = os.environ.get("USERPROFILE", "")
    if not user_profile:
        return None

    mapping = {
        _FOLDERID_DOWNLOADS: "Downloads",
        _FOLDERID_DESKTOP: "Desktop",
        _FOLDERID_DOCUMENTS: "Documents",
        _FOLDERID_STARTUP: os.path.join(
            "AppData", "Roaming", "Microsoft", "Windows",
            "Start Menu", "Programs", "Startup"),
    }
    rel = mapping.get(guid_str)
    if rel:
        p = os.path.join(user_profile, rel)
        return p if os.path.exists(p) else None
    return None


@dataclass(frozen=True)
class HostPathResult:
    path: str
    exists: bool
    writable: bool
    rationale: str


class HostPaths:
    """Resolve actual Windows host paths. No hardcoded usernames."""

    @staticmethod
    def _resolve(name: str, path: str | None) -> HostPathResult:
        if not path or not os.path.exists(path):
            return HostPathResult(
                path=path or "", exists=False, writable=False,
                rationale=f"FAIL CLOSED: {name} path not found.",
            )
        writable = os.access(path, os.W_OK)
        return HostPathResult(
            path=path, exists=True, writable=writable,
            rationale=f"RESOLVED: {name} = {path}",
        )

    @classmethod
    def downloads(cls) -> HostPathResult:
        path = _get_known_folder(_FOLDERID_DOWNLOADS)
        return cls._resolve("Downloads", path)

    @classmethod
    def desktop(cls) -> HostPathResult:
        path = _get_known_folder(_FOLDERID_DESKTOP)
        return cls._resolve("Desktop", path)

    @classmethod
    def documents(cls) -> HostPathResult:
        path = _get_known_folder(_FOLDERID_DOCUMENTS)
        return cls._resolve("Documents", path)

    @classmethod
    def temp(cls) -> HostPathResult:
        path = os.environ.get("TEMP") or os.environ.get("TMP")
        return cls._resolve("Temp", path)

    @classmethod
    def appdata(cls) -> HostPathResult:
        path = os.environ.get("APPDATA")
        return cls._resolve("AppData", path)

    @classmethod
    def local_appdata(cls) -> HostPathResult:
        path = os.environ.get("LOCALAPPDATA")
        return cls._resolve("LocalAppData", path)

    @classmethod
    def startup(cls) -> HostPathResult:
        path = _get_known_folder(_FOLDERID_STARTUP)
        return cls._resolve("Startup", path)

    @classmethod
    def user_profile(cls) -> HostPathResult:
        path = os.environ.get("USERPROFILE")
        return cls._resolve("UserProfile", path)

    @classmethod
    def browser_profiles(cls) -> dict[str, HostPathResult]:
        """Detect real browser profile paths."""
        local = os.environ.get("LOCALAPPDATA", "")
        profiles = {}

        chrome = os.path.join(local, "Google", "Chrome", "User Data")
        profiles["chrome"] = HostPathResult(
            path=chrome, exists=os.path.exists(chrome),
            writable=os.access(chrome, os.W_OK) if os.path.exists(chrome) else False,
            rationale=f"{'FOUND' if os.path.exists(chrome) else 'NOT FOUND'}: Chrome profile",
        )

        edge = os.path.join(local, "Microsoft", "Edge", "User Data")
        profiles["edge"] = HostPathResult(
            path=edge, exists=os.path.exists(edge),
            writable=os.access(edge, os.W_OK) if os.path.exists(edge) else False,
            rationale=f"{'FOUND' if os.path.exists(edge) else 'NOT FOUND'}: Edge profile",
        )

        return profiles

    @classmethod
    def all_paths(cls) -> dict[str, HostPathResult]:
        """Resolve all known host paths."""
        return {
            "downloads": cls.downloads(),
            "desktop": cls.desktop(),
            "documents": cls.documents(),
            "temp": cls.temp(),
            "appdata": cls.appdata(),
            "local_appdata": cls.local_appdata(),
            "startup": cls.startup(),
            "user_profile": cls.user_profile(),
        }
