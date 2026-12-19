"""Persistent JSON settings with debounced, atomic saves."""
from __future__ import annotations

import json
import os
from pathlib import Path

from PySide6.QtCore import QObject, QTimer, Signal

from .paths import settings_file

DEFAULTS = {
    "selected_effect": "spotlight",
    "hotkey_toggle": "Ctrl+Alt+L",
    "launch_at_startup": False,
    "start_minimized": False,
    "activate_on_launch": False,
    "close_to_tray": True,
    "fps": 60,
    "monitors": "all",          # "all" | "primary"
    "master_volume": 0.8,
    "muted": False,
    "effects": {},              # effect id -> {param key: value} (only user overrides)
}


class Settings(QObject):
    changed = Signal(str)

    def __init__(self, path: Path | None = None):
        super().__init__()
        self._path = Path(path) if path else settings_file()
        self._data: dict = {}
        self._timer = QTimer(self)
        self._timer.setSingleShot(True)
        self._timer.setInterval(400)
        self._timer.timeout.connect(self.save)
        self.load()

    # ------------------------------------------------------------------ io
    def load(self) -> None:
        data = {}
        try:
            data = json.loads(self._path.read_text(encoding="utf-8"))
            if not isinstance(data, dict):
                data = {}
        except (OSError, ValueError):
            data = {}
        self._data = {**DEFAULTS, **data}
        if not isinstance(self._data.get("effects"), dict):
            self._data["effects"] = {}

    def save(self) -> None:
        self._timer.stop()
        try:
            tmp = self._path.with_suffix(".tmp")
            tmp.write_text(json.dumps(self._data, indent=2), encoding="utf-8")
            os.replace(tmp, self._path)
        except OSError:
            pass

    def _schedule(self) -> None:
        self._timer.start()

    # -------------------------------------------------------------- generic
    def get(self, key: str):
        return self._data.get(key, DEFAULTS.get(key))

    def set(self, key: str, value) -> None:
        if self._data.get(key) == value:
            return
        self._data[key] = value
        self.changed.emit(key)
        self._schedule()

    # -------------------------------------------------------- per-effect data
    def effect_overrides(self, effect_id: str) -> dict:
        return dict(self._data["effects"].get(effect_id, {}))

    def set_effect_value(self, effect_id: str, key: str, value) -> None:
        self._data["effects"].setdefault(effect_id, {})[key] = value
        self._schedule()

    def pop_effect_values(self, effect_id: str, keys) -> None:
        d = self._data["effects"].get(effect_id)
        if d:
            for k in keys:
                d.pop(k, None)
            self._schedule()

    def reset_effect(self, effect_id: str) -> None:
        self._data["effects"].pop(effect_id, None)
        self._schedule()
