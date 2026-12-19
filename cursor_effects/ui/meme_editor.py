"""The deliberately small meme editor: an image, a sound, and an X/Y offset from the hotspot."""
from __future__ import annotations

from pathlib import Path

from PySide6.QtCore import QPointF, QRectF, Qt, Signal
from PySide6.QtGui import QColor, QPainter, QPainterPath, QPen
from PySide6.QtWidgets import (QDialog, QHBoxLayout, QInputDialog, QLabel, QMessageBox, QPushButton,
                               QSpinBox, QVBoxLayout, QWidget)

from ..core.sprites import Sprite
from . import theme
from .previews import draw_mock_cursor
from .widgets import AUDIO_FILTER, IMAGE_FILTER, FilePicker, accent_button, hint_label

MAX_DEFAULT_SIZE = 180.0       # images larger than this are shown scaled down by default


class OffsetCanvas(QWidget):
    """Shows the hotspot as the origin and the image at its offset. Drag the image to move it."""
    offset_changed = Signal(int, int)

    def __init__(self):
        super().__init__()
        self.setMinimumSize(440, 360)
        self.setCursor(Qt.CursorShape.OpenHandCursor)
        self._sprite: Sprite | None = None
        self._img_scale = 1.0
        self._ox, self._oy = 16, 16
        self._view = 1.0
        self._origin = QPointF()
        self._drag = None
        self._refit()

    # ------------------------------------------------------------------ state
    def set_image(self, path: str, img_scale: float) -> bool:
        if self._sprite:
            self._sprite.stop()
        sprite = Sprite(path, self)
        if not sprite.valid():
            self._sprite = None
            self.update()
            return False
        sprite.frame_changed.connect(self.update)
        sprite.start()
        self._sprite, self._img_scale = sprite, img_scale
        self._refit()
        self.update()
        return True

    def image_scale(self) -> float:
        return self._img_scale

    def natural_size(self):
        return self._sprite.size() if self._sprite else None

    def set_offset(self, x: int, y: int) -> None:
        self._ox, self._oy = x, y
        if self._drag is None:
            self._refit()
        self.update()

    def _img_size(self) -> tuple[float, float]:
        if not self._sprite:
            return 0.0, 0.0
        s = self._sprite.size()
        return s.width() * self._img_scale, s.height() * self._img_scale

    def _refit(self) -> None:
        w, h = self._img_size()
        bbox = QRectF(min(0, self._ox), min(0, self._oy), 0, 0).united(QRectF(self._ox, self._oy, w, h)).united(
            QRectF(0, 0, 1, 1))
        avail_w, avail_h = max(80, self.width() - 90), max(80, self.height() - 90)
        self._view = max(0.05, min(2.0, avail_w / max(1.0, bbox.width()), avail_h / max(1.0, bbox.height())))
        self._origin = QPointF(self.width() / 2, self.height() / 2) - bbox.center() * self._view

    def resizeEvent(self, e) -> None:
        super().resizeEvent(e)
        if self._drag is None:
            self._refit()

    # ----------------------------------------------------------------- events
    def _img_rect(self) -> QRectF:
        w, h = self._img_size()
        return QRectF(self._origin.x() + self._ox * self._view, self._origin.y() + self._oy * self._view,
                      w * self._view, h * self._view)

    def mousePressEvent(self, e) -> None:
        if e.button() == Qt.MouseButton.LeftButton and self._sprite and self._img_rect().contains(e.position()):
            self._drag = (e.position(), self._ox, self._oy)
            self.setCursor(Qt.CursorShape.ClosedHandCursor)

    def mouseMoveEvent(self, e) -> None:
        if self._drag:
            start, ox, oy = self._drag
            d = (e.position() - start) / self._view
            self._ox, self._oy = int(round(ox + d.x())), int(round(oy + d.y()))
            self.offset_changed.emit(self._ox, self._oy)
            self.update()

    def mouseReleaseEvent(self, e) -> None:
        if self._drag:
            self._drag = None
            self.setCursor(Qt.CursorShape.OpenHandCursor)
            self._refit()
            self.update()

    # ------------------------------------------------------------------ paint
    def paintEvent(self, _e) -> None:
        p = QPainter(self)
        p.setRenderHints(QPainter.RenderHint.Antialiasing | QPainter.RenderHint.SmoothPixmapTransform)
        r = QRectF(self.rect()).adjusted(0.5, 0.5, -0.5, -0.5)
        clip = QPainterPath()
        clip.addRoundedRect(r, 14, 14)
        p.setClipPath(clip)
        p.fillRect(r, QColor("#101117"))
        # dotted grid
        p.setPen(QPen(QColor("#22252f"), 2))
        for gx in range(12, self.width(), 24):
            for gy in range(12, self.height(), 24):
                p.drawPoint(gx, gy)
        o = self._origin
        # axes through the hotspot
        axis = QPen(QColor(124, 108, 255, 120), 1.2, Qt.PenStyle.DashLine)
        p.setPen(axis)
        p.drawLine(QPointF(0, o.y()), QPointF(self.width(), o.y()))
        p.drawLine(QPointF(o.x(), 0), QPointF(o.x(), self.height()))
        p.setPen(QColor(theme.MUTED))
        p.drawText(QPointF(self.width() - 34, o.y() - 8), "+X")
        p.drawText(QPointF(o.x() + 8, self.height() - 12), "+Y")
        # image
        if self._sprite:
            ir = self._img_rect()
            pm = self._sprite.pixmap()
            p.drawPixmap(ir, pm, QRectF(pm.rect()))
            p.setPen(QPen(QColor(77, 141, 255, 200), 1.2, Qt.PenStyle.DotLine))
            p.setBrush(Qt.BrushStyle.NoBrush)
            p.drawRect(ir)
        else:
            p.setPen(QColor(theme.MUTED))
            p.drawText(self.rect(), Qt.AlignmentFlag.AlignCenter, "Choose an image to place it")
        # hotspot + a real-looking cursor with its tip on the origin
        p.save()
        draw_mock_cursor(p, o)
        p.restore()
        p.setPen(QPen(QColor("#ff6b7a"), 2))
        p.setBrush(Qt.BrushStyle.NoBrush)
        p.drawEllipse(o, 5, 5)
        p.setPen(QPen(QColor(theme.BORDER), 1))
        p.setClipping(False)
        p.drawRoundedRect(r, 14, 14)


class MemeEditorDialog(QDialog):
    def __init__(self, ctrl, preset: dict | None = None, parent=None):
        super().__init__(parent)
        self.ctrl = ctrl
        self.preset = preset
        self.saved_effect_id: str | None = None
        self.setWindowTitle("Edit meme pointer" if preset else "Create meme pointer")
        self.setModal(True)
        self.resize(900, 520)

        root = QHBoxLayout(self)
        root.setContentsMargins(24, 24, 24, 24)
        root.setSpacing(24)

        left = QVBoxLayout()
        self.canvas = OffsetCanvas()
        left.addWidget(self.canvas, 1)
        left.addWidget(hint_label("The red dot is the cursor hotspot (0, 0). Drag the image or type an offset."))
        root.addLayout(left, 3)

        form = QVBoxLayout()
        form.setSpacing(8)
        title = QLabel(self.windowTitle())
        title.setObjectName("Title")
        form.addWidget(title)
        form.addSpacing(8)

        form.addWidget(self._label("Image"))
        self.image = FilePicker("", IMAGE_FILTER, "PNG, GIF or WebP", clearable=False)
        self.image.path_changed.connect(self._image_chosen)
        form.addWidget(self.image)

        form.addSpacing(10)
        form.addWidget(self._label("Sound effect"))
        self.sound = FilePicker("", AUDIO_FILTER, "Optional · WAV, MP3 or OGG", audio=ctrl.audio)
        form.addWidget(self.sound)
        form.addWidget(hint_label("Plays on mouse click. More sound events are in Customize."))

        form.addSpacing(10)
        form.addWidget(self._label("Cursor offset"))
        row = QHBoxLayout()
        self.sx, self.sy = QSpinBox(), QSpinBox()
        for lab, sp in (("X", self.sx), ("Y", self.sy)):
            sp.setButtonSymbols(QSpinBox.ButtonSymbols.NoButtons)
            sp.setRange(-4000, 4000)
            sp.setSuffix(" px")
            sp.setFixedWidth(110)
            row.addWidget(QLabel(lab))
            row.addWidget(sp)
            row.addSpacing(10)
        row.addStretch(1)
        form.addLayout(row)
        form.addWidget(hint_label("Measured from the cursor hotspot to the image's top-left corner. "
                                  "Positive X is right, positive Y is down."))
        form.addStretch(1)

        buttons = QHBoxLayout()
        buttons.addStretch(1)
        cancel = QPushButton("Cancel")
        cancel.clicked.connect(self.reject)
        self.save_btn = accent_button("Save meme")
        self.save_btn.clicked.connect(self._save)
        buttons.addWidget(cancel)
        buttons.addWidget(self.save_btn)
        form.addLayout(buttons)
        root.addLayout(form, 2)

        self.sx.valueChanged.connect(self._spin_changed)
        self.sy.valueChanged.connect(self._spin_changed)
        self.canvas.offset_changed.connect(self._canvas_moved)

        if preset:
            folder = Path(preset["_dir"])
            self.image.set_value(str(folder / preset["image"]))
            self.canvas.set_image(self.image.value(), preset.get("scale", 1.0))
            if preset.get("sound"):
                self.sound.set_value(str(folder / preset["sound"]))
            self._set_spins(preset.get("offset_x", 16), preset.get("offset_y", 16))
        else:
            self._set_spins(16, 16)

    @staticmethod
    def _label(text: str) -> QLabel:
        l = QLabel(text)
        l.setObjectName("CardTitle")
        return l

    def _set_spins(self, x: int, y: int) -> None:
        for sp, v in ((self.sx, x), (self.sy, y)):
            sp.blockSignals(True)
            sp.setValue(int(v))
            sp.blockSignals(False)
        self.canvas.set_offset(int(x), int(y))

    def _spin_changed(self) -> None:
        self.canvas.set_offset(self.sx.value(), self.sy.value())

    def _canvas_moved(self, x: int, y: int) -> None:
        for sp, v in ((self.sx, x), (self.sy, y)):
            sp.blockSignals(True)
            sp.setValue(v)
            sp.blockSignals(False)

    def _image_chosen(self, path: str) -> None:
        probe = Sprite(path)
        if not probe.valid():
            QMessageBox.warning(self, "Can't open image", "That file couldn't be read as an image.")
            self.image.set_value("")
            return
        size = probe.size()
        scale = min(1.0, MAX_DEFAULT_SIZE / max(1.0, size.width(), size.height()))
        self.canvas.set_image(path, scale)

    def _save(self) -> None:
        image = self.image.value()
        if not image or self.canvas.natural_size() is None:
            QMessageBox.information(self, "Choose an image", "Pick an image for your meme first.")
            return
        if self.preset:
            name = self.preset["name"]
        else:
            name, ok = QInputDialog.getText(self, "Name your meme", "Name", text=Path(image).stem[:40])
            if not ok:
                return
        pid = self.preset["id"] if self.preset else None
        saved = self.ctrl.presets.save(name, image, self.sound.value() or None, self.sx.value(),
                                       self.sy.value(), self.canvas.image_scale(), pid)
        effect_id = f"custom.{saved['id']}"
        if pid:   # the editor's choices replace earlier tweaks for these settings
            self.ctrl.settings.pop_effect_values(effect_id, ("offset_x", "offset_y", "scale", "click_sound"))
        self.saved_effect_id = effect_id
        self.accept()

    def done(self, r: int) -> None:
        self.canvas._sprite and self.canvas._sprite.stop()
        super().done(r)
