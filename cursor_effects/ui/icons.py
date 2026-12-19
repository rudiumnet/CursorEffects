from __future__ import annotations

from PySide6.QtGui import QIcon

from ..core.art import draw_app_icon


def app_icon(active: bool = False) -> QIcon:
    icon = QIcon()
    for size in (16, 24, 32, 48, 64, 128, 256):
        icon.addPixmap(draw_app_icon(size, active))
    return icon
