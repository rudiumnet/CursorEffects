@echo off
rem Builds dist\CursorEffects\CursorEffects.exe (no console window).
cd /d "%~dp0"
python -m pip install -r requirements.txt pyinstaller || exit /b 1
python tools\make_icon.py
python -m PyInstaller --noconfirm --windowed --collect-submodules cursor_effects --add-data "cursor_effects\builtin;cursor_effects\builtin" --name CursorEffects --icon cursor_effects.ico main.py || exit /b 1
echo.
echo Done: dist\CursorEffects\CursorEffects.exe
