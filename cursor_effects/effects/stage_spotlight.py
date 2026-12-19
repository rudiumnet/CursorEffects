"""Stage Spotlight - a theatrical follow-spot with a visible, hazy light cone.

How it is drawn (all cheap, no shaders):

  1. Room darkness  - the desktop is dimmed, then the lit pool (and a faint spill of bounce
                      light around it) is punched out of the dimming.
  2. Light beam     - a cone from the virtual lamp to the cursor. It is rendered ONCE into a
                      cached image, column by column, each column a vertical gradient with a
                      soft-edged profile, hot core, haze halo and a brightness that fades with
                      distance from the lens. Per frame it is only transformed and blitted.
  3. Floor pool     - an elliptical radial gradient (foreshortened for perspective) in the
                      light's colour, plus a small hot spot.
  4. Lens glow      - a bloom where the beam leaves the lamp.
  5. Dust motes     - tiny particles drifting inside the beam sell the "haze" look.

Because the lamp is rigid relative to the pool, the beam image never needs re-rendering while
the cursor moves; only parameter changes rebuild it.
"""
from __future__ import annotations

import math
import random

from PySide6.QtCore import QPointF, QRectF, Qt
from PySide6.QtGui import QColor, QImage, QLinearGradient, QPainter, QRadialGradient, QTransform

from ..core.effect_base import BoolParam, ChoiceParam, ColorParam, Effect, FloatParam, IntParam
from ..core.gfx import clamp, falloff_stops, follow, lerp, qcolor, smoothing_rate, smoothstep, with_alpha

ORDER = 50


class StageSpotlight(Effect):
    id = "stage_spotlight"
    name = "Stage Spotlight"
    description = "A volumetric theatrical spotlight: hazy beam, bright pool, soft light gradients."
    category = "stage"
    fade_time = 0.3
    params = [
        ChoiceParam("mode", "Mode", "follow", [("follow", "Follow cursor"), ("fixed", "Fixed position")], "Beam"),
        FloatParam("fixed_x", "Spot position X", 50.0, 0.0, 100.0, 1.0, "%", "Beam",
                   visible_if=lambda v: v["mode"] == "fixed"),
        FloatParam("fixed_y", "Spot position Y", 62.0, 0.0, 100.0, 1.0, "%", "Beam",
                   visible_if=lambda v: v["mode"] == "fixed"),
        IntParam("beam_length", "Beam length", 760, 150, 2400, 10, "px", "Beam"),
        IntParam("beam_width", "Beam width", 150, 30, 520, 5, "px", "Beam",
                 tooltip="Radius of the lit pool; the cone widens from the lamp to this size."),
        IntParam("lens_width", "Lamp lens width", 34, 6, 160, 1, "px", "Beam"),
        FloatParam("angle", "Light angle", 0.0, -70.0, 70.0, 1.0, "°", "Beam"),
        FloatParam("perspective", "Floor perspective", 0.5, 0.0, 1.0, 0.01, "", "Beam",
                   "0 = round pool, 1 = flat stage-floor ellipse."),
        ColorParam("color", "Light color", "#FFFFE9BF", "Light"),
        FloatParam("intensity", "Intensity", 0.85, 0.0, 1.0, 0.01, "", "Light"),
        FloatParam("haze", "Atmospheric haze", 0.55, 0.0, 1.0, 0.01, "", "Light"),
        FloatParam("softness", "Edge softness", 0.5, 0.0, 1.0, 0.01, "", "Light"),
        FloatParam("room_darkness", "Room darkness", 0.6, 0.0, 0.95, 0.01, "", "Light"),
        BoolParam("dust", "Dust motes in the beam", True, "Light"),
        FloatParam("smoothing", "Tracking smoothness", 0.25, 0.0, 1.0, 0.01, "", "Motion",
                   visible_if=lambda v: v["mode"] == "follow"),
    ]

    def __init__(self, values=None, ctx=None):
        super().__init__(values, ctx)
        self._pos = QPointF(self.cursor)
        self._beam: QImage | None = None
        self._beam_key = None
        self._dust: list[list[float]] = []
        self._rng = random.Random(11)
        self._t = 0.0
        self._dust_clock = 0.0
        self._rebuild_dust()

    # ---------------------------------------------------------------- geometry
    def _target(self, cursor: QPointF) -> QPointF:
        if self.v("mode") == "fixed":
            s = self.screens[0]
            return QPointF(s.left() + s.width() * self.v("fixed_x") / 100.0,
                           s.top() + s.height() * self.v("fixed_y") / 100.0)
        return QPointF(cursor)

    def _geo(self, spot: QPointF):
        a = math.radians(self.v("angle"))
        L = float(self.v("beam_length"))
        src = QPointF(spot.x() + L * math.sin(a), spot.y() - L * math.cos(a))
        R = float(self.v("beam_width"))
        ry = R * (1.0 - 0.65 * self.v("perspective"))
        return src, 90.0 + self.v("angle"), L, R, ry, self.v("lens_width") / 2.0

    def _beam_height(self) -> int:
        R, soft = self.v("beam_width"), self.v("softness")
        return int(2 * (R * (1.0 + 0.18 + 0.6 * soft) + 6)) + 4

    def _bounds(self, spot: QPointF) -> QRectF:
        src, rot, L, R, ry, w0 = self._geo(spot)
        t = QTransform()
        t.translate(src.x(), src.y())
        t.rotate(rot)
        H = self._beam_height()
        beam = t.mapRect(QRectF(0, -H / 2, L, H))
        pool = QRectF(spot.x() - R * 2.6, spot.y() - ry * 2.6, R * 5.2, ry * 5.2)
        lens_r = max(w0 * 2.6, 34.0)
        lens = QRectF(src.x() - lens_r, src.y() - lens_r, 2 * lens_r, 2 * lens_r)
        return beam.united(pool).united(lens).adjusted(-4, -4, 4, 4)

    # -------------------------------------------------------------- lifecycle
    def on_activate(self) -> None:
        self._pos = self._target(self.cursor)

    def settle(self) -> None:
        self._pos = self._target(self.cursor)

    def on_value_changed(self, key: str) -> None:
        self._beam = None
        if key in ("haze", "beam_length", "beam_width", "lens_width"):
            self._rebuild_dust()

    def _rebuild_dust(self) -> None:
        n = int(30 * self.v("haze")) + (6 if self.v("haze") > 0 else 0)
        rnd = self._rng
        self._dust = [[rnd.uniform(0.04, 0.98), rnd.uniform(-1, 1), rnd.uniform(0.9, 2.1),
                       rnd.uniform(0, 6.28), rnd.uniform(0.6, 1.8), rnd.uniform(0.004, 0.02),
                       rnd.uniform(-0.05, 0.05)] for _ in range(n)]       # u, v, size, phase, rate, du, dv

    def advance(self, dt: float, cursor: QPointF) -> None:
        old = QPointF(self._pos)
        tgt = self._target(cursor)
        s = self.v("smoothing") if self.v("mode") == "follow" else 0.0
        if s <= 0.001:
            new = tgt
        else:
            k = smoothing_rate(s)
            new = QPointF(follow(old.x(), tgt.x(), dt, k), follow(old.y(), tgt.y(), dt, k))
            if abs(new.x() - tgt.x()) < 0.05 and abs(new.y() - tgt.y()) < 0.05:
                new = tgt
        if new != old:
            self._pos = new
            self.invalidate(self._bounds(old))
            self.invalidate(self._bounds(new))
        if self.v("dust") and self._dust:
            self._t += dt
            self._dust_clock += dt
            for d in self._dust:
                d[0] += d[5] * dt
                d[1] += d[6] * dt
                if d[0] > 0.99:
                    d[0] = 0.04
                if abs(d[1]) > 1.0:
                    d[6] = -d[6]
            if self._dust_clock >= 1.0 / 30.0:                      # animate dust at 30 fps
                self._dust_clock = 0.0
                self.invalidate(self._bounds(self._pos))
        if self._step_fade(dt):
            self.invalidate_all()

    # ------------------------------------------------------------- beam image
    @staticmethod
    def _profile(u: float, soft: float, haze: float) -> float:
        """Cross-section brightness at normalised distance u from the beam axis (u=1 is the cone edge)."""
        core = 1.0 - smoothstep(1.0 - 0.9 * soft, 1.04 + 0.6 * soft, u)
        centre = 0.62 + 0.38 * math.exp(-(u * 1.5) ** 2)
        halo = 0.22 * haze * math.exp(-(u * u) / (2.0 * (0.85 + 0.5 * soft) ** 2))
        return min(1.0, core * centre + halo)

    def _beam_image(self) -> QImage:
        L, R = int(self.v("beam_length")), float(self.v("beam_width"))
        w0, soft, haze, inten = self.v("lens_width") / 2.0, self.v("softness"), self.v("haze"), self.v("intensity")
        color = qcolor(self.v("color"))
        key = (L, R, w0, soft, haze, inten, color.rgba())
        if self._beam is not None and key == self._beam_key:
            return self._beam
        H = self._beam_height()
        img = QImage(L + 2, H, QImage.Format.Format_ARGB32_Premultiplied)
        img.fill(0)
        p = QPainter(img)
        vis = clamp((0.12 + 0.88 * haze) * inten * 1.05, 0.0, 0.95) * color.alphaF()
        cy, half_max = H / 2.0, H / 2.0 - 2
        samples = 17
        step = 2
        rgb = QColor(color.red(), color.green(), color.blue())
        for x in range(0, L, step):
            t = x / L
            half = lerp(w0, R * 0.92, t)
            ext = min(half * (1.18 + 0.6 * soft), half_max)
            axial = (0.30 + 0.70 * (1.0 - t) ** 1.2) * (1.0 - 0.7 * smoothstep(0.88, 1.0, t))
            g = QLinearGradient(0, cy - ext, 0, cy + ext)
            for i in range(samples):
                s = i / (samples - 1)
                u = abs(2.0 * s - 1.0) * ext / half
                g.setColorAt(s, with_alpha(rgb, vis * axial * self._profile(u, soft, haze)))
            p.fillRect(x, int(cy - ext), step, int(2 * ext) + 1, g)
        p.end()
        self._beam, self._beam_key = img, key
        return img

    # ------------------------------------------------------------------ paint
    def paint(self, p: QPainter, clip: QRectF) -> None:
        spot = self._pos
        src, rot, L, R, ry, w0 = self._geo(spot)
        soft, haze = self.v("softness"), self.v("haze")
        inten = self.v("intensity") * self.fade
        color = qcolor(self.v("color"))
        rgb = QColor(color.red(), color.green(), color.blue())
        dark = self.v("room_darkness") * self.fade
        flat = ry / R
        p.setPen(Qt.PenStyle.NoPen)

        # 1. room darkness with the lit pool cut out of it
        if dark > 0.003:
            p.fillRect(clip, QColor(0, 0, 0, int(255 * dark)))
            p.save()
            p.setCompositionMode(QPainter.CompositionMode.CompositionMode_DestinationOut)
            p.translate(spot)
            p.scale(1.0, flat)
            spill = QRadialGradient(QPointF(0, 0), R * 2.5)
            falloff_stops(spill, QColor(0, 0, 0), 0.5 * clamp(inten + 0.15, 0, 1), 0.0, power=1.3)
            p.setBrush(spill)
            p.drawEllipse(QPointF(0, 0), R * 2.5, R * 2.5)
            hole = QRadialGradient(QPointF(0, 0), R * 1.15)
            falloff_stops(hole, QColor(0, 0, 0), 1.0, (0.15 + 0.7 * (1.0 - soft)) / 1.15)
            p.setBrush(hole)
            p.drawEllipse(QPointF(0, 0), R * 1.15, R * 1.15)
            p.restore()

        # 2. the volumetric beam (cached image, transformed)
        beam = self._beam_image()
        p.save()
        p.translate(src)
        p.rotate(rot)
        p.setOpacity(clamp(self.fade, 0.0, 1.0))
        p.drawImage(QPointF(0, -beam.height() / 2.0), beam)
        # 5. dust motes riding in the beam
        if self.v("dust") and self._dust:
            vis = clamp((0.10 + 0.90 * haze) * inten, 0.0, 1.0)
            bright = QColor(min(255, rgb.red() + 40), min(255, rgb.green() + 40), min(255, rgb.blue() + 40))
            for u, v_, size, phase, rate, _du, _dv in self._dust:
                tw = 0.5 + 0.5 * math.sin(self._t * rate * 2.2 + phase)
                a = vis * (0.20 + 0.65 * tw) * math.sin(math.pi * u) ** 0.6
                half = lerp(w0, R * 0.92, u)
                p.setBrush(with_alpha(bright, a))
                p.drawEllipse(QPointF(u * L, v_ * half * 0.85), size, size)
        p.restore()

        # 3. light pool on the floor + hot spot
        p.save()
        p.translate(spot)
        p.scale(1.0, flat)
        pool = QRadialGradient(QPointF(0, 0), R * 1.15)
        falloff_stops(pool, rgb, 0.78 * inten * color.alphaF(), (0.10 + 0.5 * (1.0 - soft)) / 1.15, power=1.0)
        p.setBrush(pool)
        p.drawEllipse(QPointF(0, 0), R * 1.15, R * 1.15)
        core = QRadialGradient(QPointF(0, 0), R * 0.5)
        falloff_stops(core, QColor(255, 255, 255), 0.42 * inten, 0.0, power=1.3)
        p.setBrush(core)
        p.drawEllipse(QPointF(0, 0), R * 0.5, R * 0.5)
        p.restore()

        # 4. lens bloom
        lens_r = max(w0 * 2.6, 34.0)
        bloom = QRadialGradient(src, lens_r)
        falloff_stops(bloom, QColor(255, 252, 240), 0.95 * inten, 0.12, power=1.2)
        p.setBrush(bloom)
        p.drawEllipse(src, lens_r, lens_r)


def register(registry, ctx) -> None:
    registry.register_class(StageSpotlight)
