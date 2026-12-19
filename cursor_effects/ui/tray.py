"""System tray icon: toggle the effect and switch effects without opening the main window."""
from __future__ import annotations

from PySide6.QtGui import QAction, QActionGroup
from PySide6.QtWidgets import QMenu, QSystemTrayIcon

from .icons import app_icon


class TrayController:
    def __init__(self, ctrl, window):
        self.ctrl, self.window = ctrl, window
        self.available = QSystemTrayIcon.isSystemTrayAvailable()
        self.tray = QSystemTrayIcon(app_icon(False), window)
        self.menu = QMenu()
        self.tray.setContextMenu(self.menu)
        self.tray.activated.connect(self._activated)
        self._icons = {False: app_icon(False), True: app_icon(True)}
        ctrl.active_changed.connect(self._refresh)
        ctrl.selection_changed.connect(lambda _id: self._refresh())
        ctrl.library_changed.connect(self._rebuild)
        ctrl.settings.changed.connect(lambda k: self._refresh() if k == "hotkey_toggle" else None)
        self._rebuild()
        if self.available:
            self.tray.show()

    def _rebuild(self) -> None:
        c = self.ctrl
        m = self.menu
        m.clear()
        header = m.addAction("Cursor Effects")
        header.setEnabled(False)
        self.toggle_action = QAction("Effect on", m, checkable=True)
        self.toggle_action.triggered.connect(lambda on: c.set_active(on))
        m.addAction(self.toggle_action)
        m.addSeparator()

        group = QActionGroup(m)
        group.setExclusive(True)
        self._effect_actions = {}
        sections = (("Effects", ("standard", "stage")), ("Memes", ("meme",)))
        for title, cats in sections:
            sub = m.addMenu(title)
            for info in c.registry.where(categories=cats):
                a = QAction(info.name, sub, checkable=True)
                a.triggered.connect(lambda _=False, i=info.id: c.select_effect(i))
                group.addAction(a)
                sub.addAction(a)
                self._effect_actions[info.id] = a
        m.addSeparator()
        m.addAction("Open Cursor Effects", self.window.bring_to_front)
        m.addAction("Restore system cursor", c.restore_system_cursor)
        m.addSeparator()
        m.addAction("Quit", self._quit)
        self._refresh()

    def _refresh(self) -> None:
        c = self.ctrl
        self.toggle_action.blockSignals(True)
        self.toggle_action.setChecked(c.active)
        self.toggle_action.blockSignals(False)
        self.toggle_action.setText(f"Effect on   ({c.settings.get('hotkey_toggle')})")
        sel = c.current_info().id
        for i, a in self._effect_actions.items():
            a.setChecked(i == sel)
        self.tray.setIcon(self._icons[c.active])
        self.tray.setToolTip(f"Cursor Effects - {c.current_info().name} ({'on' if c.active else 'off'})")

    def _activated(self, reason) -> None:
        if reason == QSystemTrayIcon.ActivationReason.Trigger:
            self.ctrl.toggle()
        elif reason == QSystemTrayIcon.ActivationReason.MiddleClick:
            self.window.bring_to_front()

    def _quit(self) -> None:
        self.window.allow_quit = True
        from PySide6.QtWidgets import QApplication
        QApplication.quit()
