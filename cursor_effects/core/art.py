"""Procedurally drawn artwork for the built-in effects and the app icon.

Everything is drawn with QPainter and written to PNG on first run (see assets.py), so the
built-in effects reference ordinary image files you can replace with your own."""
from __future__ import annotations

import math

from PySide6.QtCore import QPointF, QRectF, Qt
from PySide6.QtGui import (QBrush, QColor, QImage, QLinearGradient, QPainter, QPainterPath, QPen,
                           QPixmap, QPolygonF, QRadialGradient)

INK = QColor("#15131c")


def _canvas(w: int, h: int) -> tuple[QImage, QPainter]:
    img = QImage(w, h, QImage.Format.Format_ARGB32_Premultiplied)
    img.fill(0)
    p = QPainter(img)
    p.setRenderHints(QPainter.RenderHint.Antialiasing | QPainter.RenderHint.SmoothPixmapTransform)
    return img, p


# ---------------------------------------------------------------------- meme sprites
def draw_neon_arrow() -> QImage:
    """64x64, tip at (8, 8)."""
    img, p = _canvas(64, 64)
    pts = [(0, 0), (0, 17), (4.5, 13), (8, 21), (11, 19.5), (7.5, 12), (13, 12)]
    poly = QPolygonF([QPointF(8 + x * 2.0, 8 + y * 2.0) for x, y in pts])
    for width, alpha in ((12, 28), (8, 55), (5, 100)):
        p.setPen(QPen(QColor(0, 229, 255, alpha), width, Qt.PenStyle.SolidLine,
                      Qt.PenCapStyle.RoundCap, Qt.PenJoinStyle.RoundJoin))
        p.setBrush(Qt.BrushStyle.NoBrush)
        p.drawPolygon(poly)
    g = QLinearGradient(8, 8, 40, 52)
    g.setColorAt(0, QColor("#7cf3ff"))
    g.setColorAt(1, QColor("#b06bff"))
    p.setPen(QPen(QColor("#ffffff"), 2.2, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap,
                  Qt.PenJoinStyle.RoundJoin))
    p.setBrush(g)
    p.drawPolygon(poly)
    p.end()
    return img


def draw_hand() -> QImage:
    """96x112 cartoon glove, fingertip at (31, 5)."""
    img, p = _canvas(96, 112)
    pen = QPen(INK, 3.5, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap, Qt.PenJoinStyle.RoundJoin)
    glove, shade = QColor("#ffffff"), QColor("#d9dce6")
    p.setPen(pen)
    p.setBrush(glove)
    p.drawRoundedRect(QRectF(23, 5, 17, 58), 8.5, 8.5)                 # index finger
    p.drawRoundedRect(QRectF(40, 34, 15, 36), 7.5, 7.5)                # folded fingers
    p.drawRoundedRect(QRectF(54, 38, 15, 34), 7.5, 7.5)
    p.drawRoundedRect(QRectF(68, 44, 14, 30), 7, 7)
    p.drawRoundedRect(QRectF(15, 50, 66, 52), 20, 20)                  # palm
    p.drawEllipse(QPointF(18, 68), 12, 16)                             # thumb
    p.setPen(Qt.PenStyle.NoPen)
    p.setBrush(shade)
    p.drawRoundedRect(QRectF(26, 90, 50, 8), 4, 4)                     # cuff shading
    p.setPen(QPen(INK, 2.5, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
    for x in (47, 61):
        p.drawLine(QPointF(x, 48), QPointF(x, 62))
    p.end()
    return img


def draw_ghost() -> QImage:
    img, p = _canvas(96, 104)
    path = QPainterPath()
    path.moveTo(14, 96)
    path.lineTo(14, 44)
    path.cubicTo(14, 10, 82, 10, 82, 44)
    path.lineTo(82, 96)
    for k in range(4):                                                  # wavy hem
        x0 = 82 - k * 17
        path.quadTo(x0 - 4.25, 84, x0 - 8.5, 96) if k % 2 == 0 else path.quadTo(x0 - 4.25, 108, x0 - 8.5, 96)
    path.lineTo(14, 96)
    path.closeSubpath()
    glow = QRadialGradient(QPointF(48, 52), 60)
    glow.setColorAt(0, QColor(160, 190, 255, 120))
    glow.setColorAt(1, QColor(160, 190, 255, 0))
    p.setPen(Qt.PenStyle.NoPen)
    p.setBrush(glow)
    p.drawEllipse(QPointF(48, 52), 60, 60)
    g = QLinearGradient(0, 8, 0, 100)
    g.setColorAt(0, QColor("#ffffff"))
    g.setColorAt(1, QColor("#cfd8ff"))
    p.setPen(QPen(QColor("#8f9cff"), 3))
    p.setBrush(g)
    p.drawPath(path)
    p.setPen(Qt.PenStyle.NoPen)
    p.setBrush(INK)
    p.drawEllipse(QPointF(37, 46), 6, 9)
    p.drawEllipse(QPointF(59, 46), 6, 9)
    p.setBrush(QColor(255, 140, 170, 160))
    p.drawEllipse(QPointF(28, 60), 6, 4)
    p.drawEllipse(QPointF(68, 60), 6, 4)
    mouth = QPainterPath(QPointF(42, 62))
    mouth.quadTo(QPointF(48, 70), QPointF(54, 62))
    p.setPen(QPen(INK, 3, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
    p.setBrush(Qt.BrushStyle.NoBrush)
    p.drawPath(mouth)
    p.end()
    return img


def draw_coin() -> QImage:
    img, p = _canvas(64, 64)
    g = QLinearGradient(8, 8, 56, 56)
    g.setColorAt(0, QColor("#ffe27a"))
    g.setColorAt(1, QColor("#e09a1c"))
    p.setPen(QPen(QColor("#8a5a0b"), 3))
    p.setBrush(g)
    p.drawEllipse(QPointF(32, 32), 27, 27)
    p.setBrush(Qt.BrushStyle.NoBrush)
    p.setPen(QPen(QColor("#b9770f"), 2.5))
    p.drawEllipse(QPointF(32, 32), 20, 20)
    star = QPolygonF([QPointF(32 + (14 if k % 2 == 0 else 6) * math.cos(-math.pi / 2 + k * math.pi / 5),
                              32 + (14 if k % 2 == 0 else 6) * math.sin(-math.pi / 2 + k * math.pi / 5))
                      for k in range(10)])
    p.setPen(Qt.PenStyle.NoPen)
    p.setBrush(QColor("#fff3b0"))
    p.drawPolygon(star)
    p.end()
    return img


# ------------------------------------------------------------------------- app chrome
def draw_app_icon(size: int = 256, active: bool = False) -> QPixmap:
    pm = QPixmap(size, size)
    pm.fill(Qt.GlobalColor.transparent)
    p = QPainter(pm)
    p.setRenderHints(QPainter.RenderHint.Antialiasing)
    s = size / 256.0
    p.scale(s, s)
    g = QLinearGradient(0, 0, 256, 256)
    g.setColorAt(0, QColor("#8a6cff"))
    g.setColorAt(1, QColor("#3f7dff"))
    p.setPen(Qt.PenStyle.NoPen)
    p.setBrush(g)
    p.drawRoundedRect(QRectF(8, 8, 240, 240), 56, 56)
    halo = QRadialGradient(QPointF(110, 104), 110)
    halo.setColorAt(0, QColor(255, 255, 255, 120))
    halo.setColorAt(1, QColor(255, 255, 255, 0))
    p.setBrush(halo)
    p.drawEllipse(QPointF(110, 104), 110, 110)
    p.setBrush(QColor("white"))
    arrow = QPolygonF([QPointF(x * 7.4 + 78, y * 7.4 + 60) for x, y in
                       [(0, 0), (0, 17), (4.5, 13), (8, 21), (11, 19.5), (7.5, 12), (13, 12)]])
    p.setPen(QPen(QColor(30, 24, 70, 150), 7, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap,
                  Qt.PenJoinStyle.RoundJoin))
    p.drawPolygon(arrow)
    if active:
        p.setPen(QPen(QColor("#14151a"), 10))
        p.setBrush(QColor("#3ddc84"))
        p.drawEllipse(QPointF(204, 204), 30, 30)
    p.end()
    return pm


def draw_chevron() -> QImage:
    img, p = _canvas(24, 24)
    p.setPen(QPen(QColor("#9aa0b4"), 2.4, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap,
                  Qt.PenJoinStyle.RoundJoin))
    p.drawPolyline(QPolygonF([QPointF(7, 9), QPointF(12, 14), QPointF(17, 9)]))
    p.end()
    return img
