"""Meme pointers: cursor replacements and cursor companions.

One generic runtime (MemePointerEffect) powers the built-in memes below *and* every custom
preset made in the meme editor - they differ only in their definition (image, sounds, offset).

Placement rule: the image's TOP-LEFT corner sits at  hotspot + (offset_x, offset_y).
+X is right, +Y is down, and the hotspot (the real cursor tip) is the origin - not the image centre.
"""
from __future__ import annotations

import math
from pathlib import Path

from PySide6.QtCore import QPointF, QRectF, Qt
from PySide6.QtGui import QPainter

from ..core.effect_base import (BoolParam, ChoiceParam, Effect, EffectContext, EffectInfo,
                                FloatParam, IntParam, SoundParam)
from ..core.gfx import clamp, follow, smoothing_rate
from ..core.sprites import Sprite

ORDER = 60

EVENTS = (("activation", "Activation"), ("click", "Mouse click"),
          ("deactivation", "Deactivation"), ("move", "Movement"))


def meme_params(defaults: dict | None = None) -> list:
    """The shared parameter list. `defaults` overrides individual default values."""
    d = defaults or {}
    is_comp = lambda v: v["mode"] == "companion"
    params = [
        ChoiceParam("mode", "Pointer mode", d.get("mode", "companion"),
                    [("companion", "Companion (keeps the real cursor)"),
                     ("replacement", "Replacement (hides the real cursor)")], "Appearance"),
        FloatParam("scale", "Size", d.get("scale", 1.0), 0.1, 4.0, 0.05, "×", "Appearance"),
        FloatParam("opacity", "Opacity", d.get("opacity", 1.0), 0.1, 1.0, 0.01, "", "Appearance"),
        IntParam("offset_x", "Offset X", d.get("offset_x", 16), -800, 800, 1, "px", "Appearance",
                 "Distance from the cursor hotspot to the image's left edge. Positive = right."),
        IntParam("offset_y", "Offset Y", d.get("offset_y", 16), -800, 800, 1, "px", "Appearance",
                 "Distance from the cursor hotspot to the image's top edge. Positive = down."),
        FloatParam("smoothing", "Follow smoothness", d.get("smoothing", 0.4), 0.0, 0.95, 0.01, "", "Motion",
                   "How lazily a companion trails the cursor.", visible_if=is_comp),
        FloatParam("bob", "Idle bob", d.get("bob", 0.0), 0.0, 30.0, 0.5, "px", "Motion"),
        FloatParam("tilt", "Tilt when moving", d.get("tilt", 0.0), 0.0, 60.0, 1.0, "°", "Motion",
                   visible_if=is_comp),
        FloatParam("spin", "Spin", d.get("spin", 0.0), 0.0, 4.0, 0.05, "turns/s", "Motion"),
    ]
    for key, label in EVENTS:
        params.append(SoundParam(f"{key}_sound", f"{label} sound", d.get(f"{key}_sound", ""), "Sounds"))
        params.append(FloatParam(f"{key}_volume", f"{label} volume", d.get(f"{key}_volume", 0.8),
                                 0.0, 1.0, 0.01, "", "Sounds"))
    return params


class MemePointerEffect(Effect):
    category = "meme"
    fade_time = 0.12

    def __init__(self, values, ctx: EffectContext, image: str, params: list, info_id: str, name: str):
        self.params = params
        self.id, self.name = info_id, name
        super().__init__(values, ctx)
        self._sprite = Sprite(image)
        self._sprite.frame_changed.connect(self._frame_changed)
        self._pos = QPointF()
        self._last_cursor = QPointF()
        self._tilt = 0.0
        self._clock = 0.0
        self._spin_phase = 0.0
        self._move_cooldown = 0.0

    # ------------------------------------------------------------------ helpers
    def hides_system_cursor(self) -> bool:
        return self.v("mode") == "replacement"

    def _size(self) -> tuple[float, float]:
        s = self._sprite.size()
        k = self.v("scale")
        return s.width() * k, s.height() * k

    def _centre(self, pos: QPointF) -> QPointF:
        w, h = self._size()
        bob = self.v("bob") * math.sin(self._clock * 2 * math.pi * 0.8) if self.v("bob") else 0.0
        return QPointF(pos.x() + self.v("offset_x") + w / 2, pos.y() + self.v("offset_y") + h / 2 + bob)

    def _bounds(self, pos: QPointF) -> QRectF:
        w, h = self._size()
        r = 0.5 * math.hypot(w, h) + self.v("bob") + 6
        c = self._centre(pos)
        return QRectF(c.x() - r, c.y() - r, 2 * r, 2 * r)

    def _frame_changed(self) -> None:
        self.invalidate(self._bounds(self._pos))

    def _sound(self, event: str) -> None:
        if self.preview or self.ctx is None:
            return
        self.ctx.play(self.v(f"{event}_sound"), self.v(f"{event}_volume"))

    # ---------------------------------------------------------------- lifecycle
    def on_activate(self) -> None:
        self._pos = QPointF(self.cursor)
        self._last_cursor = QPointF(self.cursor)
        if not self.preview:
            self._sprite.start()
            if self.ctx is not None:
                for key, _ in EVENTS:
                    self.ctx.preload(self.v(f"{key}_sound"))
            self._sound("activation")

    def settle(self) -> None:
        self._pos = QPointF(self.cursor)

    def on_exit(self) -> None:
        self._sound("deactivation")

    def shutdown(self) -> None:
        self._sprite.stop()

    def on_mouse(self, button: str, pressed: bool, pos: QPointF) -> None:
        if pressed:
            self._sound("click")

    # -------------------------------------------------------------------- frame
    def advance(self, dt: float, cursor: QPointF) -> None:
        old_bounds = self._bounds(self._pos)
        animated = bool(self.v("bob") or self.v("spin"))
        self._clock += dt

        companion = self.v("mode") == "companion"
        if companion and self.v("smoothing") > 0.001:
            k = smoothing_rate(self.v("smoothing") * 0.8)
            new = QPointF(follow(self._pos.x(), cursor.x(), dt, k), follow(self._pos.y(), cursor.y(), dt, k))
            if abs(new.x() - cursor.x()) < 0.05 and abs(new.y() - cursor.y()) < 0.05:
                new = QPointF(cursor)
        else:
            new = QPointF(cursor)

        vx = (new.x() - self._pos.x()) / max(dt, 1e-3)
        tilt_target = clamp(vx * 0.04, -1.0, 1.0) * self.v("tilt") if companion else 0.0
        tilt_new = follow(self._tilt, tilt_target, dt, 10.0)
        tilting = abs(tilt_new - self._tilt) > 0.01 or abs(tilt_new) > 0.05
        self._tilt = tilt_new

        if self.v("spin"):
            self._spin_phase = (self._spin_phase + self.v("spin") * dt) % 1.0

        # movement sound: fires while the cursor travels, never more than ~3 per second
        self._move_cooldown = max(0.0, self._move_cooldown - dt)
        speed = math.hypot(cursor.x() - self._last_cursor.x(), cursor.y() - self._last_cursor.y()) / max(dt, 1e-3)
        self._last_cursor = QPointF(cursor)
        if speed > 260.0 and self._move_cooldown <= 0.0 and self.v("move_sound"):
            self._sound("move")
            self._move_cooldown = 0.35

        if new != self._pos or animated or tilting:
            self._pos = new
            self.invalidate(old_bounds)
            self.invalidate(self._bounds(new))
        if self._step_fade(dt):
            self.invalidate_all()

    def paint(self, p: QPainter, clip: QRectF) -> None:
        pm = self._sprite.pixmap()
        if pm.isNull():
            return
        w, h = self._size()
        c = self._centre(self._pos)
        p.save()
        p.setOpacity(clamp(self.v("opacity") * self.fade, 0.0, 1.0))
        p.translate(c)
        if self._tilt:
            p.rotate(self._tilt)
        if self.v("spin"):
            p.scale(math.cos(self._spin_phase * 2 * math.pi) or 0.001, 1.0)
        p.drawPixmap(QRectF(-w / 2, -h / 2, w, h), pm, QRectF(pm.rect()))
        p.restore()


# ------------------------------------------------------------------ definitions
def make_info(*, effect_id: str, name: str, description: str, meme_type: str, image: str,
              defaults: dict, builtin: bool, preset_id: str | None = None) -> EffectInfo:
    params = meme_params({**defaults, "mode": meme_type})

    def factory(values, ctx, _image=image, _params=params, _id=effect_id, _name=name):
        return MemePointerEffect(values, ctx, _image, _params, _id, _name)

    return EffectInfo(effect_id, name, description, "meme", meme_type, params, factory,
                      builtin=builtin, preset_id=preset_id)


BUILTIN_MEMES = [
    dict(effect_id="meme.neon_arrow", name="Neon Arrow", meme_type="replacement",
         description="A glowing arrow that replaces the system pointer.",
         image="memes/neon_arrow.png",
         defaults=dict(offset_x=-8, offset_y=-8, click_sound="sounds/tick.wav", click_volume=0.5)),
    dict(effect_id="meme.pointing_hand", name="Pointing Glove", meme_type="replacement",
         description="A cartoon glove with a pointing finger.",
         image="memes/pointing_hand.png",
         defaults=dict(offset_x=-31, offset_y=-5, scale=0.75, click_sound="sounds/pop_3.wav",
                       activation_sound="sounds/whoosh.wav", activation_volume=0.5)),
    dict(effect_id="meme.ghost_buddy", name="Ghost Buddy", meme_type="companion",
         description="A friendly ghost that floats along behind your cursor.",
         image="memes/ghost.png",
         defaults=dict(offset_x=18, offset_y=14, bob=6.0, tilt=16.0, smoothing=0.55,
                       activation_sound="sounds/chime.wav", click_sound="sounds/pop_5.wav")),
    dict(effect_id="meme.kris", name="Kris (Deltarune)", meme_type="companion",
         description="Kris tags along beside your cursor and announces itself when switched on.",
         image="memes/kris.webp",
         defaults=dict(offset_x=16, offset_y=-56, scale=0.763,
                       activation_sound="sounds/kris.mp3", activation_volume=0.9)),
    dict(effect_id="meme.pointing_guy", name="Pointing Guy", meme_type="companion",
         description="A shocked guy who stands beside your cursor, pointing straight at it.",
         image="memes/pointing_guy.png",
         defaults=dict(offset_x=17, offset_y=-57, scale=0.3, smoothing=0.45, tilt=6.0, bob=2.0)),
    dict(effect_id="meme.spinning_coin", name="Spinning Coin", meme_type="companion",
         description="A gold coin that spins beside the cursor and chimes on click.",
         image="memes/coin.png",
         defaults=dict(offset_x=20, offset_y=20, spin=0.9, bob=3.0, smoothing=0.35,
                       click_sound="sounds/coin.wav", click_volume=0.9)),
]


def register(registry, ctx: EffectContext) -> None:
    for d in BUILTIN_MEMES:
        image = str(ctx.assets / d["image"])
        defaults = dict(d["defaults"])
        registry.register(make_info(effect_id=d["effect_id"], name=d["name"], description=d["description"],
                                    meme_type=d["meme_type"], image=image, defaults=defaults, builtin=True))


def preset_info(preset: dict) -> EffectInfo:
    """Build the registry entry for a custom preset (see core/presets.py)."""
    folder = Path(preset["_dir"])
    defaults = dict(offset_x=preset.get("offset_x", 16), offset_y=preset.get("offset_y", 16),
                    scale=preset.get("scale", 1.0))
    if preset.get("sound"):
        defaults["click_sound"] = str(folder / preset["sound"])
        defaults["click_volume"] = 0.9
    return make_info(effect_id=f"custom.{preset['id']}", name=preset["name"],
                     description="Custom meme pointer", meme_type=preset.get("type", "companion"),
                     image=str(folder / preset["image"]), defaults=defaults, builtin=False,
                     preset_id=preset["id"])
