"""Custom meme presets - stored separately from the built-in effects.

Each preset is a folder under <data>/presets/<id>/ holding preset.json plus copies of
the chosen image and sound, so presets keep working if the original files move.
"""
from __future__ import annotations

import json
import shutil
import time
import uuid
from pathlib import Path

from PySide6.QtCore import QObject, Signal

from .paths import presets_dir

IMAGE_EXTS = (".png", ".gif", ".webp")
SOUND_EXTS = (".wav", ".mp3", ".ogg")


class PresetStore(QObject):
    changed = Signal()

    def __init__(self, root: Path | None = None):
        super().__init__()
        self.root = Path(root) if root else presets_dir()

    def folder(self, preset_id: str) -> Path:
        return self.root / preset_id

    def list(self) -> list[dict]:
        out = []
        for f in sorted(self.root.glob("*/preset.json")):
            try:
                data = json.loads(f.read_text(encoding="utf-8"))
                if data.get("id") and data.get("image"):
                    data["_dir"] = str(f.parent)
                    out.append(data)
            except (OSError, ValueError):
                continue
        out.sort(key=lambda d: d.get("created", 0))
        return out

    def get(self, preset_id: str) -> dict | None:
        return next((p for p in self.list() if p["id"] == preset_id), None)

    def save(self, name: str, image_src: str, sound_src: str | None, offset_x: int, offset_y: int,
             scale: float, preset_id: str | None = None) -> dict:
        """Create (or update when preset_id is given) a preset and copy its media next to it."""
        existing = self.get(preset_id) if preset_id else None
        pid = preset_id or uuid.uuid4().hex[:12]
        folder = self.folder(pid)
        folder.mkdir(parents=True, exist_ok=True)

        image_name = self._copy(image_src, folder, "image", existing.get("image") if existing else None)
        sound_name = None
        if sound_src:
            sound_name = self._copy(sound_src, folder, "sound", existing.get("sound") if existing else None)
        elif existing and existing.get("sound"):
            (folder / existing["sound"]).unlink(missing_ok=True)

        data = {
            "id": pid, "name": name.strip() or "Untitled meme", "type": "companion",
            "image": image_name, "sound": sound_name,
            "offset_x": int(offset_x), "offset_y": int(offset_y), "scale": round(float(scale), 3),
            "created": existing.get("created") if existing else time.time(),
        }
        (folder / "preset.json").write_text(json.dumps(data, indent=2), encoding="utf-8")
        self.changed.emit()
        data["_dir"] = str(folder)
        return data

    @staticmethod
    def _copy(src: str, folder: Path, stem: str, previous: str | None) -> str:
        src_path = Path(src)
        if src_path.parent == folder and src_path.stem == stem:
            return src_path.name                      # already the stored copy
        if previous:
            (folder / previous).unlink(missing_ok=True)
        dest = folder / f"{stem}{src_path.suffix.lower()}"
        shutil.copyfile(src_path, dest)
        return dest.name

    def rename(self, preset_id: str, name: str) -> None:
        f = self.folder(preset_id) / "preset.json"
        try:
            data = json.loads(f.read_text(encoding="utf-8"))
            data["name"] = name.strip() or data.get("name", "Untitled meme")
            f.write_text(json.dumps(data, indent=2), encoding="utf-8")
            self.changed.emit()
        except (OSError, ValueError):
            pass

    def delete(self, preset_id: str) -> None:
        shutil.rmtree(self.folder(preset_id), ignore_errors=True)
        self.changed.emit()
