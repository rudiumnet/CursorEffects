from __future__ import annotations

from PySide6.QtCore import Qt
from PySide6.QtGui import QCloseEvent
from PySide6.QtWidgets import (QApplication, QButtonGroup, QFrame, QHBoxLayout, QLabel, QMainWindow,
                               QPushButton, QStackedWidget, QVBoxLayout, QWidget)

from .. import APP_NAME
from ..core import winapi
from .customize_page import CustomizePage
from .effects_page import EffectsPage
from .general_page import GeneralPage
from .gallery_page import MemeGalleryPage
from .icons import app_icon
from .widgets import ToggleSwitch


class MainWindow(QMainWindow):
    def __init__(self, ctrl):
        super().__init__()
        self.ctrl = ctrl
        self.allow_quit = False
        self.setWindowTitle(APP_NAME)
        self.setWindowIcon(app_icon())
        self.resize(1120, 760)
        self.setMinimumSize(900, 600)

        root = QWidget()
        lay = QHBoxLayout(root)
        lay.setContentsMargins(0, 0, 0, 0)
        lay.setSpacing(0)
        self.setCentralWidget(root)

        # ---- sidebar
        side = QFrame()
        side.setObjectName("Sidebar")
        side.setFixedWidth(232)
        sl = QVBoxLayout(side)
        sl.setContentsMargins(16, 22, 16, 16)
        sl.setSpacing(4)
        brand = QHBoxLayout()
        logo = QLabel()
        logo.setPixmap(app_icon().pixmap(32, 32))
        name = QLabel(APP_NAME)
        name.setObjectName("Brand")
        brand.addWidget(logo)
        brand.addWidget(name, 1)
        sl.addLayout(brand)
        sl.addSpacing(18)

        self.stack = QStackedWidget()
        self.pages = [("Effects", EffectsPage(ctrl)), ("Customize", CustomizePage(ctrl)),
                      ("Meme Gallery", MemeGalleryPage(ctrl)), ("General", GeneralPage(ctrl))]
        group = QButtonGroup(self)
        for i, (title, page) in enumerate(self.pages):
            b = QPushButton(title)
            b.setObjectName("NavButton")
            b.setCheckable(True)
            b.setCursor(Qt.CursorShape.PointingHandCursor)
            group.addButton(b, i)
            sl.addWidget(b)
            self.stack.addWidget(page)
        group.idClicked.connect(self.stack.setCurrentIndex)
        group.button(0).setChecked(True)
        sl.addStretch(1)

        # ---- status card
        card = QFrame()
        card.setObjectName("StatusCard")
        cl = QVBoxLayout(card)
        cl.setContentsMargins(14, 12, 14, 12)
        cl.setSpacing(6)
        self.current = QLabel()
        self.current.setObjectName("CardTitle")
        self.current.setWordWrap(True)
        row = QHBoxLayout()
        self.state = QLabel()
        self.state.setObjectName("Muted")
        self.switch = ToggleSwitch(ctrl.active)
        self.switch.toggled.connect(ctrl.set_active)
        row.addWidget(self.state, 1)
        row.addWidget(self.switch)
        self.hint = QLabel()
        self.hint.setObjectName("Muted")
        cl.addWidget(self.current)
        cl.addLayout(row)
        cl.addWidget(self.hint)
        sl.addWidget(card)

        lay.addWidget(side)
        lay.addWidget(self.stack, 1)

        ctrl.active_changed.connect(self._sync)
        ctrl.selection_changed.connect(lambda _i: self._sync())
        ctrl.settings.changed.connect(lambda k: self._sync() if k == "hotkey_toggle" else None)
        self._sync()

    def _sync(self) -> None:
        c = self.ctrl
        self.current.setText(c.current_info().name)
        self.state.setText("Active" if c.active else "Off")
        self.hint.setText(f"Shortcut  {c.settings.get('hotkey_toggle')}")
        if self.switch.isChecked() != c.active:
            self.switch.blockSignals(True)
            self.switch.setChecked(c.active)
            self.switch.blockSignals(False)
            self.switch._pos = 1.0 if c.active else 0.0
            self.switch.update()

    def showEvent(self, e) -> None:
        super().showEvent(e)
        winapi.set_dark_title_bar(int(self.winId()))

    def bring_to_front(self) -> None:
        self.showNormal()
        self.raise_()
        self.activateWindow()

    def closeEvent(self, e: QCloseEvent) -> None:
        if not self.allow_quit and self.ctrl.settings.get("close_to_tray"):
            e.ignore()
            self.hide()
            return
        e.accept()
        QApplication.quit()
