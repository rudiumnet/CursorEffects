"""Small math and painting helpers shared by the effects."""
from __future__ import annotations

import math

from PySide6.QtGui import QColor, QGradient


def clamp(x: float, lo: float, hi: float) -> float:
    return lo if x < lo else hi if x > hi else x


def lerp(a: float, b: float, t: float) -> float:
    return a + (b - a) * t


def smoothstep(e0: float, e1: float, x: float) -> float:
    if e1 == e0:
        return 0.0 if x < e0 else 1.0
    t = clamp((x - e0) / (e1 - e0), 0.0, 1.0)
    return t * t * (3.0 - 2.0 * t)


def follow(cur: float, target: float, dt: float, rate: float) -> float:
    """Frame-rate independent exponential smoothing."""
    return target + (cur - target) * math.exp(-rate * dt)


def smoothing_rate(smoothing: float) -> float:
    """Map a 0..1 'smoothness' setting to a follow rate (1/s). Higher smoothness = lazier."""
    s = clamp(smoothing, 0.0, 1.0)
    return 4.0 + 56.0 * (1.0 - s) ** 2


def ease_out_cubic(t: float) -> float:
    return 1.0 - (1.0 - t) ** 3


def ease_out_back(t: float, k: float = 1.4) -> float:
    t -= 1.0
    return 1.0 + t * t * ((k + 1.0) * t + k)


def ease_in_back(t: float, k: float = 1.2) -> float:
    return t * t * ((k + 1.0) * t - k)


def ease_in_out(t: float) -> float:
    return t * t * (3.0 - 2.0 * t)


def qcolor(value, default: str = "#FFFFFFFF") -> QColor:
    c = QColor(value) if value else QColor()
    return c if c.isValid() else QColor(default)


def color_hex(c: QColor) -> str:
    return c.name(QColor.NameFormat.HexArgb)


def with_alpha(c: QColor, a: float) -> QColor:
    n = QColor(c)
    n.setAlphaF(clamp(a, 0.0, 1.0))
    return n


def scaled_alpha(c: QColor, k: float) -> QColor:
    n = QColor(c)
    n.setAlphaF(clamp(c.alphaF() * k, 0.0, 1.0))
    return n


def falloff_stops(g: QGradient, color: QColor, alpha: float, inner: float,
                  outer: float = 1.0, steps: int = 10, power: float = 1.0) -> None:
    """Fill a gradient: constant `alpha` until `inner`, then a smooth cosine falloff to 0 at `outer`."""
    inner = clamp(inner, 0.0, 0.995)
    g.setColorAt(0.0, with_alpha(color, alpha))
    if inner > 0.0:
        g.setColorAt(inner, with_alpha(color, alpha))
    for i in range(1, steps + 1):
        t = i / steps
        pos = inner + (outer - inner) * t
        a = alpha * (0.5 * (1.0 + math.cos(math.pi * t))) ** power
        g.setColorAt(min(pos, 1.0), with_alpha(color, a))
