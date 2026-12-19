"""Gallery thumbnails: the *real* effect is painted over a mock desktop.

The effect is instantiated in preview mode (no sounds, no timers), jumped to its resting
state and painted through exactly the same code path the live overlay uses."""
from __future__ import annotations

from PySide6.QtCore import QPointF, QRectF, QSize, Qt
from PySide6.QtGui import QColor, QImage, QLinearGradient, QPainter, QPainterPath, QPen, QPixmap

VIRTUAL = QRectF(0, 0, 1280, 720)


def draw_mock_desktop(p: QPainter, r: QRectF) -> None:
    g = QLinearGradient(r.topLeft(), r.bottomRight())
    g.setColorAt(0.0, QColor("#24407f"))
    g.setColorAt(0.55, QColor("#5a3d9c"))
    g.setColorAt(1.0, QColor("#1c6f9c"))
    p.fillRect(r, g)
    p.setPen(Qt.PenStyle.NoPen)
    p.setBrush(QColor(255, 255, 255, 18))
    p.drawEllipse(QPointF(250, 600), 360, 260)
    p.drawEllipse(QPointF(1050, 140), 300, 220)

    def window(x, y, w, h, accent):
        p.setBrush(QColor(0, 0, 0, 60))
        p.drawRoundedRect(QRectF(x + 6, y + 10, w, h), 14, 14)
        p.setBrush(QColor("#f1f3f8"))
        p.drawRoundedRect(QRectF(x, y, w, h), 14, 14)
        p.save()
        shape = QPainterPath()
        shape.addRoundedRect(QRectF(x, y, w, h), 14, 14)
        p.setClipPath(shape)
        p.fillRect(QRectF(x, y, w, 40), accent)
        p.restore()
        for i, c in enumerate(("#ff6b6b", "#ffd166", "#4cd97b")):
            p.setBrush(QColor(c))
            p.drawEllipse(QPointF(x + 22 + i * 22, y + 20), 6, 6)
        p.setBrush(QColor("#c6cbd9"))
        for i in range(7):
            p.drawRoundedRect(QRectF(x + 28, y + 70 + i * 34, w * (0.78 - (i % 3) * 0.14), 12), 6, 6)

    window(120, 90, 520, 400, QColor("#6d5dfc"))
    window(560, 210, 560, 380, QColor("#2f80ed"))
    p.setBrush(QColor(10, 12, 20, 200))
    p.drawRect(QRectF(r.left(), r.bottom() - 48, r.width(), 48))
    for i in range(6):
        p.setBrush(QColor(255, 255, 255, 150 if i else 220))
        p.drawRoundedRect(QRectF(r.width() / 2 - 150 + i * 52, r.bottom() - 38, 28, 28), 8, 8)


def draw_mock_cursor(p: QPainter, at: QPointF) -> None:
    pts = [(0, 0), (0, 17), (4.5, 13), (8, 21), (11, 19.5), (7.5, 12), (13, 12)]
    path = QPainterPath()
    for i, (x, y) in enumerate(pts):
        pt = QPointF(at.x() + x * 1.7, at.y() + y * 1.7)
        path.moveTo(pt) if i == 0 else path.lineTo(pt)
    path.closeSubpath()
    p.setPen(QPen(QColor("white"), 2.5, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap, Qt.PenJoinStyle.RoundJoin))
    p.setBrush(QColor("#111"))
    p.drawPath(path)


def render_preview(info, values: dict, ctx, size: QSize = QSize(288, 162), dpr: float = 1.0,
                   radius: float = 12.0, with_cursor: bool = True) -> QPixmap:
    """Return a rounded thumbnail of `info` rendered with `values`."""
    w, h = int(size.width() * dpr), int(size.height() * dpr)
    k = w / VIRTUAL.width()

    overlay = QImage(w, h, QImage.Format.Format_ARGB32_Premultiplied)
    overlay.fill(0)
    cursor = QPointF(VIRTUAL.width() * 0.5, VIRTUAL.height() * (0.62 if info.category == "stage" else 0.5))
    try:
        effect = info.create(values, ctx)
        effect.set_screens([VIRTUAL])
        effect.activate(cursor, preview=True)
        effect.settle()
        op = QPainter(overlay)
        op.setRenderHints(QPainter.RenderHint.Antialiasing | QPainter.RenderHint.SmoothPixmapTransform)
        op.scale(k, k)
        effect.paint(op, VIRTUAL)
        op.end()
        effect.shutdown()
        effect.deleteLater()
    except Exception:
        pass

    out = QPixmap(w, h)
    out.fill(Qt.GlobalColor.transparent)
    p = QPainter(out)
    p.setRenderHints(QPainter.RenderHint.Antialiasing | QPainter.RenderHint.SmoothPixmapTransform)
    clip = QPainterPath()
    clip.addRoundedRect(QRectF(0, 0, w, h), radius * dpr, radius * dpr)
    p.setClipPath(clip)
    p.save()
    p.scale(k, k)
    draw_mock_desktop(p, VIRTUAL)
    p.restore()
    p.drawImage(0, 0, overlay)
    if with_cursor and info.meme_type != "replacement":
        p.save()
        p.scale(k, k)
        draw_mock_cursor(p, cursor)
        p.restore()
    p.end()
    out.setDevicePixelRatio(dpr)
    return out
