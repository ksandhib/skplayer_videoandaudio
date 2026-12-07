"""Always-on-top compact Mini Player bar."""

from __future__ import annotations

from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import (
    QHBoxLayout,
    QLabel,
    QPushButton,
    QToolButton,
    QVBoxLayout,
    QWidget,
)

from sk_player.media.playback_controller import format_time
from sk_player.ui.icons import draw_icon


class MiniPlayerWindow(QWidget):
    """Compact always-on-top mini player control bar."""

    play_pause_clicked = Signal()
    prev_clicked = Signal()
    next_clicked = Signal()
    restore_requested = Signal()

    def __init__(self, parent=None) -> None:
        super().__init__(parent, Qt.Window | Qt.WindowStaysOnTopHint)
        self.setWindowTitle("SK Player — Mini Player")
        self.setFixedSize(420, 86)

        root = QVBoxLayout(self)
        root.setContentsMargins(10, 8, 10, 8)
        root.setSpacing(6)

        top = QHBoxLayout()
        self.lbl_title = QLabel("No media loaded", self)
        self.lbl_title.setStyleSheet("font-weight: 600;")
        top.addWidget(self.lbl_title, 1)
        self.lbl_time = QLabel("00:00 / 00:00", self)
        top.addWidget(self.lbl_time)
        root.addLayout(top)

        row = QHBoxLayout()
        self.btn_prev = QToolButton(self)
        self.btn_prev.setIcon(draw_icon("prev", "#222222", 16))
        self.btn_prev.clicked.connect(self.prev_clicked)
        row.addWidget(self.btn_prev)

        self.btn_play = QToolButton(self)
        self.btn_play.setIcon(draw_icon("play", "#222222", 16))
        self.btn_play.clicked.connect(self.play_pause_clicked)
        row.addWidget(self.btn_play)

        self.btn_next = QToolButton(self)
        self.btn_next.setIcon(draw_icon("next", "#222222", 16))
        self.btn_next.clicked.connect(self.next_clicked)
        row.addWidget(self.btn_next)

        row.addStretch(1)
        self.btn_restore = QPushButton("Restore Full Player", self)
        self.btn_restore.clicked.connect(self.restore_requested)
        row.addWidget(self.btn_restore)
        root.addLayout(row)

    def set_state(self, title: str, playing: bool, position: float, duration: float) -> None:
        self.lbl_title.setText(title or "SK Player")
        self.btn_play.setIcon(draw_icon("pause" if playing else "play", "#222222", 16))
        self.lbl_time.setText(f"{format_time(position)} / {format_time(duration)}")

    def closeEvent(self, event) -> None:
        self.restore_requested.emit()
        event.accept()
