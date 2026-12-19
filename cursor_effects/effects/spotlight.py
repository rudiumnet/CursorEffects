"""Spotlight - dim the whole desktop, keep a soft-edged circle around the cursor bright."""
from __future__ import annotations

from PySide6.QtCore import QPointF, QRectF, Qt
from PySide6.QtGui import QColor, QPainter, QRadialGradient

from ..core.effect_base import Effect, FloatParam, IntParam
from ..core.gfx import falloff_stops, follow, smoothing_rate

ORDER = 10


class Spotlight(Effect):
    id = "spotlight"
    name = "Spotlight"
    description = "Dims the screen and keeps a bright circle around your cursor."
    category = "standard"
    params = [
        IntParam("radius", "Radius", 170, 40, 700, 5, "px", "Shape"),
        FloatParam("softness", "Edge softness", 0.35, 0.0, 1.0, 0.01, "", "Shape"),
        FloatParam("darkness", "Darkness", 0.75, 0.05, 0.98, 0.01, "", "Shape"),
        FloatParam("smoothing", "Tracking smoothness", 0.2, 0.0, 1.0, 0.01, "", "Motion",
                   "0 follows the cursor instantly; higher values glide behind it."),
    ]

    def __init__(self, values=None, ctx=None):
        super().__init__(values, ctx)
        self._pos = QPointF(self.cursor)

    def on_activate(self) -> None:
        self._pos = QPointF(self.cursor)

    def settle(self) -> None:
        self._pos = QPointF(self.cursor)

    def _bounds(self, c: QPointF) -> QRectF:
        r = self.v("radius") + 6
        return QRectF(c.x() - r, c.y() - r, 2 * r, 2 * r)

    def advance(self, dt: float, cursor: QPointF) -> None:
        old = QPointF(self._pos)
        s = self.v("smoothing")
        if s <= 0.001:
            new = QPointF(cursor)
        else:
            k = smoothing_rate(s)
            new = QPointF(follow(old.x(), cursor.x(), dt, k), follow(old.y(), cursor.y(), dt, k))
            if abs(new.x() - cursor.x()) < 0.05 and abs(new.y() - cursor.y()) < 0.05:
                new = QPointF(cursor)
        if new != old:
            self._pos = new
            self.invalidate(self._bounds(old))
            self.invalidate(self._bounds(new))
        if self._step_fade(dt):
            self.invalidate_all()

    def paint(self, p: QPainter, clip: QRectF) -> None:
        dark = self.v("darkness") * self.fade
        if dark > 0.002:
            p.fillRect(clip, QColor(0, 0, 0, int(255 * dark)))
        r = float(self.v("radius"))
        g = QRadialGradient(self._pos, r)
        falloff_stops(g, QColor(0, 0, 0), 1.0, 1.0 - self.v("softness"))
        p.save()
        p.setCompositionMode(QPainter.CompositionMode.CompositionMode_DestinationOut)
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(g)
        p.drawEllipse(self._pos, r, r)
        p.restore()


def register(registry, ctx) -> None:
    registry.register_class(Spotlight)
