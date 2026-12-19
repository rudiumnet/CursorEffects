"""Global keyboard shortcuts via RegisterHotKey.

A dedicated thread owns the hotkeys and runs its own message loop, so shortcuts keep
working regardless of what the Qt UI is doing. Hotkeys are plain strings such as
"Ctrl+Alt+L", which is also what is stored in settings.
"""
from __future__ import annotations

import queue
import sys
import threading

from PySide6.QtCore import QObject, Signal

IS_WIN = sys.platform == "win32"

MOD_ALT, MOD_CONTROL, MOD_SHIFT, MOD_WIN, MOD_NOREPEAT = 0x1, 0x2, 0x4, 0x8, 0x4000
_MOD_NAMES = {"Ctrl": MOD_CONTROL, "Alt": MOD_ALT, "Shift": MOD_SHIFT, "Win": MOD_WIN}
MOD_ORDER = ("Ctrl", "Alt", "Shift", "Win")

_NAMED_KEYS = {
    "Space": 0x20, "Enter": 0x0D, "Tab": 0x09, "Esc": 0x1B, "Backspace": 0x08,
    "Left": 0x25, "Up": 0x26, "Right": 0x27, "Down": 0x28,
    "Insert": 0x2D, "Delete": 0x2E, "Home": 0x24, "End": 0x23, "PageUp": 0x21, "PageDown": 0x22,
    ";": 0xBA, "=": 0xBB, ",": 0xBC, "-": 0xBD, ".": 0xBE, "/": 0xBF, "`": 0xC0,
    "[": 0xDB, "\\": 0xDC, "]": 0xDD, "'": 0xDE,
}
_VK_TO_NAME = {v: k for k, v in _NAMED_KEYS.items()}
MODIFIER_VKS = {0x10, 0x11, 0x12, 0x5B, 0x5C, 0xA0, 0xA1, 0xA2, 0xA3, 0xA4, 0xA5}


def vk_to_name(vk: int) -> str | None:
    if 0x41 <= vk <= 0x5A or 0x30 <= vk <= 0x39:
        return chr(vk)
    if 0x70 <= vk <= 0x87:
        return f"F{vk - 0x6F}"
    return _VK_TO_NAME.get(vk)


def name_to_vk(name: str) -> int | None:
    if len(name) == 1 and (name.isalnum() and name.isascii()):
        return ord(name.upper())
    if name.upper().startswith("F") and name[1:].isdigit() and 1 <= int(name[1:]) <= 24:
        return 0x6F + int(name[1:])
    return _NAMED_KEYS.get(name)


def format_hotkey(mods: list[str], vk: int) -> str | None:
    key = vk_to_name(vk)
    if key is None:
        return None
    ordered = [m for m in MOD_ORDER if m in mods]
    return "+".join(ordered + [key])


def parse_hotkey(spec: str) -> tuple[int, int] | None:
    """'Ctrl+Alt+L' -> (modifier flags, virtual-key code); None if invalid."""
    if not spec:
        return None
    parts = [p.strip() for p in spec.split("+") if p.strip()]
    if spec.strip().endswith("++"):
        parts.append("+")
    if not parts:
        return None
    mods = 0
    for m in parts[:-1]:
        if m not in _MOD_NAMES:
            return None
        mods |= _MOD_NAMES[m]
    vk = name_to_vk(parts[-1])
    if vk is None:
        return None
    is_fkey = 0x70 <= vk <= 0x87
    if mods == 0 and not is_fkey:
        return None                      # a bare letter would hijack normal typing
    return mods, vk


if IS_WIN:
    import ctypes
    from ctypes import wintypes

    _user32 = ctypes.WinDLL("user32", use_last_error=True)
    _kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
    _user32.RegisterHotKey.argtypes = [wintypes.HWND, ctypes.c_int, wintypes.UINT, wintypes.UINT]
    _user32.RegisterHotKey.restype = wintypes.BOOL
    _user32.UnregisterHotKey.argtypes = [wintypes.HWND, ctypes.c_int]
    _user32.GetMessageW.argtypes = [ctypes.POINTER(wintypes.MSG), wintypes.HWND, wintypes.UINT, wintypes.UINT]
    _user32.GetMessageW.restype = ctypes.c_int
    _user32.PeekMessageW.argtypes = [ctypes.POINTER(wintypes.MSG), wintypes.HWND, wintypes.UINT,
                                     wintypes.UINT, wintypes.UINT]
    _user32.PostThreadMessageW.argtypes = [wintypes.DWORD, wintypes.UINT, wintypes.WPARAM, wintypes.LPARAM]
    _kernel32.GetCurrentThreadId.restype = wintypes.DWORD
    WM_HOTKEY, WM_QUIT, WM_USER, WM_WAKE = 0x0312, 0x0012, 0x0400, 0x8001

    class _Worker(threading.Thread):
        def __init__(self, on_hotkey):
            super().__init__(daemon=True, name="hotkeys")
            self._on_hotkey = on_hotkey
            self._ready = threading.Event()
            self._jobs: queue.Queue = queue.Queue()
            self._tid = 0
            self._registered: set[int] = set()

        def run(self):
            msg = wintypes.MSG()
            _user32.PeekMessageW(ctypes.byref(msg), None, WM_USER, WM_USER, 0)   # create the queue
            self._tid = _kernel32.GetCurrentThreadId()
            self._ready.set()
            while _user32.GetMessageW(ctypes.byref(msg), None, 0, 0) > 0:
                if msg.message == WM_HOTKEY:
                    self._on_hotkey(int(msg.wParam))
                elif msg.message == WM_WAKE:
                    self._drain()
            for hid in list(self._registered):
                _user32.UnregisterHotKey(None, hid)

        def _drain(self):
            while True:
                try:
                    fn, done, out = self._jobs.get_nowait()
                except queue.Empty:
                    return
                try:
                    out.append(fn())
                except Exception:
                    out.append(False)
                done.set()

        def call(self, fn, timeout: float = 2.0):
            if not self._ready.wait(timeout):
                return False
            done, out = threading.Event(), []
            self._jobs.put((fn, done, out))
            _user32.PostThreadMessageW(self._tid, WM_WAKE, 0, 0)
            done.wait(timeout)
            return out[0] if out else False

        def register(self, hid: int, mods: int, vk: int) -> bool:
            if hid in self._registered:
                _user32.UnregisterHotKey(None, hid)
                self._registered.discard(hid)
            if _user32.RegisterHotKey(None, hid, mods | MOD_NOREPEAT, vk):
                self._registered.add(hid)
                return True
            return False

        def unregister(self, hid: int) -> bool:
            if hid in self._registered:
                _user32.UnregisterHotKey(None, hid)
                self._registered.discard(hid)
            return True

        def stop(self):
            if self._tid:
                _user32.PostThreadMessageW(self._tid, WM_QUIT, 0, 0)


class HotkeyManager(QObject):
    triggered = Signal(str)             # action name

    def __init__(self):
        super().__init__()
        self._ids: dict[str, int] = {}
        self._worker = None
        if IS_WIN:
            self._worker = _Worker(self._on_id)
            self._worker.start()

    def _on_id(self, hid: int) -> None:
        for action, i in self._ids.items():
            if i == hid:
                self.triggered.emit(action)
                return

    def register(self, action: str, spec: str) -> bool:
        """Bind `spec` to `action`. Returns False if invalid or already taken by another app."""
        parsed = parse_hotkey(spec)
        if parsed is None:
            return False
        if not IS_WIN or self._worker is None:
            return True
        hid = self._ids.setdefault(action, len(self._ids) + 1)
        mods, vk = parsed
        return bool(self._worker.call(lambda: self._worker.register(hid, mods, vk)))

    def unregister(self, action: str) -> None:
        hid = self._ids.get(action)
        if hid and self._worker is not None:
            self._worker.call(lambda: self._worker.unregister(hid))

    def shutdown(self) -> None:
        if self._worker is not None:
            self._worker.stop()
