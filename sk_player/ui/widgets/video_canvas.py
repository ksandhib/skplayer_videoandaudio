"""Black VLC-style video canvas widget with centered SK Player logo overlay and drag-and-drop."""

from __future__ import annotations

from pathlib import Path
from typing import List

from PySide6.QtCore import QEvent, QPoint, QPointF, QTimer, Qt, Signal
from PySide6.QtGui import QDragEnterEvent, QDropEvent
from PySide6.QtWidgets import QFrame, QLabel, QStackedLayout, QVBoxLayout, QWidget

from sk_player.media.formats import classify_media
from sk_player.ui.widgets.logo_widget import SKLogoWidget


class VideoCanvas(QWidget):
    """Hosts the native libmpv render surface, centered idle SK logo overlay, and OSD."""

    files_dropped = Signal(list)
    mouse_double_clicked = Signal(object)
    mouse_scrolled = Signal(int, object)
    mouse_right_clicked = Signal(QPoint)
    mouse_clicked = Signal(object)
    mouse_moved = Signal()

    def __init__(self, parent=None) -> None:
        super().__init__(parent)
        self.setObjectName("videoCanvasHost")
        self.setAcceptDrops(True)
        self.setMouseTracking(True)
        self.setFocusPolicy(Qt.StrongFocus)
        self.setStyleSheet("QWidget#videoCanvasHost { background-color: #000000; }")

        stack = QStackedLayout(self)
        stack.setContentsMargins(0, 0, 0, 0)
        stack.setStackingMode(QStackedLayout.StackAll)

        # Native libmpv embedding surface
        self.render_surface = QFrame(self)
        self.render_surface.setObjectName("mpvRenderSurface")
        self.render_surface.setStyleSheet("background-color: #000000; border: none;")
        self.render_surface.setAttribute(Qt.WA_NativeWindow, True)
        self.render_surface.setAttribute(Qt.WA_DontCreateNativeAncestors, True)
        self.render_surface.setMouseTracking(True)
        self.render_surface.installEventFilter(self)
        stack.addWidget(self.render_surface)

        # Idle / audio-only logo overlay centered on pure black canvas
        self.idle_overlay = QWidget(self)
        self.idle_overlay.setStyleSheet("background-color: #000000;")
        self.idle_overlay.setAttribute(Qt.WA_TransparentForMouseEvents, True)
        idle_layout = QVBoxLayout(self.idle_overlay)
        idle_layout.setContentsMargins(0, 0, 0, 0)
        idle_layout.addStretch(1)
        self.logo_widget = SKLogoWidget(size=128, mark_only=True, parent=self.idle_overlay)
        idle_layout.addWidget(self.logo_widget, 0, Qt.AlignCenter)
        self.audio_label = QLabel("", self.idle_overlay)
        self.audio_label.setAlignment(Qt.AlignCenter)
        self.audio_label.setStyleSheet("color: #C8D0DC; font-size: 11pt; background: transparent;")
        self.audio_label.hide()
        idle_layout.addSpacing(12)
        idle_layout.addWidget(self.audio_label, 0, Qt.AlignCenter)
        idle_layout.addStretch(1)
        stack.addWidget(self.idle_overlay)
        self.idle_overlay.raise_()

        # Transient OSD badge at top-right of canvas
        self._osd_label = QLabel("", self)
        self._osd_label.setAttribute(Qt.WA_TransparentForMouseEvents, True)
        self._osd_label.setStyleSheet(
            "background-color: rgba(15, 15, 15, 195);"
            "color: #FFFFFF;"
            "border: 1px solid rgba(255, 255, 255, 45);"
            "border-radius: 4px;"
            "padding: 5px 10px;"
            "font-size: 11pt;"
            "font-weight: 600;"
        )
        self._osd_label.hide()
        self._osd_timer = QTimer(self)
        self._osd_timer.setSingleShot(True)
        self._osd_timer.timeout.connect(self._osd_label.hide)

    def window_handle(self) -> int:
        return int(self.render_surface.winId())

    def set_idle_mode(self, idle: bool, media_title: str = "") -> None:
        self.idle_overlay.setVisible(bool(idle))
        if idle and media_title:
            self.audio_label.setText(media_title)
            self.audio_label.show()
        else:
            self.audio_label.clear()
            self.audio_label.hide()
        if idle:
            self.idle_overlay.raise_()
        self._osd_label.raise_()

    def show_osd(self, text: str, duration_ms: int = 1500) -> None:
        if not text:
            return
        self._osd_label.setText(text)
        self._osd_label.adjustSize()
        self._position_osd()
        self._osd_label.show()
        self._osd_label.raise_()
        self._osd_timer.start(max(400, int(duration_ms)))

    def _position_osd(self) -> None:
        margin = 16
        x = max(margin, self.width() - self._osd_label.width() - margin)
        self._osd_label.move(x, margin)

    def resizeEvent(self, event) -> None:
        super().resizeEvent(event)
        if self._osd_label.isVisible():
            self._position_osd()

    def dragEnterEvent(self, event: QDragEnterEvent) -> None:
        if event.mimeData().hasUrls():
            event.acceptProposedAction()
        else:
            super().dragEnterEvent(event)

    def dropEvent(self, event: QDropEvent) -> None:
        paths: List[str] = []
        for url in event.mimeData().urls():
            if url.isLocalFile():
                local = Path(url.toLocalFile())
                if local.exists():
                    if local.is_dir():
                        for child in sorted(local.rglob("*")):
                            if child.is_file() and classify_media(child) != "other":
                                paths.append(str(child))
                    else:
                        paths.append(str(local))
        if paths:
            self.files_dropped.emit(paths)
            event.acceptProposedAction()

    def eventFilter(self, watched, event) -> bool:
        if watched is self.render_surface:
            et = event.type()
            if et == QEvent.MouseMove:
                self.mouse_moved.emit()
            elif et == QEvent.MouseButtonDblClick and event.button() == Qt.LeftButton:
                self.mouse_double_clicked.emit(event)
                return True
            elif et == QEvent.MouseButtonPress:
                if event.button() == Qt.RightButton:
                    self.mouse_right_clicked.emit(event.globalPosition().toPoint())
                    return True
                self.mouse_clicked.emit(event)
            elif et == QEvent.Wheel:
                delta = event.angleDelta().y()
                pos = event.position() if hasattr(event, "position") else QPointF(self.width() / 2.0, self.height() / 2.0)
                x_norm = max(0.0, min(1.0, pos.x() / max(1, self.width())))
                self.mouse_scrolled.emit(int(delta), x_norm)
                return True
        return super().eventFilter(watched, event)

    def mouseMoveEvent(self, event) -> None:
        self.mouse_moved.emit()
        super().mouseMoveEvent(event)

    def mouseDoubleClickEvent(self, event) -> None:
        if event.button() == Qt.LeftButton:
            self.mouse_double_clicked.emit(event)
        super().mouseDoubleClickEvent(event)

    def mousePressEvent(self, event) -> None:
        if event.button() == Qt.RightButton:
            self.mouse_right_clicked.emit(event.globalPosition().toPoint())
        else:
            self.mouse_clicked.emit(event)
        super().mousePressEvent(event)

    def wheelEvent(self, event) -> None:
        delta = event.angleDelta().y()
        pos = event.position()
        x_norm = max(0.0, min(1.0, pos.x() / max(1, self.width())))
        self.mouse_scrolled.emit(int(delta), x_norm)
        event.accept()
