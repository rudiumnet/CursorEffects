"""Reusable widgets: toggle switch, slider rows, colour button, sound picker, hotkey editor, cards."""
from __future__ import annotations

from pathlib import Path

from PySide6.QtCore import QPointF, QRectF, QSize, Qt, QVariantAnimation, Signal
from PySide6.QtGui import QColor, QKeyEvent, QPainter, QPen
from PySide6.QtWidgets import (QAbstractButton, QColorDialog, QComboBox, QDoubleSpinBox, QFileDialog,
                               QFrame, QGridLayout, QHBoxLayout, QLabel, QLineEdit, QPushButton,
                               QSlider, QVBoxLayout, QWidget)

from ..core.gfx import color_hex, qcolor
from ..core.hotkeys import MODIFIER_VKS, format_hotkey, parse_hotkey
from . import theme

AUDIO_FILTER = "Audio files (*.wav *.mp3 *.ogg)"
IMAGE_FILTER = "Images (*.png *.gif *.webp)"


def accent_button(text: str) -> QPushButton:
    b = QPushButton(text)
    b.setProperty("accent", True)
    b.setCursor(Qt.CursorShape.PointingHandCursor)
    return b


def flat_button(text: str, danger: bool = False) -> QPushButton:
    b = QPushButton(text)
    b.setProperty("flat", True)
    b.setProperty("danger", danger)
    b.setCursor(Qt.CursorShape.PointingHandCursor)
    return b


class Card(QFrame):
    def __init__(self, title: str = "", parent=None):
        super().__init__(parent)
        self.setObjectName("Card")
        self.body = QVBoxLayout(self)
        self.body.setContentsMargins(20, 16, 20, 16)
        self.body.setSpacing(12)
        if title:
            t = QLabel(title)
            t.setObjectName("CardTitle")
            self.body.addWidget(t)


class ToggleSwitch(QAbstractButton):
    def __init__(self, checked: bool = False, parent=None):
        super().__init__(parent)
        self.setCheckable(True)
        self.setChecked(checked)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setFixedSize(46, 26)
        self._pos = 1.0 if checked else 0.0
        self._anim = QVariantAnimation(self)
        self._anim.setDuration(140)
        self._anim.valueChanged.connect(self._on_anim)
        self.toggled.connect(self._animate)

    def _animate(self, on: bool) -> None:
        self._anim.stop()
        self._anim.setStartValue(self._pos)
        self._anim.setEndValue(1.0 if on else 0.0)
        self._anim.start()

    def _on_anim(self, v) -> None:
        self._pos = float(v)
        self.update()

    def sizeHint(self) -> QSize:
        return QSize(46, 26)

    def paintEvent(self, _e) -> None:
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        off, on = QColor("#383c4f"), QColor(theme.ACCENT)
        t = self._pos
        track = QColor(int(off.red() + (on.red() - off.red()) * t), int(off.green() + (on.green() - off.green()) * t),
                       int(off.blue() + (on.blue() - off.blue()) * t))
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(track)
        p.drawRoundedRect(QRectF(0, 1, 46, 24), 12, 12)
        p.setBrush(QColor("white"))
        p.drawEllipse(QPointF(13 + 20 * t, 13), 9, 9)
        if self.hasFocus():
            p.setBrush(Qt.BrushStyle.NoBrush)
            p.setPen(QPen(QColor(theme.ACCENT_2), 1.5))
            p.drawRoundedRect(QRectF(0.5, 1.5, 45, 23), 11.5, 11.5)


class SliderRow(QWidget):
    """Slider + editable number box. Emits the real (float or int) value."""
    value_changed = Signal(object)

    def __init__(self, lo, hi, step, value, suffix="", is_int=False, parent=None):
        super().__init__(parent)
        self._lo, self._step, self._int = lo, step, is_int
        self._n = max(1, round((hi - lo) / step))
        lay = QHBoxLayout(self)
        lay.setContentsMargins(0, 0, 0, 0)
        lay.setSpacing(12)
        self.slider = QSlider(Qt.Orientation.Horizontal)
        self.slider.setRange(0, self._n)
        self.slider.setMinimumWidth(180)
        self.spin = QDoubleSpinBox()
        self.spin.setButtonSymbols(QDoubleSpinBox.ButtonSymbols.NoButtons)
        self.spin.setRange(lo, hi)
        self.spin.setSingleStep(step)
        self.spin.setDecimals(0 if is_int else (2 if step < 0.1 else 1))
        self.spin.setSuffix(f" {suffix}" if suffix else "")
        self.spin.setFixedWidth(96)
        self.spin.setAlignment(Qt.AlignmentFlag.AlignRight)
        lay.addWidget(self.slider, 1)
        lay.addWidget(self.spin)
        self.set_value(value)
        self.slider.valueChanged.connect(self._from_slider)
        self.spin.valueChanged.connect(self._from_spin)

    def _emit(self, v) -> None:
        self.value_changed.emit(int(round(v)) if self._int else round(float(v), 4))

    def _from_slider(self, i: int) -> None:
        v = self._lo + i * self._step
        self.spin.blockSignals(True)
        self.spin.setValue(v)
        self.spin.blockSignals(False)
        self._emit(v)

    def _from_spin(self, v: float) -> None:
        self.slider.blockSignals(True)
        self.slider.setValue(round((v - self._lo) / self._step))
        self.slider.blockSignals(False)
        self._emit(v)

    def set_value(self, v) -> None:
        self.slider.blockSignals(True)
        self.spin.blockSignals(True)
        self.slider.setValue(round((float(v) - self._lo) / self._step))
        self.spin.setValue(float(v))
        self.slider.blockSignals(False)
        self.spin.blockSignals(False)


class ColorButton(QPushButton):
    color_changed = Signal(str)

    def __init__(self, value: str, parent=None):
        super().__init__(parent)
        self._c = qcolor(value)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setFixedSize(112, 32)
        self.clicked.connect(self._pick)

    def _pick(self) -> None:
        c = QColorDialog.getColor(self._c, self.window(), "Choose color",
                                  QColorDialog.ColorDialogOption.ShowAlphaChannel)
        if c.isValid():
            self._c = c
            self.update()
            self.color_changed.emit(color_hex(c))

    def paintEvent(self, e) -> None:
        super().paintEvent(e)
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        r = QRectF(7, 7, 18, 18)
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(QColor("#555a6d"))
        p.drawRoundedRect(r, 5, 5)
        p.setBrush(QColor("#2e3140"))
        p.drawRect(QRectF(7, 7, 9, 9))
        p.drawRect(QRectF(16, 16, 9, 9))
        p.setBrush(self._c)
        p.setPen(QPen(QColor(255, 255, 255, 70), 1))
        p.drawRoundedRect(r, 5, 5)
        p.setPen(QColor(theme.TEXT))
        p.drawText(QRectF(34, 0, 74, 32), Qt.AlignmentFlag.AlignVCenter, self._c.name(QColor.NameFormat.HexRgb).upper())


class FilePicker(QWidget):
    """File chooser with optional clear and (for audio) test-play button."""
    path_changed = Signal(str)

    def __init__(self, value: str, file_filter: str, empty_text: str, audio=None, resolve=None,
                 clearable: bool = True, parent=None):
        super().__init__(parent)
        self._value = value or ""
        self._filter, self._empty, self._audio, self._resolve = file_filter, empty_text, audio, resolve
        lay = QHBoxLayout(self)
        lay.setContentsMargins(0, 0, 0, 0)
        lay.setSpacing(8)
        self.label = QLabel()
        self.label.setObjectName("Muted")
        self.label.setMinimumWidth(110)
        self.browse = QPushButton("Choose…")
        self.browse.setCursor(Qt.CursorShape.PointingHandCursor)
        self.browse.clicked.connect(self._browse)
        lay.addWidget(self.label, 1)
        self.play = None
        if audio is not None:
            self.play = QPushButton("▶")
            self.play.setFixedWidth(36)
            self.play.setToolTip("Play")
            self.play.clicked.connect(self._test)
            lay.addWidget(self.play)
        lay.addWidget(self.browse)
        self.clear_btn = None
        if clearable:
            self.clear_btn = QPushButton("✕")
            self.clear_btn.setFixedWidth(36)
            self.clear_btn.setToolTip("Remove")
            self.clear_btn.clicked.connect(lambda: self.set_value("", emit=True))
            lay.addWidget(self.clear_btn)
        self._refresh()

    def value(self) -> str:
        return self._value

    def set_value(self, v: str, emit: bool = False) -> None:
        self._value = v or ""
        self._refresh()
        if emit:
            self.path_changed.emit(self._value)

    def _refresh(self) -> None:
        self.label.setText(Path(self._value).name if self._value else self._empty)
        self.label.setToolTip(self._value)
        if self.play:
            self.play.setEnabled(bool(self._value))
        if self.clear_btn:
            self.clear_btn.setEnabled(bool(self._value))

    def _browse(self) -> None:
        start = str(Path(self._value).parent) if self._value and Path(self._value).is_absolute() else ""
        path, _ = QFileDialog.getOpenFileName(self.window(), "Choose file", start, self._filter)
        if path:
            self.set_value(path, emit=True)

    def _test(self) -> None:
        path = self._resolve(self._value) if self._resolve else self._value
        if path and self._audio:
            self._audio.play(path, 1.0)


class HotkeyEdit(QLineEdit):
    """Click, then press the shortcut you want. Esc cancels."""
    hotkey_changed = Signal(str)

    def __init__(self, value: str, parent=None):
        super().__init__(parent)
        self.setReadOnly(True)
        self.setProperty("hotkey", True)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setFixedWidth(220)
        self._value = value
        self.setText(value)

    def set_value(self, v: str) -> None:
        self._value = v
        self.setText(v)

    def focusInEvent(self, e) -> None:
        super().focusInEvent(e)
        self.setText("Press a shortcut…")

    def focusOutEvent(self, e) -> None:
        super().focusOutEvent(e)
        self.setText(self._value)

    def keyPressEvent(self, e: QKeyEvent) -> None:
        if e.key() == Qt.Key.Key_Escape:
            self.clearFocus()
            return
        vk = e.nativeVirtualKey() or self._fallback_vk(e)
        if not vk or vk in MODIFIER_VKS or e.key() in (Qt.Key.Key_Control, Qt.Key.Key_Shift,
                                                         Qt.Key.Key_Alt, Qt.Key.Key_Meta):
            return
        m = e.modifiers()
        mods = [n for n, f in (("Ctrl", Qt.KeyboardModifier.ControlModifier), ("Alt", Qt.KeyboardModifier.AltModifier),
                               ("Shift", Qt.KeyboardModifier.ShiftModifier), ("Win", Qt.KeyboardModifier.MetaModifier))
                if m & f]
        spec = format_hotkey(mods, vk)
        if spec and parse_hotkey(spec):
            self.hotkey_changed.emit(spec)
        self.clearFocus()

    @staticmethod
    def _fallback_vk(e: QKeyEvent) -> int:
        k = e.key()
        return k if 0x30 <= k <= 0x5A else 0


def hint_label(text: str) -> QLabel:
    l = QLabel(text)
    l.setObjectName("Muted")
    l.setWordWrap(True)
    return l


# ------------------------------------------------------------------------ gallery card
class EffectCard(QFrame):
    clicked = Signal(str)
    activated = Signal(str)
    edit_requested = Signal(str)
    rename_requested = Signal(str)
    delete_requested = Signal(str)

    WIDTH, PREVIEW = 312, QSize(288, 162)

    def __init__(self, info, pixmap, badge: str, editable: bool = False, parent=None):
        super().__init__(parent)
        self.info = info
        self.setObjectName("EffectCard")
        self.setFixedWidth(self.WIDTH)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        lay = QVBoxLayout(self)
        lay.setContentsMargins(12, 12, 12, 12)
        lay.setSpacing(8)
        self.thumb = QLabel()
        self.thumb.setFixedSize(self.PREVIEW)
        self.thumb.setPixmap(pixmap)
        lay.addWidget(self.thumb)
        row = QHBoxLayout()
        self.title = QLabel(info.name)
        self.title.setObjectName("CardTitle")
        row.addWidget(self.title, 1)
        b = QLabel(badge)
        b.setObjectName("Badge")
        row.addWidget(b)
        lay.addLayout(row)
        self.desc = QLabel(info.description)
        self.desc.setObjectName("Muted")
        self.desc.setWordWrap(True)
        self.desc.setMinimumHeight(34)
        lay.addWidget(self.desc)
        if editable:
            r = QHBoxLayout()
            r.setSpacing(4)
            e = flat_button("Edit")
            rn = flat_button("Rename")
            d = flat_button("Delete", danger=True)
            e.clicked.connect(lambda: self.edit_requested.emit(self.info.id))
            rn.clicked.connect(lambda: self.rename_requested.emit(self.info.id))
            d.clicked.connect(lambda: self.delete_requested.emit(self.info.id))
            r.addWidget(e)
            r.addWidget(rn)
            r.addWidget(d)
            r.addStretch(1)
            lay.addLayout(r)
        self.setProperty("selected", False)

    def set_pixmap(self, pm) -> None:
        self.thumb.setPixmap(pm)

    def set_selected(self, on: bool) -> None:
        self.setProperty("selected", on)
        self.style().unpolish(self)
        self.style().polish(self)

    def mousePressEvent(self, e) -> None:
        if e.button() == Qt.MouseButton.LeftButton:
            self.clicked.emit(self.info.id)

    def mouseDoubleClickEvent(self, e) -> None:
        if e.button() == Qt.MouseButton.LeftButton:
            self.activated.emit(self.info.id)


class CardGrid(QWidget):
    """Wraps fixed-width cards into as many columns as fit."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self._cards: list[QWidget] = []
        self._grid = QGridLayout(self)
        self._grid.setContentsMargins(0, 0, 0, 0)
        self._grid.setSpacing(16)
        self._cols = 0

    def set_cards(self, cards: list[QWidget]) -> None:
        for c in self._cards:
            self._grid.removeWidget(c)
            c.deleteLater()
        self._cards = list(cards)
        self._cols = 0
        self._reflow(force=True)

    def cards(self) -> list[QWidget]:
        return self._cards

    def resizeEvent(self, e) -> None:
        super().resizeEvent(e)
        self._reflow()

    def _reflow(self, force: bool = False) -> None:
        width = max(self.width(), EffectCard.WIDTH)
        cols = max(1, (width + 16) // (EffectCard.WIDTH + 16))
        if cols == self._cols and not force:
            return
        self._cols = cols
        for c in self._cards:
            self._grid.removeWidget(c)
        for i, c in enumerate(self._cards):
            self._grid.addWidget(c, i // cols, i % cols, Qt.AlignmentFlag.AlignTop | Qt.AlignmentFlag.AlignLeft)
            c.show()
        self._grid.setColumnStretch(cols, 1)
