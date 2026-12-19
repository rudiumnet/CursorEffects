# Cursor Effects

Customizable cursor effects, screen spotlights, theatrical stage lighting and animated meme
pointers for Windows 10 / 11. Python + PySide6 (Qt 6) - one dependency.

## Run

```
pip install -r requirements.txt
python main.py            # or double-click run.bat
python main.py --minimized
```

Default shortcut: **Ctrl + Alt + L** toggles the selected effect. The tray icon lets you
turn effects on/off and switch effects without opening the window (left-click toggles).

Build an .exe: `build.bat` (uses PyInstaller).

## What's inside

| Section      | Contents |
|--------------|----------|
| Effects      | Spotlight, Ring, Crosshair, Target, Stage Spotlight - with live thumbnails |
| Customize    | Controls generated automatically from the selected effect's parameters |
| Meme Gallery | Built-in memes (The Council, Neon Arrow, Pointing Glove, Ghost Buddy, Kris, Pointing Guy, Spinning Coin) and your own |
| General      | Shortcut, startup, monitors, frame rate, volume, cursor recovery |

### Meme pointers
* **Replacement** - hides the system pointer and draws your image at the hotspot.
* **Companion** - follows the cursor without replacing it.
* Images: PNG, GIF, WebP (animation and alpha supported). Sounds: WAV, MP3, OGG.
* Sound events: activation, mouse click, deactivation, optional movement - each with its own volume.
* **Custom meme editor**: image, sound, X/Y offset. The offset is measured from the cursor
  hotspot to the image's top-left corner (+X right, +Y down). Presets are copied to
  `%APPDATA%\CursorEffects\presets\<id>\` so they survive moving the original files.

### The Council
A built-in scene based on the "Creation of Adam" pointing meme. The screen darkens, nine characters
fly in from different edges, a choir swells (`holy.wav`), a chime marks the moment they all point at
the cursor, and the composition holds until you switch the effect off (then an optional exit animation).
Everything about the scene is in `COUNCIL_CHARACTERS` in `cursor_effects/effects/council.py`: each
character has its own image, entry edge, final position relative to the cursor, size, timing, arrival
sound and aiming mode. The list is ordered back to front. To use your own artwork, replace the PNGs in
`%APPDATA%\CursorEffects\assets\council\` (same file names) or edit the list.

## Architecture

```
cursor_effects/
  core/        framework: effect contract + registry, overlay windows, audio, hotkeys,
               Win32 helpers, settings, presets, procedural assets
  effects/     one module per effect; auto-discovered
  ui/          windows, pages, widgets, theme (never touches rendering)
  app.py       AppController (the only object the UI talks to) + entry point
```

* **Effects never touch the UI and the UI never touches painting.** An effect declares
  `params` and implements `advance()` / `paint()`. The Customize page, gallery thumbnails,
  tray menu and persistence all come from that declaration.
* **Add an effect:** create `cursor_effects/effects/my_effect.py` with an `Effect` subclass and
  `def register(registry, ctx): registry.register_class(MyEffect)`. Nothing else changes.
* **Built-ins vs presets:** built-in effects live in code/assets; custom memes live in
  `%APPDATA%\CursorEffects\presets` and are registered at runtime as `custom.<id>`.
  User tweaks are stored separately in `settings.json`.

### Overlay behaviour
* One layered, topmost, click-through (`WS_EX_TRANSPARENT`), non-activating, tool-window overlay per monitor.
  Mouse clicks and keyboard input pass straight through; the overlay never takes focus.
* Painting is incremental: each effect reports the desktop rectangles that changed and only
  those are redrawn, so large/multi-monitor setups stay cheap. With no effect active there are
  no windows and no timers.
* DPI: per-monitor aware; all geometry is in logical pixels, fractional scaling is passed through.
* Topmost order is re-asserted every 1.5 s so the overlay stays above other topmost windows.
* **Exclusive fullscreen** games cannot be overlaid by any normal window - use borderless/windowed fullscreen.
* Cursor replacements make the system cursors transparent (`SetSystemCursor`) and restore them on
  exit, on crash recovery at next launch, via the tray ("Restore system cursor"), or in General.

Data folder: `%APPDATA%\CursorEffects` (settings.json, presets/, assets/).
