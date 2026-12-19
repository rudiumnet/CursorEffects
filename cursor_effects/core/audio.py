"""Audio playback.

WAV files use QSoundEffect (lowest latency, can overlap through a small pool).
MP3 / OGG use a pool of QMediaPlayer instances. A WAV that QSoundEffect cannot
decode (e.g. ADPCM) automatically falls back to the media player.
"""
from __future__ import annotations

from pathlib import Path

from PySide6.QtCore import QObject, QUrl
from PySide6.QtMultimedia import QAudioOutput, QMediaPlayer, QSoundEffect


class AudioManager(QObject):
    def __init__(self, settings):
        super().__init__()
        self.settings = settings
        self._wav: dict[str, list[QSoundEffect]] = {}
        self._bad_wav: set[str] = set()
        self._media: list[tuple[QMediaPlayer, QAudioOutput]] = []

    def master(self) -> float:
        if self.settings.get("muted"):
            return 0.0
        return max(0.0, min(1.0, float(self.settings.get("master_volume"))))

    def play(self, path: str, volume: float = 1.0) -> None:
        if not path or not Path(path).is_file():
            return
        vol = max(0.0, min(1.0, volume)) * self.master()
        if vol <= 0.0:
            return
        if Path(path).suffix.lower() == ".wav" and path not in self._bad_wav:
            self._play_wav(path, vol)
        else:
            self._play_media(path, vol)

    def preload(self, path: str) -> None:
        if Path(path).suffix.lower() == ".wav" and path not in self._bad_wav:
            self._wav_effect(path, create_only=True)

    def stop_all(self) -> None:
        for pool in self._wav.values():
            for fx in pool:
                fx.stop()
        for player, _ in self._media:
            player.stop()

    # ------------------------------------------------------------------ WAV
    def _wav_effect(self, path: str, create_only: bool = False):
        pool = self._wav.setdefault(path, [])
        if not create_only:
            for fx in pool:
                if not fx.isPlaying():
                    return fx
        if len(pool) < 4 or create_only and not pool:
            fx = QSoundEffect(self)
            fx.setSource(QUrl.fromLocalFile(path))
            fx.statusChanged.connect(lambda p=path, f=fx: self._wav_status(p, f))
            pool.append(fx)
            return fx
        if create_only:
            return pool[0]
        fx = pool[0]
        fx.stop()
        return fx

    def _wav_status(self, path: str, fx: QSoundEffect) -> None:
        if fx.status() == QSoundEffect.Status.Error:
            self._bad_wav.add(path)
            self._wav.pop(path, None)

    def _play_wav(self, path: str, vol: float) -> None:
        fx = self._wav_effect(path)
        fx.setVolume(vol)
        fx.play()

    # ---------------------------------------------------------------- media
    def _play_media(self, path: str, vol: float) -> None:
        slot = next((s for s in self._media
                     if s[0].playbackState() != QMediaPlayer.PlaybackState.PlayingState), None)
        if slot is None:
            if len(self._media) < 6:
                player = QMediaPlayer(self)
                out = QAudioOutput(self)
                player.setAudioOutput(out)
                slot = (player, out)
                self._media.append(slot)
            else:
                slot = self._media[0]
        player, out = slot
        out.setVolume(vol)
        player.setSource(QUrl.fromLocalFile(path))
        player.play()
