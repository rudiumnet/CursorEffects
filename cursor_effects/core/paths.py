"""Filesystem locations. Everything the app writes lives under one data folder.

Windows : %APPDATA%\\CursorEffects
Override: set the CURSOR_EFFECTS_HOME environment variable (used by tests).
"""
from __future__ import annotations

import os
import sys
from pathlib import Path

APP_DIR_NAME = "CursorEffects"


def data_dir() -> Path:
    override = os.environ.get("CURSOR_EFFECTS_HOME")
    if override:
        base = Path(override)
    elif sys.platform == "win32":
        base = Path(os.environ.get("APPDATA") or Path.home() / "AppData" / "Roaming") / APP_DIR_NAME
    else:
        base = Path.home() / ".config" / APP_DIR_NAME
    base.mkdir(parents=True, exist_ok=True)
    return base


def resource_dir() -> Path:
    """Read-only files shipped with the app (cursor_effects/builtin), also inside a frozen build."""
    if getattr(sys, "frozen", False):
        return Path(getattr(sys, "_MEIPASS", Path(sys.executable).parent)) / "cursor_effects" / "builtin"
    return Path(__file__).resolve().parent.parent / "builtin"


def assets_dir() -> Path:
    """Generated built-in assets (council characters, sounds, meme sprites).

    Files here are created only when missing, so you can drop your own images or
    sounds in with the same file name to restyle a built-in effect."""
    p = data_dir() / "assets"
    p.mkdir(parents=True, exist_ok=True)
    return p


def presets_dir() -> Path:
    p = data_dir() / "presets"
    p.mkdir(parents=True, exist_ok=True)
    return p


def settings_file() -> Path:
    return data_dir() / "settings.json"


def cursor_flag_file() -> Path:
    """Marker written while the system cursor is hidden, so a crash can be recovered from."""
    return data_dir() / "cursor_hidden.flag"
