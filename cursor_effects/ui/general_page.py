from __future__ import annotations

import os
import sys

from PySide6.QtCore import QUrl
from PySide6.QtGui import QDesktopServices
from PySide6.QtWidgets import QComboBox, QHBoxLayout, QLabel, QPushButton, QWidget

from .. import APP_NAME, __version__
from ..core import winapi
from ..core.paths import data_dir
from .page_base import ScrollPage
from .widgets import Card, HotkeyEdit, SliderRow, ToggleSwitch, hint_label


def _row(card: Card, label: str, control: QWidget, hint: str = "") -> None:
    h = QHBoxLayout()
    h.setSpacing(16)
    l = QLabel(label)
    l.setMinimumWidth(210)
    h.addWidget(l)
    h.addWidget(control, 1 if isinstance(control, SliderRow) else 0)
    if not isinstance(control, SliderRow):
        h.addStretch(1)
    card.body.addLayout(h)
    if hint:
        card.body.addWidget(hint_label(hint))


class GeneralPage(ScrollPage):
    def __init__(self, ctrl):
        super().__init__("General", "Shortcuts, startup behaviour and app-wide settings.")
        self.ctrl = ctrl
        s = ctrl.settings

        # ------------------------------------------------------------- shortcuts
        card = Card("Keyboard shortcut")
        self.hotkey = HotkeyEdit(s.get("hotkey_toggle"))
        self.hotkey.hotkey_changed.connect(self._hotkey_changed)
        reset = QPushButton("Reset")
        reset.clicked.connect(self._hotkey_reset)
        box = QWidget()
        hb = QHBoxLayout(box)
        hb.setContentsMargins(0, 0, 0, 0)
        hb.addWidget(self.hotkey)
        hb.addWidget(reset)
        _row(card, "Turn effect on / off", box)
        self.hotkey_status = QLabel("")
        self.hotkey_status.setObjectName("Muted")
        card.body.addWidget(self.hotkey_status)
        if not ctrl.hotkey_ok:
            self._status("This shortcut is already used by another app. Choose a different one.", error=True)
        self.body.addWidget(card)

        # --------------------------------------------------------------- startup
        card = Card("Startup")
        self.autostart = ToggleSwitch(s.get("launch_at_startup") and (winapi.is_autostart() or not winapi.IS_WIN))
        self.autostart.toggled.connect(ctrl.set_autostart)
        _row(card, "Launch when Windows starts", self.autostart)
        for key, label in (("start_minimized", "Start minimized to the tray"),
                           ("activate_on_launch", "Turn the effect on at launch"),
                           ("close_to_tray", "Closing the window keeps the app in the tray")):
            t = ToggleSwitch(bool(s.get(key)))
            t.toggled.connect(lambda v, k=key: s.set(k, bool(v)))
            _row(card, label, t)
        self.body.addWidget(card)

        # -------------------------------------------------------------- display
        card = Card("Display & performance")
        mon = QComboBox()
        mon.addItem("All monitors", "all")
        mon.addItem("Primary monitor only", "primary")
        mon.setCurrentIndex(max(0, mon.findData(s.get("monitors"))))
        mon.currentIndexChanged.connect(lambda _i: s.set("monitors", mon.currentData()))
        mon.setMinimumWidth(220)
        _row(card, "Show effects on", mon)
        fps = QComboBox()
        for v in (30, 60, 90, 120, 144):
            fps.addItem(f"{v} fps", v)
        fps.setCurrentIndex(max(0, fps.findData(int(s.get("fps")))))
        fps.currentIndexChanged.connect(lambda _i: s.set("fps", fps.currentData()))
        fps.setMinimumWidth(220)
        _row(card, "Frame rate", fps, "Match your monitor's refresh rate for the smoothest tracking. "
                                      "Only the screen areas that change are redrawn, so higher rates stay cheap.")
        self.body.addWidget(card)

        # ---------------------------------------------------------------- audio
        card = Card("Audio")
        vol = SliderRow(0.0, 1.0, 0.01, float(s.get("master_volume")))
        vol.value_changed.connect(lambda v: s.set("master_volume", float(v)))
        _row(card, "Master volume", vol)
        mute = ToggleSwitch(bool(s.get("muted")))
        mute.toggled.connect(lambda v: s.set("muted", bool(v)))
        _row(card, "Mute all sounds", mute)
        self.body.addWidget(card)

        # ------------------------------------------------------------ maintenance
        card = Card("Maintenance")
        row = QWidget()
        rl = QHBoxLayout(row)
        rl.setContentsMargins(0, 0, 0, 0)
        b1 = QPushButton("Restore system cursor")
        b1.clicked.connect(ctrl.restore_system_cursor)
        b2 = QPushButton("Open data folder")
        b2.clicked.connect(lambda: QDesktopServices.openUrl(QUrl.fromLocalFile(str(data_dir()))))
        rl.addWidget(b1)
        rl.addWidget(b2)
        rl.addStretch(1)
        card.body.addWidget(row)
        card.body.addWidget(hint_label(
            "Cursor replacements hide the system pointer while active. If your pointer ever looks missing, "
            "“Restore system cursor” brings it back."))
        self.body.addWidget(card)

        # ---------------------------------------------------------------- notes
        card = Card("Good to know")
        card.body.addWidget(hint_label(
            "• Effects appear over windowed and borderless-fullscreen apps. Windows doesn't allow any overlay "
            "on top of games in exclusive fullscreen mode — switch the game to borderless to use effects there.\n"
            "• Overlays never take focus and clicks pass straight through them.\n"
            "• Some apps (certain games and editors) draw their own cursor; a replacement can't hide that one."))
        v = QLabel(f"{APP_NAME} {__version__}")
        v.setObjectName("Muted")
        card.body.addWidget(v)
        self.body.addWidget(card)
        self.body.addStretch(1)

        s.changed.connect(self._on_setting)

    def _status(self, text: str, error: bool = False) -> None:
        self.hotkey_status.setText(text)
        self.hotkey_status.setStyleSheet("color: #ff6b7a;" if error else "color: #3ddc84;")

    def _hotkey_changed(self, spec: str) -> None:
        if self.ctrl.set_toggle_hotkey(spec):
            self.hotkey.set_value(spec)
            self._status(f"Shortcut set to {spec}.")
        else:
            self.hotkey.set_value(self.ctrl.settings.get("hotkey_toggle"))
            self._status(f"{spec} is already used by another app. Try a different combination.", error=True)

    def _hotkey_reset(self) -> None:
        if self.ctrl.reset_hotkey():
            self.hotkey.set_value(self.ctrl.settings.get("hotkey_toggle"))
            self._status("Shortcut reset to Ctrl+Alt+L.")
        else:
            self._status("Ctrl+Alt+L is already used by another app.", error=True)

    def _on_setting(self, key: str) -> None:
        if key == "hotkey_toggle":
            self.hotkey.set_value(self.ctrl.settings.get("hotkey_toggle"))
