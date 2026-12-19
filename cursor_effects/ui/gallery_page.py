from __future__ import annotations

from PySide6.QtWidgets import QInputDialog, QLabel, QMessageBox, QVBoxLayout, QWidget

from .meme_editor import MemeEditorDialog
from .page_base import CardPage, section_label
from .widgets import Card, accent_button


class MemeGalleryPage(CardPage):
    def __init__(self, ctrl):
        super().__init__(ctrl, "Meme Gallery",
                         "Cursor replacements swap your pointer. Companions follow it. Scenes take over the screen.")
        new = accent_button("＋  New meme")
        new.clicked.connect(lambda: self.open_editor())
        self.header_right.addWidget(new)
        self.host = QVBoxLayout()
        self.host.setSpacing(14)
        holder = QWidget()
        holder.setLayout(self.host)
        self.body.addWidget(holder)
        self.body.addStretch(1)
        ctrl.library_changed.connect(self.rebuild)
        self.rebuild()

    def rebuild(self) -> None:
        self._cards.clear()
        while self.host.count():
            w = self.host.takeAt(0).widget()
            if w:
                w.deleteLater()
        c = self.ctrl
        self.host.addWidget(section_label("Built-in"))
        self.host.addWidget(self.grid(c.registry.where(categories=("meme",), builtin=True)))
        self.host.addWidget(section_label("My memes"))
        custom = c.registry.where(categories=("meme",), builtin=False)
        if custom:
            g = self.grid(custom, editable=True)
            for card in g.cards():
                card.edit_requested.connect(self._edit)
                card.rename_requested.connect(self._rename)
                card.delete_requested.connect(self._delete)
            self.host.addWidget(g)
        else:
            empty = Card()
            msg = QLabel("Nothing here yet. Pick an image (PNG, GIF or WebP), optionally a sound, and "
                         "place it next to your cursor.")
            msg.setObjectName("Muted")
            msg.setWordWrap(True)
            empty.body.addWidget(msg)
            b = accent_button("Create your first meme")
            b.setFixedWidth(200)
            b.clicked.connect(lambda: self.open_editor())
            empty.body.addWidget(b)
            self.host.addWidget(empty)
        self._sync_selection()

    def open_editor(self, preset: dict | None = None) -> None:
        dlg = MemeEditorDialog(self.ctrl, preset, self.window())
        if dlg.exec() and dlg.saved_effect_id:
            self.ctrl.select_effect(dlg.saved_effect_id)

    def _preset(self, effect_id: str):
        info = self.ctrl.registry.get(effect_id)
        return self.ctrl.presets.get(info.preset_id) if info and info.preset_id else None

    def _edit(self, effect_id: str) -> None:
        p = self._preset(effect_id)
        if p:
            self.open_editor(p)

    def _rename(self, effect_id: str) -> None:
        p = self._preset(effect_id)
        if not p:
            return
        name, ok = QInputDialog.getText(self.window(), "Rename meme", "Name", text=p["name"])
        if ok and name.strip():
            self.ctrl.presets.rename(p["id"], name)

    def _delete(self, effect_id: str) -> None:
        info = self.ctrl.registry.get(effect_id)
        if info is None:
            return
        r = QMessageBox.question(self.window(), "Delete meme", f"Delete “{info.name}”? This can't be undone.")
        if r == QMessageBox.StandardButton.Yes:
            self.ctrl.delete_preset(effect_id)
