"""Static and animated (GIF / WebP) images behind one small interface."""
from __future__ import annotations

from PySide6.QtCore import QObject, QSizeF, Signal
from PySide6.QtGui import QMovie, QPixmap


class Sprite(QObject):
    frame_changed = Signal()

    def __init__(self, path: str, parent=None):
        super().__init__(parent)
        self.path = path
        self._movie: QMovie | None = None
        self._pixmap = QPixmap()
        ext = path.lower().rsplit(".", 1)[-1] if "." in path else ""
        if ext in ("gif", "webp"):
            movie = QMovie(path)
            if movie.isValid() and movie.frameCount() != 1:
                movie.setCacheMode(QMovie.CacheMode.CacheAll)
                movie.jumpToFrame(0)
                self._movie = movie
                self._pixmap = movie.currentPixmap()
                movie.frameChanged.connect(self._on_frame)
        if self._movie is None:
            self._pixmap = QPixmap(path)

    @property
    def animated(self) -> bool:
        return self._movie is not None

    def valid(self) -> bool:
        return not self._pixmap.isNull()

    def _on_frame(self, _n: int) -> None:
        self._pixmap = self._movie.currentPixmap()
        self.frame_changed.emit()

    def start(self) -> None:
        if self._movie is not None:
            self._movie.start()

    def stop(self) -> None:
        if self._movie is not None:
            self._movie.stop()

    def pixmap(self) -> QPixmap:
        return self._pixmap

    def size(self) -> QSizeF:
        return QSizeF(self._pixmap.width() / max(1.0, self._pixmap.devicePixelRatio()),
                      self._pixmap.height() / max(1.0, self._pixmap.devicePixelRatio()))
