"""Media Library view for browsing indexed videos/audio, recent history, and favorites."""

from __future__ import annotations

from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import (
    QFileDialog,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QListWidget,
    QListWidgetItem,
    QPushButton,
    QVBoxLayout,
    QWidget,
)

from sk_player.core.history_manager import HistoryManager
from sk_player.media.library_manager import MediaLibraryManager
from sk_player.media.playback_controller import format_time


class LibraryView(QWidget):
    """Media Library browser shown on demand inside the central stack."""

    play_requested = Signal(str)
    back_to_video_requested = Signal()

    def __init__(self, library: MediaLibraryManager, history: HistoryManager, parent=None) -> None:
        super().__init__(parent)
        self.library = library
        self.history = history

        root = QVBoxLayout(self)
        root.setContentsMargins(12, 10, 12, 10)
        root.setSpacing(8)

        header = QHBoxLayout()
        lbl = QLabel("Media Library", self)
        lbl.setStyleSheet("font-size: 12pt; font-weight: 600;")
        header.addWidget(lbl)
        header.addStretch(1)

        self.btn_back = QPushButton("Return to Video", self)
        self.btn_back.clicked.connect(self.back_to_video_requested)
        header.addWidget(self.btn_back)
        root.addLayout(header)

        toolbar = QHBoxLayout()
        self.search_edit = QLineEdit(self)
        self.search_edit.setPlaceholderText("Search indexed media...")
        self.search_edit.textChanged.connect(self.refresh)
        toolbar.addWidget(self.search_edit, 1)

        btn_add_folder = QPushButton("Add Library Folder...", self)
        btn_add_folder.clicked.connect(self._add_folder)
        toolbar.addWidget(btn_add_folder)

        btn_rescan = QPushButton("Rescan", self)
        btn_rescan.clicked.connect(self.library.scan_all)
        toolbar.addWidget(btn_rescan)
        root.addLayout(toolbar)

        self.list_widget = QListWidget(self)
        self.list_widget.setAlternatingRowColors(True)
        self.list_widget.itemDoubleClicked.connect(self._on_double_click)
        root.addWidget(self.list_widget, 1)

        self.library.library_updated.connect(self.refresh)
        self.library.scan_finished.connect(lambda _count: self.refresh())
        self.refresh()

    def _add_folder(self) -> None:
        folder = QFileDialog.getExistingDirectory(self, "Select Media Library Folder")
        if folder:
            self.library.add_folder(folder, scan_immediately=True)

    def refresh(self) -> None:
        query = self.search_edit.text().strip()
        items = self.library.query_items(search=query)
        self.list_widget.clear()
        for item in items:
            dur = f" [{format_time(item.duration)}]" if item.duration > 0 else ""
            row = QListWidgetItem(f"[{item.media_type.upper()}] {item.filename}{dur}")
            row.setData(Qt.UserRole, item.path)
            self.list_widget.addItem(row)

    def _on_double_click(self, item: QListWidgetItem) -> None:
        path = str(item.data(Qt.UserRole) or "")
        if path:
            self.play_requested.emit(path)
