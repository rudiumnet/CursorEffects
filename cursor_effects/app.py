"""Application controller and entry point.

The controller owns every service (settings, audio, registry, overlays, hotkeys) and is the
only thing the UI talks to, so UI code never touches rendering and rendering never touches UI.
"""
from __future__ import annotations

import atexit
import sys

from PySide6.QtCore import QObject, QPointF, Qt, Signal
from PySide6.QtGui import QGuiApplication
from PySide6.QtNetwork import QLocalServer, QLocalSocket
from PySide6.QtWidgets import QApplication

from . import APP_NAME, __version__
from .core import winapi
from .core.assets import ensure_assets
from .core.audio import AudioManager
from .core.effect_base import EffectContext, EffectInfo, EffectRegistry
from .core.hotkeys import HotkeyManager, parse_hotkey
from .core.overlay import OverlayManager
from .core.presets import PresetStore
from .core.settings import DEFAULTS, Settings
from .effects import load_builtin_effects
from .effects.meme_pointer import preset_info

SINGLE_INSTANCE_NAME = "CursorEffects.SingleInstance"


class AppController(QObject):
    selection_changed = Signal(str)
    active_changed = Signal(bool)
    values_changed = Signal(str)        # effect id whose settings changed
    library_changed = Signal()          # effects added/removed (custom presets)

    def __init__(self):
        super().__init__()
        winapi.recover_cursor_after_crash()
        self.settings = Settings()
        self.assets = ensure_assets()
        self.audio = AudioManager(self.settings)
        self.ctx = EffectContext(self.audio, self.assets)
        self.registry = EffectRegistry()
        load_builtin_effects(self.registry, self.ctx)
        self.presets = PresetStore()
        self._sync_presets()
        self.presets.changed.connect(self._presets_changed)
        self.overlay = OverlayManager(self.settings)
        self._active = False

        if not self.registry.all():
            raise RuntimeError("No effects could be loaded - the installation is incomplete.")
        if self.registry.get(self.settings.get("selected_effect")) is None:
            self.settings.set("selected_effect", self.registry.all()[0].id)

        self.hotkeys = HotkeyManager()
        self.hotkeys.triggered.connect(self._on_hotkey)
        self.hotkey_ok = self.hotkeys.register("toggle", self.settings.get("hotkey_toggle"))
        atexit.register(self._emergency_restore)

    # --------------------------------------------------------------- queries
    @property
    def active(self) -> bool:
        return self._active

    def current_info(self) -> EffectInfo:
        info = self.registry.get(self.settings.get("selected_effect")) or self.registry.get("spotlight")
        return info or self.registry.all()[0]

    def effect_values(self, effect_id: str) -> dict:
        info = self.registry.get(effect_id)
        values = info.defaults()
        values.update({k: v for k, v in self.settings.effect_overrides(effect_id).items() if k in values})
        return values

    # ------------------------------------------------------------- selection
    def select_effect(self, effect_id: str) -> None:
        if self.registry.get(effect_id) is None or effect_id == self.settings.get("selected_effect"):
            return
        self.settings.set("selected_effect", effect_id)
        if self._active:
            self._start()
        self.selection_changed.emit(effect_id)

    # ----------------------------------------------------------- activation
    def _start(self) -> None:
        info = self.current_info()
        effect = info.create(self.settings.effect_overrides(info.id), self.ctx)
        effect.exit_requested.connect(lambda: self.set_active(False))
        self.overlay.start(effect)

    def set_active(self, on: bool) -> None:
        on = bool(on)
        if on == self._active:
            return
        self._active = on
        if on:
            self._start()
        else:
            self.overlay.request_exit()
        self.active_changed.emit(on)

    def toggle(self) -> None:
        self.set_active(not self._active)

    def _on_hotkey(self, action: str) -> None:
        if action == "toggle":
            self.toggle()

    # ------------------------------------------------------------ parameters
    def set_value(self, effect_id: str, key: str, value) -> None:
        self.settings.set_effect_value(effect_id, key, value)
        eff = self.overlay.effect
        if eff is not None and eff.id == effect_id and self._active:
            eff.set_value(key, value)
            if key == "mode":
                self.overlay.refresh_cursor_hiding()
        self.values_changed.emit(effect_id)

    def reset_effect(self, effect_id: str) -> None:
        self.settings.reset_effect(effect_id)
        if self._active and self.current_info().id == effect_id:
            self._start()
        self.values_changed.emit(effect_id)

    # --------------------------------------------------------------- presets
    def _sync_presets(self) -> None:
        for info in [i for i in self.registry.all() if not i.builtin]:
            self.registry.unregister(info.id)
        for p in self.presets.list():
            self.registry.register(preset_info(p))

    def _presets_changed(self) -> None:
        self._sync_presets()
        if self.registry.get(self.settings.get("selected_effect")) is None:
            self.select_effect("spotlight")
        elif self._active and not self.current_info().builtin:
            self._start()                        # a preset being edited reloads live
        self.library_changed.emit()

    def delete_preset(self, effect_id: str) -> None:
        info = self.registry.get(effect_id)
        if info is None or info.builtin:
            return
        if self.settings.get("selected_effect") == effect_id:
            if self._active:
                self.set_active(False)
                self.overlay.stop()
            self.settings.set("selected_effect", "spotlight")
            self.selection_changed.emit("spotlight")
        self.settings.reset_effect(effect_id)
        self.presets.delete(info.preset_id)

    # ------------------------------------------------------- general settings
    def set_toggle_hotkey(self, spec: str) -> bool:
        if parse_hotkey(spec) is None:
            return False
        old = self.settings.get("hotkey_toggle")
        if self.hotkeys.register("toggle", spec):
            self.settings.set("hotkey_toggle", spec)
            self.hotkey_ok = True
            return True
        self.hotkey_ok = self.hotkeys.register("toggle", old)
        return False

    def reset_hotkey(self) -> bool:
        return self.set_toggle_hotkey(DEFAULTS["hotkey_toggle"])

    def set_autostart(self, on: bool) -> None:
        winapi.set_autostart(on)
        self.settings.set("launch_at_startup", on)

    def restore_system_cursor(self) -> None:
        winapi.restore_system_cursor()
        self.overlay.refresh_cursor_hiding()

    # ------------------------------------------------------------- lifecycle
    def _emergency_restore(self) -> None:
        if winapi.cursor_hidden():
            winapi.restore_system_cursor()

    def shutdown(self) -> None:
        self._active = False
        self.overlay.stop()
        self.audio.stop_all()
        self.hotkeys.shutdown()
        self.settings.save()
        self._emergency_restore()


# --------------------------------------------------------------------------- entry
def _notify_running_instance() -> bool:
    sock = QLocalSocket()
    sock.connectToServer(SINGLE_INSTANCE_NAME)
    if sock.waitForConnected(300):
        sock.write(b"show")
        sock.flush()
        sock.waitForBytesWritten(300)
        sock.disconnectFromServer()
        return True
    return False


def main() -> None:
    QGuiApplication.setHighDpiScaleFactorRoundingPolicy(Qt.HighDpiScaleFactorRoundingPolicy.PassThrough)
    winapi.set_app_id()
    app = QApplication(sys.argv)
    app.setApplicationName(APP_NAME)
    app.setApplicationVersion(__version__)
    app.setQuitOnLastWindowClosed(False)

    if _notify_running_instance():
        return

    from .ui.icons import app_icon
    from .ui.main_window import MainWindow
    from .ui.theme import build_stylesheet
    from .ui.tray import TrayController

    ctrl = AppController()
    app.setStyleSheet(build_stylesheet(ctrl.assets))
    app.setWindowIcon(app_icon())

    window = MainWindow(ctrl)
    tray = TrayController(ctrl, window)

    QLocalServer.removeServer(SINGLE_INSTANCE_NAME)
    server = QLocalServer()
    server.listen(SINGLE_INSTANCE_NAME)
    server.newConnection.connect(lambda: (server.nextPendingConnection(), window.bring_to_front()))

    app.aboutToQuit.connect(ctrl.shutdown)

    minimized = "--minimized" in sys.argv or ctrl.settings.get("start_minimized")
    if not (minimized and tray.available):
        window.show()
    if ctrl.settings.get("activate_on_launch"):
        ctrl.set_active(True)
    sys.exit(app.exec())
