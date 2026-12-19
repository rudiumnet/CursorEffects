"""Crosshair - horizontal and vertical guide lines that follow the cursor."""
from __future__ import annotations

from PySide6.QtCore import QPointF, QRectF, Qt
from PySide6.QtGui import QPainter, QPen

from ..core.effect_base import BoolParam, ChoiceParam, ColorParam, Effect, FloatParam, IntParam
from ..core.gfx import follow, qcolor, scaled_alpha, smoothing_rate

ORDER = 30


class Crosshair(Effect):
    id = "crosshair"
    name = "Crosshair"
    description = "Guide lines that span the screen and follow the cursor."
    category = "standard"
    params = [
        ColorParam("color", "Color", "#CC00E5FF", "Look"),
        FloatParam("thickness", "Thickness", 2.0, 1.0, 12.0, 0.5, "px", "Look"),
        ChoiceParam("style", "Line style", "solid",
                    [("solid", "Solid"), ("dash", "Dashed"), ("dot", "Dotted")], "Look"),
        IntParam("gap", "Center gap", 14, 0, 120, 1, "px", "Shape"),
        BoolParam("full", "Span entire screen", True, "Shape"),
        IntParam("length", "Line length", 160, 20, 1200, 5, "px", "Shape",
                 visible_if=lambda v: not v["full"]),
        FloatParam("smoothing", "Tracking smoothness", 0.0, 0.0, 1.0, 0.01, "", "Motion"),
    ]

    def __init__(self, values=None, ctx=None):
        super().__init__(values, ctx)
        self._pos = QPointF(self.cursor)

    def on_activate(self) -> None:
        self._pos = QPointF(self.cursor)

    def settle(self) -> None:
        self._pos = QPointF(self.cursor)

    def _extent(self) -> float:
        return 0.0 if self.v("full") else self.v("length")

    def _strips(self, c: QPointF) -> list[QRectF]:
        t = self.v("thickness") + 6
        v = self.virtual
        if self.v("full"):
            return [QRectF(v.left(), c.y() - t, v.width(), 2 * t), QRectF(c.x() - t, v.top(), 2 * t, v.height())]
        n = self.v("length") + 8
        return [QRectF(c.x() - n, c.y() - t, 2 * n, 2 * t), QRectF(c.x() - t, c.y() - n, 2 * t, 2 * n)]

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
            for r in self._strips(old) + self._strips(new):
                self.invalidate(r)
        if self._step_fade(dt):
            self.invalidate_all()

    def paint(self, p: QPainter, clip: QRectF) -> None:
        color = scaled_alpha(qcolor(self.v("color")), self.fade)
        style = {"solid": Qt.PenStyle.SolidLine, "dash": Qt.PenStyle.DashLine,
                 "dot": Qt.PenStyle.DotLine}[self.v("style")]
        pen = QPen(color, self.v("thickness"), style, Qt.PenCapStyle.FlatCap)
        p.setPen(pen)
        c, gap, v = self._pos, float(self.v("gap")), self.virtual
        if self.v("full"):
            x0, x1, y0, y1 = v.left(), v.right(), v.top(), v.bottom()
        else:
            n = float(self.v("length"))
            x0, x1, y0, y1 = c.x() - n, c.x() + n, c.y() - n, c.y() + n
        p.drawLine(QPointF(x0, c.y()), QPointF(c.x() - gap, c.y()))
        p.drawLine(QPointF(c.x() + gap, c.y()), QPointF(x1, c.y()))
        p.drawLine(QPointF(c.x(), y0), QPointF(c.x(), c.y() - gap))
        p.drawLine(QPointF(c.x(), c.y() + gap), QPointF(c.x(), y1))


def register(registry, ctx) -> None:
    registry.register_class(Crosshair)
