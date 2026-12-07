"""Official SK Player logo widget backed by assets/branding artwork."""

from __future__ import annotations

from PySide6.QtCore import Qt
from PySide6.QtWidgets import QLabel

from sk_player.core.branding import load_logo_pixmap, load_mark_pixmap


class SKLogoWidget(QLabel):
    """Displays the official transparent SK Player emblem or full wordmark logo."""

    def __init__(self, size: int = 128, mark_only: bool = True, parent=None) -> None:
        super().__init__(parent)
        self._size = max(16, int(size))
        self._mark_only = bool(mark_only)
        self.setAlignment(Qt.AlignCenter)
        self.setAttribute(Qt.WA_TransparentForMouseEvents, True)
        self._refresh()

    def set_logo_size(self, size: int) -> None:
        self._size = max(16, int(size))
        self._refresh()

    def _refresh(self) -> None:
        dpr = float(self.devicePixelRatioF() or 1.0)
        if self._mark_only:
            pix = load_mark_pixmap(self._size, dpr=dpr)
        else:
            pix = load_logo_pixmap(self._size, max_width=self._size * 2, dpr=dpr)
        if not pix.isNull():
            self.setPixmap(pix)
        else:
            self.setText("SK Player")
