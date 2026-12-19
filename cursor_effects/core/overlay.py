"""Overlay windows and the frame loop.

One transparent, always-on-top, click-through window is created per monitor. A single
timer advances the active effect and invalidates only the regions that changed.
The overlay never takes focus and never intercepts mouse or keyboard input.
"""
from __future__ import annotations

import time

from PySide6.QtCore import QObject, QPointF, QRectF, Qt, QTimer
from PySide6.QtGui import QCursor, QGuiApplication, QPainter, QRegion
from PySide6.QtWidgets import QWidget

from . import winapi


class OverlayWindow(QWidget):
    def __init__(self, screen, manager: "OverlayManager"):
        flags = (Qt.WindowType.FramelessWindowHint | Qt.WindowType.WindowStaysOnTopHint
                 | Qt.WindowType.Tool | Qt.WindowType.WindowTransparentForInput
                 | Qt.WindowType.WindowDoesNotAcceptFocus | Qt.WindowType.NoDropShadowWindowHint)
        super().__init__(None, flags)
        self._manager = manager
        self._screen = screen
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)
        self.setAttribute(Qt.WidgetAttribute.WA_ShowWithoutActivating)
        self.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents)
        self.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        self.setScreen(screen)
        self.setGeometry(screen.geometry())

    def show_overlay(self) -> None:
        self.show()
        self.setGeometry(self._screen.geometry())         # re-apply: Qt may rescale across mixed-DPI screens
        winapi.make_overlay(int(self.winId()))

    def global_rect(self) -> QRectF:
        return QRectF(self._screen.geometry())

    def invalidate(self, rects) -> None:
        """rects: True (everything) or a list of QRectF in global desktop coordinates."""
        if rects is True:
            self.update()
            return
        g = self.global_rect()
        region = QRegion()
        for r in rects:
            inter = r.intersected(g)
            if inter.isValid() and not inter.isEmpty():
                local = inter.translated(-g.topLeft()).toAlignedRect().adjusted(-1, -1, 1, 1)
                region += QRegion(local)
        if not region.isEmpty():
            self.update(region)

    def paintEvent(self, event) -> None:
        eff = self._manager.effect
        if eff is None:
            return
        p = QPainter(self)
        p.setClipRegion(event.region())
        p.setRenderHints(QPainter.RenderHint.Antialiasing | QPainter.RenderHint.SmoothPixmapTransform)
        g = self.global_rect()
        p.translate(-g.topLeft())
        clip = QRectF(event.region().boundingRect()).translated(g.topLeft())
        eff.paint(p, clip)
        p.end()


class OverlayManager(QObject):
    def __init__(self, settings):
        super().__init__()
        self.settings = settings
        self.effect = None
        self._windows: list[OverlayWindow] = []
        self._last = 0.0
        self._buttons = 0
        self._timer = QTimer(self)
        self._timer.setTimerType(Qt.TimerType.PreciseTimer)
        self._timer.timeout.connect(self._tick)
        self._topmost = QTimer(self)
        self._topmost.setInterval(1500)
        self._topmost.timeout.connect(self._reassert_topmost)
        app = QGuiApplication.instance()
        app.screenAdded.connect(self._screens_changed)
        app.screenRemoved.connect(self._screens_changed)
        app.primaryScreenChanged.connect(self._screens_changed)
        settings.changed.connect(self._setting_changed)

    # ------------------------------------------------------------------ state
    @property
    def running(self) -> bool:
        return self.effect is not None

    def start(self, effect) -> None:
        self.stop()
        self.effect = effect
        effect.finished.connect(self.stop)
        self._build_windows()
        cursor = QPointF(QCursor.pos())
        effect.activate(cursor)
        self.refresh_cursor_hiding()
        self._last = time.perf_counter()
        self._buttons = winapi.mouse_buttons()
        self._apply_fps()
        self._timer.start()
        self._topmost.start()
        for w in self._windows:
            w.show_overlay()

    def request_exit(self) -> None:
        if self.effect is not None and not self.effect.begin_exit():
            self.stop()

    def stop(self) -> None:
        self._timer.stop()
        self._topmost.stop()
        eff, self.effect = self.effect, None
        for w in self._windows:
            w.hide()
            w.deleteLater()
        self._windows = []
        if winapi.cursor_hidden():
            winapi.restore_system_cursor()
        if eff is not None:
            try:
                eff.finished.disconnect(self.stop)
            except (RuntimeError, TypeError):
                pass
            eff.shutdown()
            eff.deleteLater()

    def refresh_cursor_hiding(self) -> None:
        if self.effect is not None and self.effect.hides_system_cursor():
            winapi.hide_system_cursor()
        elif winapi.cursor_hidden():
            winapi.restore_system_cursor()

    # --------------------------------------------------------------- windows
    def _screens(self):
        screens = QGuiApplication.screens()
        primary = QGuiApplication.primaryScreen()
        if self.settings.get("monitors") == "primary":
            return [primary]
        return [primary] + [s for s in screens if s is not primary]

    def _build_windows(self) -> None:
        for w in self._windows:
            w.hide()
            w.deleteLater()
        screens = self._screens()
        self._windows = [OverlayWindow(s, self) for s in screens]
        if self.effect is not None:
            self.effect.set_screens([QRectF(s.geometry()) for s in screens])

    def _screens_changed(self, *_args) -> None:
        if self.effect is None:
            return
        self._build_windows()
        for w in self._windows:
            w.show_overlay()
        self.effect.invalidate_all()

    def _setting_changed(self, key: str) -> None:
        if self.effect is None:
            return
        if key == "monitors":
            self._screens_changed()
        elif key == "fps":
            self._apply_fps()

    def _apply_fps(self) -> None:
        fps = max(15, min(240, int(self.settings.get("fps") or 60)))
        self._timer.setInterval(max(1, round(1000 / fps)))

    def _reassert_topmost(self) -> None:
        for w in self._windows:
            winapi.keep_topmost(int(w.winId()))

    # ------------------------------------------------------------------ frame
    def _tick(self) -> None:
        eff = self.effect
        if eff is None:
            return
        now = time.perf_counter()
        dt = min(0.1, max(0.0, now - self._last))
        self._last = now
        pos = QPointF(QCursor.pos())

        buttons = winapi.mouse_buttons()
        changed = buttons ^ self._buttons
        if changed:
            for bit, name in ((winapi.BTN_LEFT, "left"), (winapi.BTN_RIGHT, "right"),
                              (winapi.BTN_MIDDLE, "middle")):
                if changed & bit:
                    eff.on_mouse(name, bool(buttons & bit), pos)
            self._buttons = buttons

        eff.advance(dt, pos)
        if self.effect is None:             # the effect finished during advance()
            return
        dirty = eff.take_dirty()
        if dirty is not None:
            for w in self._windows:
                w.invalidate(dirty)
