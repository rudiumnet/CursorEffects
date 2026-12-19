"""Tiny procedural sound generator so the built-in effects ship with real audio and no
binary assets. Output is 16-bit mono PCM WAV."""
from __future__ import annotations

import math
import random
import struct
import wave
from pathlib import Path

SR = 44100


def _write(path: Path, samples: list[float], peak: float = 0.85) -> None:
    m = max(1e-9, max(abs(s) for s in samples))
    k = peak / m if m > peak else 1.0
    data = b"".join(struct.pack("<h", int(max(-1.0, min(1.0, s * k)) * 32767)) for s in samples)
    with wave.open(str(path), "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(SR)
        w.writeframes(data)


def _pop(freq: float) -> list[float]:
    n, phase, out = int(0.16 * SR), 0.0, []
    for i in range(n):
        t = i / SR
        f = freq * (1.0 + 0.7 * math.exp(-t * 38))
        phase += 2 * math.pi * f / SR
        out.append(math.sin(phase) * math.exp(-t * 24) * 0.9)
    return out


def _whoosh(reverse: bool = False) -> list[float]:
    rnd = random.Random(7)
    n, y, out = int(0.55 * SR), 0.0, []
    for i in range(n):
        t = i / n
        a = 0.04 + 0.5 * math.sin(math.pi * t)
        y += (rnd.uniform(-1, 1) - y) * a
        out.append(y * math.sin(math.pi * t) ** 1.4 * 1.6)
    return out[::-1] if reverse else out


def _boom() -> list[float]:
    rnd = random.Random(3)
    n, phase, out = int(0.95 * SR), 0.0, []
    for i in range(n):
        t = i / SR
        f = 38 + 70 * math.exp(-t * 2.4)
        phase += 2 * math.pi * f / SR
        s = math.sin(phase) * math.exp(-t * 3.0) + rnd.uniform(-1, 1) * math.exp(-t * 35) * 0.45
        out.append(math.tanh(2.2 * s))
    return out


def _coin() -> list[float]:
    out = []
    for f, dur, start in ((988.0, 0.07, 0.0), (1319.0, 0.38, 0.07)):
        n = int(dur * SR)
        for i in range(n):
            t = i / SR
            env = math.exp(-t * (6 if start else 40))
            out.append((math.sin(2 * math.pi * f * t) + 0.35 * math.sin(4 * math.pi * f * t)) * env * 0.6)
    return out


def _chime() -> list[float]:
    n, out = int(0.9 * SR), []
    for i in range(n):
        t = i / SR
        s = (math.sin(2 * math.pi * 880 * t) * math.exp(-t * 5)
             + 0.5 * math.sin(2 * math.pi * 880 * 2.76 * t) * math.exp(-t * 9)
             + 0.25 * math.sin(2 * math.pi * 880 * 5.4 * t) * math.exp(-t * 16))
        out.append(s * 0.6)
    return out


def _tick() -> list[float]:
    n = int(0.045 * SR)
    return [math.sin(2 * math.pi * 1500 * i / SR) * math.exp(-i / SR * 120) for i in range(n)]


POP_NOTES = (523.25, 587.33, 659.25, 783.99, 880.0, 987.77)       # C major scale


def write_all(folder: Path) -> None:
    folder.mkdir(parents=True, exist_ok=True)
    jobs = {"whoosh.wav": lambda: _whoosh(False), "whoosh_out.wav": lambda: _whoosh(True),
            "boom.wav": _boom, "coin.wav": _coin, "chime.wav": _chime, "tick.wav": _tick}
    for i, f in enumerate(POP_NOTES, 1):
        jobs[f"pop_{i}.wav"] = lambda f=f: _pop(f)
    for name, gen in jobs.items():
        target = folder / name
        if not target.exists():
            _write(target, gen())
