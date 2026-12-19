"""Ring - a customizable circle around the cursor."""
from __future__ import annotations

import math

from PySide6.QtCore import QPointF, QRectF, Qt
from PySide6.QtGui import QColor, QPainter, QPen

from ..core.effect_base import BoolParam, ColorParam, Effect, FloatParam, IntParam
from ..core.gfx import follow, qcolor, scaled_alpha, smoothing_rate

ORDER = 20


class Ring(Effect):
    id = "ring"
    name = "Ring"
    description = "A clean ring that follows the cursor, with optional glow and click pulse."
    category = "standard"
    params = [
        IntParam("radius", "Radius", 34, 8, 300, 1, "px", "Shape"),
        FloatParam("thickness", "Thickness", 4.0, 1.0, 24.0, 0.5, "px", "Shape"),
        FloatParam("fill", "Fill opacity", 0.0, 0.0, 0.8, 0.01, "", "Shape"),
        ColorParam("color", "Color", "#E67C6CFF", "Look"),
        FloatParam("glow", "Glow", 0.4, 0.0, 1.0, 0.01, "", "Look"),
        BoolParam("pulse", "Pulse on click", True, "Motion"),
        FloatParam("smoothing", "Tracking smoothness", 0.0, 0.0, 1.0, 0.01, "", "Motion"),
    ]

    def __init__(self, values=None, ctx=None):
        super().__init__(values, ctx)
        self._pos = QPointF(self.cursor)
        self._pulse = 0.0

    def on_activate(self) -> None:
        self._pos = QPointF(self.cursor)
        self._pulse = 0.0

    def settle(self) -> None:
        self._pos = QPointF(self.cursor)

    def _bounds(self, c: QPointF) -> QRectF:
        r = (self.v("radius") * 1.35 + self.v("thickness") * 2 + 40 * self.v("glow") + 8)
        return QRectF(c.x() - r, c.y() - r, 2 * r, 2 * r)

    def on_mouse(self, button: str, pressed: bool, pos: QPointF) -> None:
        if pressed and self.v("pulse"):
            self._pulse = 1.0

    def advance(self, dt: float, cursor: QPointF) -> None:
        old = QPointF(self._pos)
        s = self.v("smoothing")
        if s <= 0.001:
            new = QPointF(cursor)
        else:
            k = smoothing_rate(s)
            new = QPointF(follow(old.x(), cursor.x(), dt, k), follow(old.y(), cursor.y(), dt, k))
        moved = new != old
        pulsing = self._pulse > 0.0
        if pulsing:
            self._pulse = max(0.0, self._pulse - dt / 0.28)
        if moved or pulsing:
            self._pos = new
            self.invalidate(self._bounds(old))
            self.invalidate(self._bounds(new))
        if self._step_fade(dt):
            self.invalidate_all()

    def paint(self, p: QPainter, clip: QRectF) -> None:
        color = scaled_alpha(qcolor(self.v("color")), self.fade)
        scale = 1.0 + 0.3 * math.sin(self._pulse * math.pi) if self._pulse > 0 else 1.0
        r = self.v("radius") * scale
        t = self.v("thickness")
        c = self._pos
        p.setBrush(Qt.BrushStyle.NoBrush)
        glow = self.v("glow")
        if glow > 0.01:
            for i in range(1, 6):
                a = glow * 0.22 * (1.0 - i / 6.0)
                p.setPen(QPen(scaled_alpha(color, a),
                              t + i * 3.2 * glow + 1))
                p.drawEllipse(c, r, r)
        if self.v("fill") > 0.001:
            fill = QColor(color)
            fill.setAlphaF(min(1.0, self.v("fill") * self.fade))
            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(fill)
            p.drawEllipse(c, r, r)
            p.setBrush(Qt.BrushStyle.NoBrush)
        p.setPen(QPen(color, t))
        p.drawEllipse(c, r, r)


def register(registry, ctx) -> None:
    registry.register_class(Ring)
