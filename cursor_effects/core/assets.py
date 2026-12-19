"""Creates the built-in asset files on first run (only the ones that are missing)."""
from __future__ import annotations

import shutil
from pathlib import Path

from . import art, synth
from .paths import assets_dir, resource_dir


def ensure_assets(root: Path | None = None) -> Path:
    root = Path(root) if root else assets_dir()
    synth.write_all(root / "sounds")

    memes = root / "memes"
    memes.mkdir(parents=True, exist_ok=True)
    for name, fn in (("neon_arrow.png", art.draw_neon_arrow), ("pointing_hand.png", art.draw_hand),
                     ("ghost.png", art.draw_ghost), ("coin.png", art.draw_coin)):
        if not (memes / name).exists():
            fn().save(str(memes / name))

    ui = root / "ui"
    ui.mkdir(parents=True, exist_ok=True)
    if not (ui / "chevron_down.png").exists():
        art.draw_chevron().save(str(ui / "chevron_down.png"))

    # files shipped with the app: copied once, so a file you replace in the assets folder is kept
    shipped = resource_dir()
    if shipped.is_dir():
        for src in shipped.rglob("*"):
            if src.is_file():
                dest = root / src.relative_to(shipped)
                if not dest.exists():
                    dest.parent.mkdir(parents=True, exist_ok=True)
                    shutil.copyfile(src, dest)
    return root
