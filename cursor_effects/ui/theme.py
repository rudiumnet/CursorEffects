"""Dark theme: palette constants and the application stylesheet."""
from __future__ import annotations

from pathlib import Path

BG = "#14151a"          # window
SIDEBAR = "#101116"
PANEL = "#1b1d25"
PANEL_HI = "#242734"
BORDER = "#2b2e3b"
TEXT = "#e8eaf0"
MUTED = "#8d93a6"
ACCENT = "#7c6cff"      # violet-blue
ACCENT_2 = "#4d8dff"
DANGER = "#ff6b7a"
GOOD = "#3ddc84"


def build_stylesheet(assets: Path) -> str:
    chevron = (assets / "ui" / "chevron_down.png").as_posix()
    return f"""
* {{ font-family: "Segoe UI Variable Text", "Segoe UI", "Inter", "Helvetica Neue", sans-serif; font-size: 13px; }}
QWidget {{ color: {TEXT}; }}
QMainWindow, QDialog, QMessageBox, QInputDialog {{ background: {BG}; }}
QToolTip {{ background: {PANEL_HI}; color: {TEXT}; border: 1px solid {BORDER}; padding: 6px 8px; border-radius: 6px; }}

#Sidebar {{ background: {SIDEBAR}; border-right: 1px solid {BORDER}; }}
#Page, #PageInner {{ background: transparent; }}
QScrollArea {{ background: transparent; border: none; }}
QScrollArea > QWidget > QWidget {{ background: transparent; }}

QLabel {{ background: transparent; }}
QLabel#Title {{ font-size: 22px; font-weight: 600; }}
QLabel#Subtitle, QLabel#Muted {{ color: {MUTED}; }}
QLabel#CardTitle {{ font-size: 14px; font-weight: 600; }}
QLabel#Section {{ font-size: 15px; font-weight: 600; padding-top: 6px; }}
QLabel#Brand {{ font-size: 16px; font-weight: 600; }}
QLabel#Badge {{ color: {MUTED}; background: {PANEL_HI}; border-radius: 8px; padding: 2px 8px; font-size: 11px; }}
QLabel#BadgeAccent {{ color: #fff; background: {ACCENT}; border-radius: 8px; padding: 2px 8px; font-size: 11px; }}

QFrame#Card, QFrame#Panel {{ background: {PANEL}; border: 1px solid {BORDER}; border-radius: 14px; }}
QFrame#Card QLabel, QFrame#Panel QLabel {{ background: transparent; border: none; }}
QFrame#EffectCard {{ background: {PANEL}; border: 1px solid {BORDER}; border-radius: 14px; }}
QFrame#EffectCard:hover {{ border: 1px solid #454a62; background: #1f212b; }}
QFrame#EffectCard[selected="true"] {{ border: 2px solid {ACCENT}; background: #1d1f2c; }}
QFrame#EffectCard QLabel {{ background: transparent; border: none; }}
QFrame#StatusCard {{ background: {PANEL}; border: 1px solid {BORDER}; border-radius: 12px; }}
QFrame#StatusCard QLabel {{ background: transparent; }}

QPushButton {{ background: {PANEL_HI}; border: 1px solid {BORDER}; border-radius: 9px; padding: 7px 14px; }}
QPushButton:hover {{ background: #2c3040; border-color: #3a3f55; }}
QPushButton:pressed {{ background: #20232f; }}
QPushButton:disabled {{ color: #5b6073; }}
QPushButton[accent="true"] {{ border: none; color: white; font-weight: 600;
    background: qlineargradient(x1:0, y1:0, x2:1, y2:1, stop:0 {ACCENT}, stop:1 {ACCENT_2}); }}
QPushButton[accent="true"]:hover {{ background: qlineargradient(x1:0, y1:0, x2:1, y2:1, stop:0 #9183ff, stop:1 #6aa0ff); }}
QPushButton[flat="true"] {{ background: transparent; border: none; color: {MUTED}; padding: 4px 8px; }}
QPushButton[flat="true"]:hover {{ color: {TEXT}; background: {PANEL_HI}; }}
QPushButton[danger="true"]:hover {{ color: {DANGER}; }}
QPushButton#NavButton {{ text-align: left; padding: 10px 14px; border: none; border-radius: 10px;
    background: transparent; color: {MUTED}; font-size: 14px; }}
QPushButton#NavButton:hover {{ background: #1a1c25; color: {TEXT}; }}
QPushButton#NavButton:checked {{ background: #232640; color: white; }}

QLineEdit, QSpinBox, QDoubleSpinBox, QComboBox {{ background: #12131a; border: 1px solid {BORDER};
    border-radius: 8px; padding: 6px 10px; selection-background-color: {ACCENT}; }}
QLineEdit:focus, QSpinBox:focus, QDoubleSpinBox:focus, QComboBox:focus {{ border: 1px solid {ACCENT}; }}
QLineEdit[hotkey="true"] {{ font-weight: 600; letter-spacing: 0.5px; }}
QComboBox::drop-down {{ border: none; width: 26px; }}
QComboBox::down-arrow {{ image: url("{chevron}"); width: 16px; height: 16px; }}
QComboBox QAbstractItemView {{ background: {PANEL_HI}; border: 1px solid {BORDER}; border-radius: 8px;
    padding: 4px; selection-background-color: {ACCENT}; outline: none; }}

QSlider::groove:horizontal {{ height: 4px; background: {BORDER}; border-radius: 2px; }}
QSlider::sub-page:horizontal {{ background: qlineargradient(x1:0, y1:0, x2:1, y2:0, stop:0 {ACCENT}, stop:1 {ACCENT_2}); border-radius: 2px; }}
QSlider::handle:horizontal {{ background: #ffffff; width: 14px; height: 14px; margin: -5px 0; border-radius: 7px; }}
QSlider::handle:horizontal:hover {{ background: #dfe4ff; }}

QScrollBar:vertical {{ background: transparent; width: 10px; margin: 2px; }}
QScrollBar::handle:vertical {{ background: #333749; border-radius: 4px; min-height: 30px; }}
QScrollBar::handle:vertical:hover {{ background: #454a62; }}
QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical {{ height: 0; }}
QScrollBar::add-page:vertical, QScrollBar::sub-page:vertical {{ background: transparent; }}
QScrollBar:horizontal {{ height: 0; }}

QMenu {{ background: {PANEL}; border: 1px solid {BORDER}; border-radius: 10px; padding: 6px; }}
QMenu::item {{ padding: 7px 26px 7px 14px; border-radius: 6px; }}
QMenu::item:selected {{ background: {ACCENT}; color: white; }}
QMenu::item:disabled {{ color: {MUTED}; }}
QMenu::separator {{ height: 1px; background: {BORDER}; margin: 6px 4px; }}
"""
