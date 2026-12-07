"""Floating fullscreen HUD overlay shown near the bottom edge when mouse moves."""

from __future__ import annotations

from PySide6.QtCore import QTimer, Qt, Signal
from PySide6.QtWidgets import (
    QHBoxLayout,
    QLabel,
    QToolButton,
    QVBoxLayout,
    QWidget,
)

from sk_player.media.playback_controller import format_time
from sk_player.ui.icons import draw_icon
from sk_player.ui.widgets.control_bar import ClickableSeekSlider, VlcVolumeWidget


class FullscreenHUD(QWidget):
    """Auto-hiding floating fullscreen control overlay."""

    play_pause_clicked = Signal()
    stop_clicked = Signal()
    prev_clicked = Signal()
    next_clicked = Signal()
    exit_fullscreen_clicked = Signal()
    seek_requested = Signal(float)
    volume_changed = Signal(int)
    mute_toggled = Signal()

    def __init__(self, parent=None) -> None:
        super().__init__(parent)
        self.setObjectName("fullscreenHud")
        self.setFixedHeight(78)
        self.setStyleSheet(
            "QWidget#fullscreenHud {"
            "  background-color: rgba(242, 242, 242, 232);"
            "  border: 1px solid #B8B8B8;"
            "  border-radius: 6px;"
            "}"
        )
        self.hide()

        self._hide_timer = QTimer(self)
        self._hide_timer.setSingleShot(True)
        self._hide_timer.timeout.connect(self.hide)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(10, 6, 10, 6)
        layout.setSpacing(4)

        top = QHBoxLayout()
        self.lbl_title = QLabel("SK Player", self)
        self.lbl_title.setStyleSheet("font-weight: 600; color: #111111;")
        top.addWidget(self.lbl_title, 1)
        self.lbl_time = QLabel("--:-- / --:--", self)
        self.lbl_time.setStyleSheet("color: #333333;")
        top.addWidget(self.lbl_time)
        layout.addLayout(top)

        self.seek_slider = ClickableSeekSlider(self)
        self.seek_slider.seek_requested.connect(self.seek_requested)
        layout.addWidget(self.seek_slider)

        controls = QHBoxLayout()
        controls.setSpacing(4)

        self.btn_play = QToolButton(self)
        self.btn_play.setIcon(draw_icon("play", "#222222", 16))
        self.btn_play.clicked.connect(self.play_pause_clicked)
        controls.addWidget(self.btn_play)

        self.btn_prev = QToolButton(self)
        self.btn_prev.setIcon(draw_icon("prev", "#222222", 16))
        self.btn_prev.clicked.connect(self.prev_clicked)
        controls.addWidget(self.btn_prev)

        self.btn_stop = QToolButton(self)
        self.btn_stop.setIcon(draw_icon("stop", "#222222", 16))
        self.btn_stop.clicked.connect(self.stop_clicked)
        controls.addWidget(self.btn_stop)

        self.btn_next = QToolButton(self)
        self.btn_next.setIcon(draw_icon("next", "#222222", 16))
        self.btn_next.clicked.connect(self.next_clicked)
        controls.addWidget(self.btn_next)

        controls.addStretch(1)

        self.volume_widget = VlcVolumeWidget(self)
        self.volume_widget.volume_changed.connect(self.volume_changed)
        self.volume_widget.mute_toggled.connect(self.mute_toggled)
        controls.addWidget(self.volume_widget)

        self.btn_exit = QToolButton(self)
        self.btn_exit.setToolTip("Exit Fullscreen (Esc)")
        self.btn_exit.setIcon(draw_icon("fullscreen", "#222222", 16))
        self.btn_exit.clicked.connect(self.exit_fullscreen_clicked)
        controls.addWidget(self.btn_exit)

        layout.addLayout(controls)

    def reveal(self, auto_hide_ms: int = 2500) -> None:
        if self.parentWidget() is not None:
            pw = self.parentWidget().width()
            ph = self.parentWidget().height()
            hud_w = min(760, max(360, int(pw * 0.72)))
            self.setFixedWidth(hud_w)
            self.move((pw - hud_w) // 2, max(12, ph - self.height() - 18))
        self.show()
        self.raise_()
        self._hide_timer.start(max(800, int(auto_hide_ms)))

    def set_title(self, title: str) -> None:
        self.lbl_title.setText(title or "SK Player")

    def set_playing(self, playing: bool) -> None:
        self.btn_play.setIcon(draw_icon("pause" if playing else "play", "#222222", 16))

    def set_time(self, position: float, duration: float) -> None:
        self.seek_slider.set_duration(duration)
        self.seek_slider.set_position_seconds(position)
        if duration > 0:
            self.lbl_time.setText(f"{format_time(position)} / {format_time(duration)}")
        else:
            self.lbl_time.setText("--:-- / --:--")

    def set_volume(self, volume: int, muted: bool) -> None:
        self.volume_widget.set_volume(volume)
        self.volume_widget.set_muted(muted)
