"""VLC-style bottom control bar with full-width seek slider and 0%-400% wedge volume meter."""

from __future__ import annotations

from PySide6.QtCore import QPointF, QRectF, Qt, Signal
from PySide6.QtGui import QColor, QLinearGradient, QPainter, QPainterPath, QPen
from PySide6.QtWidgets import (
    QHBoxLayout,
    QLabel,
    QSlider,
    QToolButton,
    QVBoxLayout,
    QWidget,
)

from sk_player.media.playback_controller import format_time
from sk_player.ui.icons import draw_icon


class ClickableSeekSlider(QSlider):
    """Seek bar allowing instant click-to-seek and drag-to-scrub."""

    seek_requested = Signal(float)

    def __init__(self, parent=None) -> None:
        super().__init__(Qt.Horizontal, parent)
        self.setObjectName("vlcSeekSlider")
        self.setRange(0, 10000)
        self.setSingleStep(50)
        self.setPageStep(250)
        self.setCursor(Qt.PointingHandCursor)
        self._dragging = False
        self._duration = 0.0

    def set_duration(self, duration: float) -> None:
        self._duration = max(0.0, float(duration))

    def set_position_seconds(self, pos: float) -> None:
        if self._dragging or self._duration <= 0:
            return
        ratio = max(0.0, min(1.0, float(pos) / self._duration))
        self.blockSignals(True)
        self.setValue(int(ratio * self.maximum()))
        self.blockSignals(False)

    def _ratio_for_x(self, x: float) -> float:
        w = max(1.0, float(self.width()))
        return max(0.0, min(1.0, x / w))

    def mousePressEvent(self, event) -> None:
        if event.button() == Qt.LeftButton:
            self._dragging = True
            ratio = self._ratio_for_x(event.position().x())
            self.setValue(int(ratio * self.maximum()))
            if self._duration > 0:
                self.seek_requested.emit(ratio * self._duration)
            event.accept()
            return
        super().mousePressEvent(event)

    def mouseMoveEvent(self, event) -> None:
        if self._dragging:
            ratio = self._ratio_for_x(event.position().x())
            self.setValue(int(ratio * self.maximum()))
            if self._duration > 0:
                self.seek_requested.emit(ratio * self._duration)
            event.accept()
            return
        super().mouseMoveEvent(event)

    def mouseReleaseEvent(self, event) -> None:
        if event.button() == Qt.LeftButton and self._dragging:
            self._dragging = False
            ratio = self._ratio_for_x(event.position().x())
            self.setValue(int(ratio * self.maximum()))
            if self._duration > 0:
                self.seek_requested.emit(ratio * self._duration)
            event.accept()
            return
        super().mouseReleaseEvent(event)


class VlcVolumeWidget(QWidget):
    """VLC-style wedge volume meter supporting 0% to 400% gain with speaker icon + readout."""

    volume_changed = Signal(int)
    mute_toggled = Signal()

    MAX_VOLUME = 400

    def __init__(self, parent=None) -> None:
        super().__init__(parent)
        self._volume = 100
        self._muted = False
        self._dragging = False
        self.setMinimumSize(148, 28)
        self.setMaximumHeight(28)
        self.setMouseTracking(True)
        self.setCursor(Qt.PointingHandCursor)
        self.setToolTip("Volume (0% - 400%)")

    def volume(self) -> int:
        return self._volume

    def is_muted(self) -> bool:
        return self._muted

    def set_volume(self, value: int) -> None:
        clamped = max(0, min(self.MAX_VOLUME, int(value)))
        if clamped != self._volume:
            self._volume = clamped
            self.update()

    def set_muted(self, muted: bool) -> None:
        m = bool(muted)
        if m != self._muted:
            self._muted = m
            self.update()

    def _wedge_rect(self) -> QRectF:
        # Leave 28px on left for mute button and 40px on right for percentage text
        return QRectF(30.0, 5.0, max(24.0, self.width() - 72.0), self.height() - 10.0)

    def _volume_from_x(self, x: float) -> int:
        rect = self._wedge_rect()
        ratio = max(0.0, min(1.0, (x - rect.left()) / max(1.0, rect.width())))
        return int(round(ratio * self.MAX_VOLUME))

    def mousePressEvent(self, event) -> None:
        if event.button() == Qt.LeftButton:
            x = event.position().x()
            if x < 28.0:
                self.mute_toggled.emit()
            else:
                self._dragging = True
                val = self._volume_from_x(x)
                self.set_volume(val)
                self.volume_changed.emit(val)
            event.accept()
            return
        super().mousePressEvent(event)

    def mouseMoveEvent(self, event) -> None:
        if self._dragging:
            val = self._volume_from_x(event.position().x())
            self.set_volume(val)
            self.volume_changed.emit(val)
            event.accept()
            return
        super().mouseMoveEvent(event)

    def mouseReleaseEvent(self, event) -> None:
        if event.button() == Qt.LeftButton and self._dragging:
            self._dragging = False
            val = self._volume_from_x(event.position().x())
            self.set_volume(val)
            self.volume_changed.emit(val)
            event.accept()
            return
        super().mouseReleaseEvent(event)

    def wheelEvent(self, event) -> None:
        step = 5 if event.angleDelta().y() > 0 else -5
        val = max(0, min(self.MAX_VOLUME, self._volume + step))
        self.set_volume(val)
        self.volume_changed.emit(val)
        event.accept()

    def paintEvent(self, event) -> None:
        painter = QPainter(self)
        painter.setRenderHint(QPainter.Antialiasing, True)

        # Draw speaker icon on the left
        icon = draw_icon("mute" if self._muted or self._volume == 0 else "volume", "#2D2D2D", 16)
        icon.paint(painter, 4, (self.height() - 18) // 2, 18, 18)

        # Draw rising right-triangle wedge
        rect = self._wedge_rect()
        wedge = QPainterPath()
        wedge.moveTo(rect.left(), rect.bottom())
        wedge.lineTo(rect.right(), rect.bottom())
        wedge.lineTo(rect.right(), rect.top())
        wedge.closeSubpath()

        painter.setPen(QPen(QColor("#A8A8A8"), 1.0))
        painter.setBrush(QColor("#DCDCDC"))
        painter.drawPath(wedge)

        effective_vol = 0 if self._muted else self._volume
        ratio = max(0.0, min(1.0, effective_vol / float(self.MAX_VOLUME)))
        if ratio > 0.0:
            painter.save()
            painter.setClipPath(wedge)
            grad = QLinearGradient(rect.left(), rect.bottom(), rect.right(), rect.bottom())
            grad.setColorAt(0.0, QColor("#2EC947"))
            grad.setColorAt(0.50, QColor("#E2B917"))
            grad.setColorAt(1.0, QColor("#E53935"))
            fill_rect = QRectF(rect.left(), rect.top(), rect.width() * ratio, rect.height())
            painter.fillRect(fill_rect, grad)
            painter.restore()
            painter.setPen(QPen(QColor("#8C8C8C"), 1.0))
            painter.setBrush(Qt.NoBrush)
            painter.drawPath(wedge)

        # Draw percentage text
        text_rect = QRectF(rect.right() + 4.0, 0.0, self.width() - rect.right() - 4.0, float(self.height()))
        painter.setPen(QColor("#222222"))
        label = "Muted" if self._muted else f"{self._volume}%"
        painter.drawText(text_rect, Qt.AlignVCenter | Qt.AlignRight, label)
        painter.end()


class ControlBar(QWidget):
    """Two-row VLC-style bottom control bar with seek slider, transport buttons, and 400% volume wedge."""

    play_pause_clicked = Signal()
    stop_clicked = Signal()
    prev_clicked = Signal()
    next_clicked = Signal()
    fullscreen_clicked = Signal()
    effects_clicked = Signal()
    playlist_clicked = Signal()
    loop_clicked = Signal()
    shuffle_clicked = Signal()
    seek_requested = Signal(float)
    volume_changed = Signal(int)
    mute_toggled = Signal()

    def __init__(self, parent=None) -> None:
        super().__init__(parent)
        self.setObjectName("vlcControlBar")
        self.setFixedHeight(64)

        root = QVBoxLayout(self)
        root.setContentsMargins(8, 4, 8, 4)
        root.setSpacing(3)

        # Row 1: elapsed | seek slider | remaining/duration
        seek_row = QHBoxLayout()
        seek_row.setContentsMargins(0, 0, 0, 0)
        seek_row.setSpacing(8)

        self.lbl_elapsed = QLabel("--:--", self)
        self.lbl_elapsed.setMinimumWidth(46)
        self.lbl_elapsed.setAlignment(Qt.AlignLeft | Qt.AlignVCenter)
        seek_row.addWidget(self.lbl_elapsed)

        self.seek_slider = ClickableSeekSlider(self)
        self.seek_slider.seek_requested.connect(self.seek_requested)
        seek_row.addWidget(self.seek_slider, 1)

        self.lbl_total = QLabel("--:--", self)
        self.lbl_total.setMinimumWidth(46)
        self.lbl_total.setAlignment(Qt.AlignRight | Qt.AlignVCenter)
        seek_row.addWidget(self.lbl_total)

        root.addLayout(seek_row)

        # Row 2: transport buttons + VLC utilities + stretch + VlcVolumeWidget
        btn_row = QHBoxLayout()
        btn_row.setContentsMargins(0, 0, 0, 0)
        btn_row.setSpacing(3)

        self.btn_play = self._make_btn("play", "Play / Pause (Space)", "vlcTransportBtn", large=True)
        self.btn_play.clicked.connect(self.play_pause_clicked)
        btn_row.addWidget(self.btn_play)

        btn_row.addSpacing(4)

        self.btn_prev = self._make_btn("prev", "Previous media (P)", "vlcTransportBtn")
        self.btn_prev.clicked.connect(self.prev_clicked)
        btn_row.addWidget(self.btn_prev)

        self.btn_stop = self._make_btn("stop", "Stop playback (S)", "vlcTransportBtn")
        self.btn_stop.clicked.connect(self.stop_clicked)
        btn_row.addWidget(self.btn_stop)

        self.btn_next = self._make_btn("next", "Next media (N)", "vlcTransportBtn")
        self.btn_next.clicked.connect(self.next_clicked)
        btn_row.addWidget(self.btn_next)

        btn_row.addSpacing(8)

        self.btn_fullscreen = self._make_btn("fullscreen", "Fullscreen (F)", "vlcUtilityBtn")
        self.btn_fullscreen.clicked.connect(self.fullscreen_clicked)
        btn_row.addWidget(self.btn_fullscreen)

        self.btn_effects = self._make_btn("effects", "Adjustments and Effects (Ctrl+E)", "vlcUtilityBtn")
        self.btn_effects.clicked.connect(self.effects_clicked)
        btn_row.addWidget(self.btn_effects)

        btn_row.addSpacing(6)

        self.btn_playlist = self._make_btn("playlist", "Toggle playlist (Ctrl+L)", "vlcUtilityBtn", checkable=True)
        self.btn_playlist.clicked.connect(self.playlist_clicked)
        btn_row.addWidget(self.btn_playlist)

        self.btn_loop = self._make_btn("loop", "Loop All / One / Off (L)", "vlcUtilityBtn", checkable=True)
        self.btn_loop.clicked.connect(self.loop_clicked)
        btn_row.addWidget(self.btn_loop)

        self.btn_shuffle = self._make_btn("shuffle", "Random (R)", "vlcUtilityBtn", checkable=True)
        self.btn_shuffle.clicked.connect(self.shuffle_clicked)
        btn_row.addWidget(self.btn_shuffle)

        btn_row.addStretch(1)

        self.volume_widget = VlcVolumeWidget(self)
        self.volume_widget.volume_changed.connect(self.volume_changed)
        self.volume_widget.mute_toggled.connect(self.mute_toggled)
        btn_row.addWidget(self.volume_widget)

        root.addLayout(btn_row)

    def _make_btn(self, icon_name: str, tooltip: str, obj_name: str, large: bool = False, checkable: bool = False) -> QToolButton:
        btn = QToolButton(self)
        btn.setObjectName(obj_name)
        btn.setToolTip(tooltip)
        btn.setCheckable(checkable)
        btn.setFixedSize(32 if large else 28, 28)
        btn.setIcon(draw_icon(icon_name, "#262626", 18 if large else 16))
        btn.setCursor(Qt.PointingHandCursor)
        return btn

    def set_playing(self, playing: bool) -> None:
        self.btn_play.setIcon(draw_icon("pause" if playing else "play", "#262626", 18))

    def set_time(self, position: float, duration: float) -> None:
        self.seek_slider.set_duration(duration)
        self.seek_slider.set_position_seconds(position)
        if duration > 0:
            self.lbl_elapsed.setText(format_time(position))
            self.lbl_total.setText(format_time(duration))
        else:
            self.lbl_elapsed.setText("--:--")
            self.lbl_total.setText("--:--")

    def set_volume(self, volume: int, muted: bool) -> None:
        self.volume_widget.set_volume(volume)
        self.volume_widget.set_muted(muted)

    def set_loop_mode(self, mode: str) -> None:
        self.btn_loop.setChecked(mode in ("all", "one"))
        self.btn_loop.setToolTip(f"Loop: {mode.upper()} (L)")

    def set_shuffle(self, enabled: bool) -> None:
        self.btn_shuffle.setChecked(bool(enabled))
