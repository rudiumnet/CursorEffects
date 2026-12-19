"""Customize: controls are generated from the selected effect's declared parameters."""
from __future__ import annotations

from PySide6.QtCore import QSize, QTimer, Qt
from PySide6.QtWidgets import (QComboBox, QHBoxLayout, QLabel, QPushButton, QVBoxLayout, QWidget)

from .page_base import BADGES, ScrollPage
from .previews import render_preview
from .widgets import (AUDIO_FILTER, Card, ColorButton, FilePicker, SliderRow, ToggleSwitch, accent_button)

LABEL_WIDTH = 170


class ParamRow(QWidget):
    """One labelled control. `param.visible_if` hides it based on the other values."""

    def __init__(self, param, value, on_change, ctrl):
        super().__init__()
        self.param = param
        lay = QHBoxLayout(self)
        lay.setContentsMargins(0, 2, 0, 2)
        lay.setSpacing(16)
        label = QLabel(param.label)
        label.setFixedWidth(LABEL_WIDTH)
        if param.tooltip:
            label.setToolTip(param.tooltip)
        lay.addWidget(label)
        k = param.kind
        if k in ("float", "int"):
            w = SliderRow(param.min, param.max, param.step, value, param.suffix, is_int=(k == "int"))
            w.value_changed.connect(lambda v: on_change(param.key, v))
        elif k == "bool":
            w = ToggleSwitch(bool(value))
            w.toggled.connect(lambda v: on_change(param.key, bool(v)))
        elif k == "color":
            w = ColorButton(value)
            w.color_changed.connect(lambda v: on_change(param.key, v))
        elif k == "choice":
            w = QComboBox()
            for val, text in param.choices:
                w.addItem(text, val)
            w.setCurrentIndex(max(0, w.findData(value)))
            w.setMinimumWidth(240)
            w.currentIndexChanged.connect(lambda _i, c=w: on_change(param.key, c.currentData()))
        elif k == "sound":
            w = FilePicker(value, AUDIO_FILTER, "None", audio=ctrl.audio, resolve=ctrl.ctx.resolve)
            w.path_changed.connect(lambda v: on_change(param.key, v))
        else:
            w = QLabel(str(value))
        if param.tooltip:
            w.setToolTip(param.tooltip)
        lay.addWidget(w, 1 if k in ("float", "int", "sound") else 0)
        if k not in ("float", "int", "sound"):
            lay.addStretch(1)


class CustomizePage(ScrollPage):
    def __init__(self, ctrl):
        super().__init__("Customize", "")
        self.ctrl = ctrl
        self._rows: list[ParamRow] = []
        self._values: dict = {}
        self._info = None

        self.header = Card()
        top = QHBoxLayout()
        top.setSpacing(20)
        self.thumb = QLabel()
        self.thumb.setFixedSize(QSize(256, 144))
        top.addWidget(self.thumb)
        col = QVBoxLayout()
        col.setSpacing(6)
        self.name = QLabel()
        self.name.setObjectName("Title")
        self.badge = QLabel()
        self.badge.setObjectName("Badge")
        self.desc = QLabel()
        self.desc.setObjectName("Muted")
        self.desc.setWordWrap(True)
        row = QHBoxLayout()
        row.addWidget(self.name)
        row.addWidget(self.badge)
        row.addStretch(1)
        col.addLayout(row)
        col.addWidget(self.desc)
        col.addStretch(1)
        btns = QHBoxLayout()
        self.try_btn = accent_button("Turn on")
        self.try_btn.clicked.connect(lambda: ctrl.toggle())
        reset = QPushButton("Reset to defaults")
        reset.clicked.connect(self._reset)
        btns.addWidget(self.try_btn)
        btns.addWidget(reset)
        btns.addStretch(1)
        col.addLayout(btns)
        top.addLayout(col, 1)
        self.header.body.addLayout(top)
        self.body.addWidget(self.header)

        self.groups = QVBoxLayout()
        self.groups.setSpacing(14)
        holder = QWidget()
        holder.setLayout(self.groups)
        self.body.addWidget(holder)
        self.body.addStretch(1)

        self._preview_timer = QTimer(self)
        self._preview_timer.setSingleShot(True)
        self._preview_timer.setInterval(160)
        self._preview_timer.timeout.connect(self._update_thumb)

        ctrl.selection_changed.connect(lambda _id: self.rebuild())
        ctrl.active_changed.connect(self._sync_button)
        self.rebuild()

    # ------------------------------------------------------------------ build
    def rebuild(self) -> None:
        info = self.ctrl.current_info()
        self._info = info
        self._values = self.ctrl.effect_values(info.id)
        self.name.setText(info.name)
        self.badge.setText(BADGES.get(info.meme_type or info.category, info.category.title()))
        self.desc.setText(info.description)
        self._update_thumb()
        self._sync_button()

        while self.groups.count():
            w = self.groups.takeAt(0).widget()
            if w:
                w.deleteLater()
        self._rows = []
        order: list[str] = []
        for p in info.params:
            if p.group not in order:
                order.append(p.group)
        for g in order:
            card = Card(g)
            for p in info.params:
                if p.group == g:
                    row = ParamRow(p, self._values[p.key], self._changed, self.ctrl)
                    self._rows.append(row)
                    card.body.addWidget(row)
            self.groups.addWidget(card)
        self._update_visibility()

    def _update_visibility(self) -> None:
        for r in self._rows:
            vis = r.param.visible_if
            r.setVisible(True if vis is None else bool(vis(self._values)))

    def _changed(self, key: str, value) -> None:
        self._values[key] = value
        self.ctrl.set_value(self._info.id, key, value)
        self._update_visibility()
        self._preview_timer.start()

    def _reset(self) -> None:
        self.ctrl.reset_effect(self._info.id)
        self.rebuild()

    def _update_thumb(self) -> None:
        pm = render_preview(self._info, self._values, self.ctrl.ctx, QSize(256, 144), self.devicePixelRatioF())
        self.thumb.setPixmap(pm)

    def _sync_button(self) -> None:
        self.try_btn.setText("Turn off" if self.ctrl.active else "Turn on")
