"""Thin ctypes layer over the Win32 calls the app needs.

Every function is a safe no-op on non-Windows platforms so the rest of the code
(and the offscreen test-suite) can import and run anywhere.
"""
from __future__ import annotations

import os
import sys

from .paths import cursor_flag_file

IS_WIN = sys.platform == "win32"

GWL_EXSTYLE = -20
WS_EX_LAYERED = 0x00080000
WS_EX_TRANSPARENT = 0x00000020
WS_EX_TOOLWINDOW = 0x00000080
WS_EX_NOACTIVATE = 0x08000000
SWP_NOSIZE, SWP_NOMOVE, SWP_NOACTIVATE = 0x0001, 0x0002, 0x0010
SWP_FRAMECHANGED, SWP_SHOWWINDOW = 0x0020, 0x0040

BTN_LEFT, BTN_RIGHT, BTN_MIDDLE = 1, 2, 4

if IS_WIN:
    import ctypes
    from ctypes import wintypes

    user32 = ctypes.WinDLL("user32", use_last_error=True)

    _get_long = getattr(user32, "GetWindowLongPtrW", None) or user32.GetWindowLongW
    _set_long = getattr(user32, "SetWindowLongPtrW", None) or user32.SetWindowLongW
    _get_long.argtypes = [wintypes.HWND, ctypes.c_int]
    _get_long.restype = ctypes.c_ssize_t
    _set_long.argtypes = [wintypes.HWND, ctypes.c_int, ctypes.c_ssize_t]
    _set_long.restype = ctypes.c_ssize_t
    user32.SetWindowPos.argtypes = [wintypes.HWND, wintypes.HWND, ctypes.c_int, ctypes.c_int,
                                    ctypes.c_int, ctypes.c_int, wintypes.UINT]
    user32.SetWindowPos.restype = wintypes.BOOL
    user32.GetAsyncKeyState.argtypes = [ctypes.c_int]
    user32.GetAsyncKeyState.restype = ctypes.c_short
    user32.GetSystemMetrics.argtypes = [ctypes.c_int]
    user32.CreateCursor.argtypes = [wintypes.HANDLE, ctypes.c_int, ctypes.c_int, ctypes.c_int,
                                    ctypes.c_int, ctypes.c_void_p, ctypes.c_void_p]
    user32.CreateCursor.restype = wintypes.HANDLE
    user32.SetSystemCursor.argtypes = [wintypes.HANDLE, wintypes.DWORD]
    user32.SetSystemCursor.restype = wintypes.BOOL
    user32.SystemParametersInfoW.argtypes = [wintypes.UINT, wintypes.UINT, ctypes.c_void_p, wintypes.UINT]
    user32.SystemParametersInfoW.restype = wintypes.BOOL


# ------------------------------------------------------------------ overlay windows
def make_overlay(hwnd: int) -> None:
    """Layered + click-through + never-activating + topmost + hidden from Alt-Tab."""
    if not IS_WIN or not hwnd:
        return
    ex = _get_long(hwnd, GWL_EXSTYLE)
    ex |= WS_EX_LAYERED | WS_EX_TRANSPARENT | WS_EX_NOACTIVATE | WS_EX_TOOLWINDOW
    _set_long(hwnd, GWL_EXSTYLE, ex)
    keep_topmost(hwnd, frame_changed=True)


def keep_topmost(hwnd: int, frame_changed: bool = False) -> None:
    if not IS_WIN or not hwnd:
        return
    flags = SWP_NOMOVE | SWP_NOSIZE | SWP_NOACTIVATE | SWP_SHOWWINDOW
    if frame_changed:
        flags |= SWP_FRAMECHANGED
    user32.SetWindowPos(hwnd, ctypes.c_void_p(-1), 0, 0, 0, 0, flags)   # HWND_TOPMOST


def mouse_buttons() -> int:
    """Bitmask of the *logical* buttons currently held (honours swapped buttons)."""
    if not IS_WIN:
        return 0
    swap = bool(user32.GetSystemMetrics(23))                              # SM_SWAPBUTTON
    phys_l = bool(user32.GetAsyncKeyState(0x01) & 0x8000)
    phys_r = bool(user32.GetAsyncKeyState(0x02) & 0x8000)
    mid = bool(user32.GetAsyncKeyState(0x04) & 0x8000)
    left, right = (phys_r, phys_l) if swap else (phys_l, phys_r)
    return (BTN_LEFT if left else 0) | (BTN_RIGHT if right else 0) | (BTN_MIDDLE if mid else 0)


# --------------------------------------------------------------------- main window
def set_dark_title_bar(hwnd: int, caption_rgb: tuple[int, int, int] = (20, 21, 26)) -> None:
    if not IS_WIN or not hwnd:
        return
    try:
        dwm = ctypes.WinDLL("dwmapi")
        one = ctypes.c_int(1)
        for attr in (20, 19):                                              # immersive dark mode
            if dwm.DwmSetWindowAttribute(wintypes.HWND(hwnd), attr, ctypes.byref(one), 4) == 0:
                break
        r, g, b = caption_rgb
        colour = ctypes.c_int(r | (g << 8) | (b << 16))                    # COLORREF, Windows 11
        dwm.DwmSetWindowAttribute(wintypes.HWND(hwnd), 35, ctypes.byref(colour), 4)
    except Exception:
        pass


def set_app_id(app_id: str = "CursorEffects.App") -> None:
    if IS_WIN:
        try:
            ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID(app_id)
        except Exception:
            pass


# ----------------------------------------------------------------- system cursor
_SYSTEM_CURSOR_IDS = (32512, 32513, 32514, 32515, 32516, 32631, 32640, 32642, 32643, 32644,
                      32645, 32646, 32648, 32649, 32650, 32651)
_hidden = False


def hide_system_cursor() -> None:
    """Replace every system cursor with a fully transparent one (used by cursor replacements)."""
    global _hidden
    if not IS_WIN or _hidden:
        return
    and_mask = (ctypes.c_ubyte * 128)(*([0xFF] * 128))      # AND=1, XOR=0  ->  transparent
    xor_mask = (ctypes.c_ubyte * 128)()
    try:
        cursor_flag_file().write_text("1")
    except OSError:
        pass
    for cid in _SYSTEM_CURSOR_IDS:
        handle = user32.CreateCursor(None, 0, 0, 32, 32, and_mask, xor_mask)
        if handle:
            user32.SetSystemCursor(handle, cid)            # the system takes ownership of the handle
    _hidden = True


def cursor_hidden() -> bool:
    return _hidden


def restore_system_cursor() -> None:
    global _hidden
    if IS_WIN:
        user32.SystemParametersInfoW(0x0057, 0, None, 0)    # SPI_SETCURSORS
    _hidden = False
    try:
        cursor_flag_file().unlink()
    except OSError:
        pass


def recover_cursor_after_crash() -> None:
    """If a previous run died while the cursor was hidden, bring it back."""
    if cursor_flag_file().exists():
        restore_system_cursor()


# ------------------------------------------------------------------ run at startup
_RUN_KEY = r"Software\Microsoft\Windows\CurrentVersion\Run"
_RUN_NAME = "CursorEffects"


def startup_command() -> str:
    if getattr(sys, "frozen", False):
        return f'"{sys.executable}" --minimized'
    exe = sys.executable
    pyw = os.path.join(os.path.dirname(exe), "pythonw.exe")
    if os.path.isfile(pyw):
        exe = pyw
    main = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..", "main.py"))
    return f'"{exe}" "{main}" --minimized'


def set_autostart(enabled: bool) -> bool:
    if not IS_WIN:
        return False
    import winreg
    try:
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, _RUN_KEY, 0, winreg.KEY_SET_VALUE) as key:
            if enabled:
                winreg.SetValueEx(key, _RUN_NAME, 0, winreg.REG_SZ, startup_command())
            else:
                try:
                    winreg.DeleteValue(key, _RUN_NAME)
                except FileNotFoundError:
                    pass
        return True
    except OSError:
        return False


def is_autostart() -> bool:
    if not IS_WIN:
        return False
    import winreg
    try:
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, _RUN_KEY) as key:
            winreg.QueryValueEx(key, _RUN_NAME)
            return True
    except OSError:
        return False
