"""Built-in effects.

Every module in this package may define

    ORDER = 100                      # sort position in the gallery (optional)
    def register(registry, ctx): ... # add one or more effects to the registry

Modules are discovered automatically when running from source, so adding an effect never touches the
main application. The static import below exists only so that frozen builds (PyInstaller), which
cannot discover modules at runtime, still bundle the built-in ones.
"""
from __future__ import annotations

import importlib
import pkgutil

from . import council, crosshair, meme_pointer, ring, spotlight, stage_spotlight, target  # noqa: F401

_BUILTIN = ("spotlight", "ring", "crosshair", "target", "stage_spotlight", "meme_pointer", "council")


def load_builtin_effects(registry, ctx) -> None:
    names = list(_BUILTIN)
    try:
        for info in pkgutil.iter_modules(__path__):
            if not info.name.startswith("_") and info.name not in names:
                names.append(info.name)
    except Exception:
        pass
    modules = []
    for name in names:
        try:
            mod = importlib.import_module(f"{__name__}.{name}")
        except Exception:
            continue
        if hasattr(mod, "register"):
            modules.append(mod)
    modules.sort(key=lambda m: getattr(m, "ORDER", 100))
    for mod in modules:
        mod.register(registry, ctx)
