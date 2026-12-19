"""Writes cursor_effects.ico (used by build.bat). Run:  python tools/make_icon.py"""
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
from PySide6.QtGui import QGuiApplication

app = QGuiApplication([])
from cursor_effects.core.art import draw_app_icon

out = os.path.join(os.path.dirname(__file__), "..", "cursor_effects.ico")
ok = draw_app_icon(256).toImage().save(out)
print("icon written" if ok else "icon failed", out)
