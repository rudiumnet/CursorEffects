"""The effect contract.

Every effect is an independent module with this interface:

  * class attributes  - id, name, description, category, meme_type, params
  * ``params``        - a declarative list of Param objects. The Customize page builds its
                        controls from this list, so a new effect needs no UI code.
  * ``advance``       - update state each frame (never paints)
  * ``paint``         - draw into a QPainter in *global desktop coordinates*; the overlay
                        manager translates the painter for each monitor
  * dirty tracking    - ``invalidate(rect)`` marks desktop areas to repaint so overlays only
                        redraw what changed (cheap even on 4K / multi-monitor)

To add an effect, drop a module into ``cursor_effects/effects`` that defines a
``register(registry)`` function. Nothing else needs to change.
"""
from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Any, Callable

from PySide6.QtCore import QObject, QPointF, QRectF, Signal
from PySide6.QtGui import QPainter


# --------------------------------------------------------------------------- params
@dataclass
class Param:
    key: str
    label: str
    kind: str                       # float | int | color | bool | choice | sound
    default: Any
    min: float = 0.0
    max: float = 1.0
    step: float = 0.01
    choices: tuple = ()             # for "choice": ((value, label), ...)
    group: str = "General"
    suffix: str = ""
    tooltip: str = ""
    visible_if: Callable[[dict], bool] | None = None


def FloatParam(key, label, default, lo, hi, step=0.01, suffix="", group="General", tooltip="", visible_if=None):
    return Param(key, label, "float", default, lo, hi, step, (), group, suffix, tooltip, visible_if)


def IntParam(key, label, default, lo, hi, step=1, suffix="", group="General", tooltip="", visible_if=None):
    return Param(key, label, "int", default, lo, hi, step, (), group, suffix, tooltip, visible_if)


def ColorParam(key, label, default, group="General", tooltip="", visible_if=None):
    return Param(key, label, "color", default, group=group, tooltip=tooltip, visible_if=visible_if)


def BoolParam(key, label, default, group="General", tooltip="", visible_if=None):
    return Param(key, label, "bool", default, group=group, tooltip=tooltip, visible_if=visible_if)


def ChoiceParam(key, label, default, choices, group="General", tooltip="", visible_if=None):
    return Param(key, label, "choice", default, choices=tuple(choices), group=group,
                 tooltip=tooltip, visible_if=visible_if)


def SoundParam(key, label, default, group="Sounds", tooltip="", visible_if=None):
    return Param(key, label, "sound", default, group=group, tooltip=tooltip, visible_if=visible_if)


# ------------------------------------------------------------------- shared services
class EffectContext:
    """Services effects may use. Kept tiny on purpose."""

    def __init__(self, audio, assets: Path):
        self.audio = audio
        self.assets = Path(assets)

    def resolve(self, value) -> str | None:
        """Resolve an asset reference (absolute path, or relative to the assets folder)."""
        if not value:
            return None
        p = Path(str(value))
        if not p.is_absolute():
            p = self.assets / p
        return str(p) if p.is_file() else None

    def play(self, value, volume: float = 1.0) -> None:
        path = self.resolve(value)
        if path and self.audio is not None:
            self.audio.play(path, volume)

    def preload(self, value) -> None:
        path = self.resolve(value)
        if path and self.audio is not None:
            self.audio.preload(path)


# ------------------------------------------------------------------------- effect base
class Effect(QObject):
    id = ""
    name = ""
    description = ""
    category = "standard"           # standard | stage | meme
    meme_type = ""                  # replacement | companion | scene (memes only)
    params: list = []
    fade_time = 0.15                # seconds; 0 disables fade in/out

    finished = Signal()             # exit animation done -> overlays can be removed
    exit_requested = Signal()       # the effect asks to be switched off (e.g. auto-exit)

    def __init__(self, values: dict | None = None, ctx: EffectContext | None = None):
        super().__init__()
        self.ctx = ctx
        self.values = {p.key: p.default for p in self.params}
        if values:
            self.values.update(values)
        self.cursor = QPointF(0, 0)
        self.screens: list[QRectF] = [QRectF(0, 0, 1920, 1080)]
        self.virtual = QRectF(0, 0, 1920, 1080)
        self.fade = 1.0
        self.preview = False
        self._exiting = False
        self._finished = False
        self._dirty: list[QRectF] = []
        self._full = False

    # ------------------------------------------------------------------ values
    def v(self, key):
        return self.values[key]

    def set_value(self, key: str, value) -> None:
        self.values[key] = value
        self.on_value_changed(key)
        self.invalidate_all()

    def on_value_changed(self, key: str) -> None:
        pass

    # ---------------------------------------------------------------- geometry
    def set_screens(self, rects: list[QRectF]) -> None:
        """Screen rectangles in global desktop coordinates (primary screen first)."""
        self.screens = [QRectF(r) for r in rects] or [QRectF(0, 0, 1920, 1080)]
        u = QRectF()
        for r in self.screens:
            u = u.united(r)
        self.virtual = u
        self.invalidate_all()

    # --------------------------------------------------------------- lifecycle
    def activate(self, cursor: QPointF, preview: bool = False) -> None:
        self.cursor = QPointF(cursor)
        self.preview = preview
        self.fade = 1.0 if (preview or self.fade_time <= 0) else 0.0
        self._exiting = False
        self._finished = False
        self.on_activate()
        self.invalidate_all()

    def on_activate(self) -> None:
        pass

    def begin_exit(self) -> bool:
        """Start the exit animation. Return False to be removed immediately."""
        if self.preview or self.fade_time <= 0:
            return False
        self._exiting = True
        self.on_exit()
        return True

    def on_exit(self) -> None:
        pass

    def shutdown(self) -> None:
        """Release timers/media. Called when overlays are torn down."""

    def finish(self) -> None:
        if not self._finished:
            self._finished = True
            self.finished.emit()

    # ------------------------------------------------------------------- frame
    def advance(self, dt: float, cursor: QPointF) -> None:
        raise NotImplementedError

    def on_mouse(self, button: str, pressed: bool, pos: QPointF) -> None:
        pass

    def paint(self, p: QPainter, clip: QRectF) -> None:
        raise NotImplementedError

    def hides_system_cursor(self) -> bool:
        return False

    def settle(self) -> None:
        """Jump to the fully-visible resting state (used for gallery previews)."""

    def _step_fade(self, dt: float) -> bool:
        if self._exiting:
            if self.fade > 0.0:
                self.fade = max(0.0, self.fade - dt / self.fade_time)
                if self.fade <= 0.0:
                    self.finish()
                return True
            return False
        if self.fade < 1.0:
            self.fade = min(1.0, self.fade + dt / self.fade_time)
            return True
        return False

    # ----------------------------------------------------------- dirty tracking
    def invalidate(self, rect: QRectF) -> None:
        self._dirty.append(QRectF(rect))

    def invalidate_all(self) -> None:
        self._full = True

    def take_dirty(self):
        """None = nothing to repaint, True = repaint everything, else a list of QRectF."""
        if self._full:
            self._full = False
            self._dirty.clear()
            return True
        if self._dirty:
            d, self._dirty = self._dirty, []
            return d
        return None


# ---------------------------------------------------------------------------- registry
@dataclass
class EffectInfo:
    id: str
    name: str
    description: str
    category: str
    meme_type: str
    params: list
    factory: Callable[[dict, EffectContext], Effect]
    builtin: bool = True
    preset_id: str | None = None

    def defaults(self) -> dict:
        return {p.key: p.default for p in self.params}

    def create(self, overrides: dict | None, ctx: EffectContext) -> Effect:
        values = self.defaults()
        if overrides:
            values.update({k: v for k, v in overrides.items() if k in values})
        return self.factory(values, ctx)


class EffectRegistry(QObject):
    changed = Signal()

    def __init__(self):
        super().__init__()
        self._items: dict[str, EffectInfo] = {}

    def register(self, info: EffectInfo) -> None:
        self._items[info.id] = info
        self.changed.emit()

    def register_class(self, cls, builtin: bool = True) -> EffectInfo:
        info = EffectInfo(cls.id, cls.name, cls.description, cls.category, cls.meme_type,
                          list(cls.params), lambda values, ctx, c=cls: c(values, ctx), builtin)
        self.register(info)
        return info

    def unregister(self, effect_id: str) -> None:
        if self._items.pop(effect_id, None) is not None:
            self.changed.emit()

    def get(self, effect_id: str) -> EffectInfo | None:
        return self._items.get(effect_id)

    def all(self) -> list[EffectInfo]:
        return list(self._items.values())

    def where(self, categories=None, builtin=None) -> list[EffectInfo]:
        out = []
        for i in self._items.values():
            if categories is not None and i.category not in categories:
                continue
            if builtin is not None and i.builtin != builtin:
                continue
            out.append(i)
        return out
