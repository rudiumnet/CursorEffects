"""Target - a targeting reticle with tick marks, optional rotation and a centre dot."""
from __future__ import annotations

import math

from PySide6.QtCore import QPointF, QRectF, Qt
from PySide6.QtGui import QPainter, QPen

from ..core.effect_base import BoolParam, ColorParam, Effect, FloatParam, IntParam
from ..core.gfx import follow, qcolor, scaled_alpha, smoothing_rate

ORDER = 40


class Target(Effect):
    id = "target"
    name = "Target"
    description = "A targeting reticle with tick marks that can slowly rotate."
    category = "standard"
    params = [
        IntParam("radius", "Radius", 52, 12, 300, 1, "px", "Shape"),
        FloatParam("thickness", "Thickness", 2.5, 1.0, 12.0, 0.5, "px", "Shape"),
        IntParam("ticks", "Tick marks", 4, 0, 12, 1, "", "Shape"),
        IntParam("tick_length", "Tick length", 16, 4, 80, 1, "px", "Shape"),
        BoolParam("dot", "Center dot", True, "Shape"),
        ColorParam("color", "Color", "#F2FF4D6D", "Look"),
        FloatParam("spin", "Rotation speed", 35.0, -240.0, 240.0, 1.0, "°/s", "Motion"),
        FloatParam("smoothing", "Tracking smoothness", 0.0, 0.0, 1.0, 0.01, "", "Motion"),
    ]

    def __init__(self, values=None, ctx=None):
        super().__init__(values, ctx)
        self._pos = QPointF(self.cursor)
        self._angle = 0.0

    def on_activate(self) -> None:
        self._pos = QPointF(self.cursor)

    def settle(self) -> None:
        self._pos = QPointF(self.cursor)

    def _bounds(self, c: QPointF) -> QRectF:
        r = self.v("radius") + self.v("tick_length") + self.v("thickness") * 2 + 6
        return QRectF(c.x() - r, c.y() - r, 2 * r, 2 * r)

    def advance(self, dt: float, cursor: QPointF) -> None:
        old = QPointF(self._pos)
        s = self.v("smoothing")
        if s <= 0.001:
            new = QPointF(cursor)
        else:
            k = smoothing_rate(s)
            new = QPointF(follow(old.x(), cursor.x(), dt, k), follow(old.y(), cursor.y(), dt, k))
        spin = self.v("spin")
        moved = new != old
        if spin:
            self._angle = (self._angle + spin * dt) % 360.0
        if moved or spin:
            self._pos = new
            self.invalidate(self._bounds(old))
            self.invalidate(self._bounds(new))
        if self._step_fade(dt):
            self.invalidate_all()

    def paint(self, p: QPainter, clip: QRectF) -> None:
        color = scaled_alpha(qcolor(self.v("color")), self.fade)
        r, t, n = float(self.v("radius")), self.v("thickness"), int(self.v("ticks"))
        tl = float(self.v("tick_length"))
        c = self._pos
        pen = QPen(color, t, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap)
        p.setPen(pen)
        p.setBrush(Qt.BrushStyle.NoBrush)
        rect = QRectF(c.x() - r, c.y() - r, 2 * r, 2 * r)
        if n <= 0:
            p.drawEllipse(c, r, r)
        else:
            gap = 14.0                                           # degrees left open at each tick
            step = 360.0 / n
            for i in range(n):
                start = self._angle + i * step + gap / 2
                p.drawArc(rect, int(-start * 16), int(-(step - gap) * 16))
            for i in range(n):
                a = math.radians(self._angle + i * step)
                ca, sa = math.cos(a), math.sin(a)
                p.drawLine(QPointF(c.x() + ca * (r - tl), c.y() + sa * (r - tl)),
                           QPointF(c.x() + ca * (r + tl * 0.45), c.y() + sa * (r + tl * 0.45)))
        if self.v("dot"):
            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(color)
            p.drawEllipse(c, t * 1.4 + 1, t * 1.4 + 1)


def register(registry, ctx) -> None:
    registry.register_class(Target)
