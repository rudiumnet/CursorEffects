from __future__ import annotations

from .page_base import CardPage, section_label


class EffectsPage(CardPage):
    def __init__(self, ctrl):
        super().__init__(ctrl, "Effects", "Choose an effect. Double-click a card to turn it on.")
        self.body.addWidget(section_label("Cursor effects"))
        self.body.addWidget(self.grid(ctrl.registry.where(categories=("standard",))))
        self.body.addWidget(section_label("Stage lighting"))
        self.body.addWidget(self.grid(ctrl.registry.where(categories=("stage",))))
        self.body.addStretch(1)
        self._sync_selection()
