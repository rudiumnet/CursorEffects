"""Shared page scaffolding and the gallery-card plumbing used by the Effects and Meme pages."""
from __future__ import annotations

from PySide6.QtCore import QSize, QTimer, Qt
from PySide6.QtWidgets import QHBoxLayout, QLabel, QScrollArea, QVBoxLayout, QWidget

from .previews import render_preview
from .widgets import CardGrid, EffectCard


class ScrollPage(QWidget):
    def __init__(self, title: str, subtitle: str = ""):
        super().__init__()
        self.setObjectName("Page")
        outer = QVBoxLayout(self)
        outer.setContentsMargins(34, 28, 20, 0)
        outer.setSpacing(4)
        head = QHBoxLayout()
        col = QVBoxLayout()
        col.setSpacing(2)
        t = QLabel(title)
        t.setObjectName("Title")
        col.addWidget(t)
        if subtitle:
            s = QLabel(subtitle)
            s.setObjectName("Subtitle")
            s.setWordWrap(True)
            col.addWidget(s)
        head.addLayout(col, 1)
        self.header_right = QHBoxLayout()
        head.addLayout(self.header_right)
        outer.addLayout(head)
        outer.addSpacing(10)
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        inner = QWidget()
        inner.setObjectName("PageInner")
        self.body = QVBoxLayout(inner)
        self.body.setContentsMargins(0, 4, 14, 28)
        self.body.setSpacing(14)
        scroll.setWidget(inner)
        outer.addWidget(scroll, 1)


def section_label(text: str) -> QLabel:
    l = QLabel(text)
    l.setObjectName("Section")
    return l


BADGES = {"standard": "Standard", "stage": "Stage", "replacement": "Replacement",
          "companion": "Companion", "scene": "Scene"}


class CardPage(ScrollPage):
    """A page showing grids of effect cards with live selection + thumbnail refresh."""

    def __init__(self, ctrl, title: str, subtitle: str = ""):
        super().__init__(title, subtitle)
        self.ctrl = ctrl
        self._cards: dict[str, EffectCard] = {}
        self._stale: set[str] = set()
        self._timer = QTimer(self)
        self._timer.setSingleShot(True)
        self._timer.setInterval(220)
        self._timer.timeout.connect(self._refresh_stale)
        ctrl.selection_changed.connect(lambda _id: self._sync_selection())
        ctrl.values_changed.connect(self._on_values_changed)

    def make_card(self, info, editable: bool = False) -> EffectCard:
        badge = BADGES.get(info.meme_type or info.category, info.category.title())
        card = EffectCard(info, self.thumbnail(info), badge, editable)
        card.clicked.connect(self.ctrl.select_effect)
        card.activated.connect(self._activate)
        self._cards[info.id] = card
        return card

    def thumbnail(self, info):
        dpr = self.devicePixelRatioF()
        return render_preview(info, self.ctrl.effect_values(info.id), self.ctrl.ctx, QSize(288, 162), dpr)

    def _activate(self, effect_id: str) -> None:
        self.ctrl.select_effect(effect_id)
        self.ctrl.set_active(True)

    def _sync_selection(self) -> None:
        sel = self.ctrl.current_info().id
        for i, c in self._cards.items():
            c.set_selected(i == sel)

    def _on_values_changed(self, effect_id: str) -> None:
        if effect_id in self._cards:
            self._stale.add(effect_id)
            self._timer.start()

    def _refresh_stale(self) -> None:
        for i in list(self._stale):
            card = self._cards.get(i)
            if card is not None:
                card.set_pixmap(self.thumbnail(card.info))
        self._stale.clear()

    def grid(self, infos, editable: bool = False) -> CardGrid:
        g = CardGrid()
        g.set_cards([self.make_card(i, editable) for i in infos])
        return g
