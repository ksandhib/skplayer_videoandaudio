"""Center-view playlist panel (opened on demand inside main QStackedWidget, no side column)."""

from __future__ import annotations

from pathlib import Path

from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import (
    QComboBox,
    QFileDialog,
    QHBoxLayout,
    QInputDialog,
    QLabel,
    QListWidget,
    QListWidgetItem,
    QPushButton,
    QVBoxLayout,
    QWidget,
)

from sk_player.media.playback_controller import format_time
from sk_player.media.playlist_manager import PlaylistManager


class PlaylistPanel(QWidget):
    """VLC-style playlist view displayed inside the center stack when toggled."""

    item_activated = Signal(int)
    add_files_requested = Signal()
    add_folder_requested = Signal()
    back_to_video_requested = Signal()

    def __init__(self, playlist: PlaylistManager, parent=None) -> None:
        super().__init__(parent)
        self.playlist = playlist
        self.setMinimumWidth(260)

        root = QVBoxLayout(self)
        root.setContentsMargins(12, 10, 12, 10)
        root.setSpacing(8)

        # Header row
        header = QHBoxLayout()
        title = QLabel("Playlist", self)
        title.setStyleSheet("font-size: 12pt; font-weight: 600;")
        header.addWidget(title)
        header.addStretch(1)

        self.btn_back = QPushButton("Return to Video", self)
        self.btn_back.clicked.connect(self.back_to_video_requested)
        header.addWidget(self.btn_back)
        root.addLayout(header)

        # Named playlist selector + actions
        bar = QHBoxLayout()
        self.combo_playlists = QComboBox(self)
        self.combo_playlists.currentIndexChanged.connect(self._on_playlist_selected)
        bar.addWidget(self.combo_playlists, 1)

        self.btn_new = QPushButton("New", self)
        self.btn_new.clicked.connect(self._create_playlist)
        bar.addWidget(self.btn_new)

        self.btn_add_files = QPushButton("+ Files", self)
        self.btn_add_files.clicked.connect(self.add_files_requested)
        bar.addWidget(self.btn_add_files)

        self.btn_add_folder = QPushButton("+ Folder", self)
        self.btn_add_folder.clicked.connect(self.add_folder_requested)
        bar.addWidget(self.btn_add_folder)

        self.btn_import = QPushButton("Open M3U", self)
        self.btn_import.clicked.connect(self._import_m3u)
        bar.addWidget(self.btn_import)

        self.btn_export = QPushButton("Save M3U", self)
        self.btn_export.clicked.connect(self._export_m3u)
        bar.addWidget(self.btn_export)

        root.addLayout(bar)

        # Queue list
        self.list_widget = QListWidget(self)
        self.list_widget.setAlternatingRowColors(True)
        self.list_widget.itemDoubleClicked.connect(self._on_item_double_clicked)
        root.addWidget(self.list_widget, 1)

        # Footer row
        footer = QHBoxLayout()
        self.lbl_count = QLabel("0 items", self)
        footer.addWidget(self.lbl_count, 1)

        self.btn_remove = QPushButton("Remove Selected", self)
        self.btn_remove.clicked.connect(self._remove_selected)
        footer.addWidget(self.btn_remove)

        self.btn_clear = QPushButton("Clear", self)
        self.btn_clear.clicked.connect(lambda: self.playlist.clear_playlist())
        footer.addWidget(self.btn_clear)

        root.addLayout(footer)

        self.playlist.playlists_changed.connect(self.refresh)
        self.playlist.items_changed.connect(self.refresh)
        self.playlist.current_index_changed.connect(lambda _idx: self.refresh())
        self.refresh()

    def refresh(self) -> None:
        self.combo_playlists.blockSignals(True)
        self.combo_playlists.clear()
        playlists = self.playlist.get_playlists()
        active_id = self.playlist.active_playlist_id
        selected_idx = 0
        for i, pl in enumerate(playlists):
            self.combo_playlists.addItem(f"{pl.name} ({pl.item_count})", pl.id)
            if pl.id == active_id:
                selected_idx = i
        self.combo_playlists.setCurrentIndex(selected_idx)
        self.combo_playlists.blockSignals(False)

        items = self.playlist.get_items()
        self.list_widget.clear()
        current_idx = self.playlist.current_index
        for idx, item in enumerate(items):
            prefix = "▶ " if idx == current_idx else f"{idx + 1}. "
            dur = f"  [{format_time(item.duration)}]" if item.duration > 0 else ""
            row = QListWidgetItem(f"{prefix}{item.title}{dur}")
            row.setData(Qt.UserRole, idx)
            self.list_widget.addItem(row)
        self.lbl_count.setText(f"{len(items)} item(s)")

    def _on_item_double_clicked(self, list_item: QListWidgetItem) -> None:
        idx = int(list_item.data(Qt.UserRole))
        self.item_activated.emit(idx)

    def _on_playlist_selected(self, combo_idx: int) -> None:
        pl_id = self.combo_playlists.itemData(combo_idx)
        if pl_id is not None:
            self.playlist.set_active_playlist(int(pl_id))

    def _create_playlist(self) -> None:
        name, ok = QInputDialog.getText(self, "New Playlist", "Playlist name:")
        if ok and name.strip():
            pl_id = self.playlist.create_playlist(name.strip())
            self.playlist.set_active_playlist(pl_id)

    def _remove_selected(self) -> None:
        row = self.list_widget.currentRow()
        if row >= 0:
            self.playlist.remove_indices([row])

    def _import_m3u(self) -> None:
        path, _ = QFileDialog.getOpenFileName(
            self,
            "Open Playlist",
            "",
            "Playlists (*.m3u *.m3u8);;All Files (*.*)",
        )
        if path:
            self.playlist.import_m3u(Path(path))

    def _export_m3u(self) -> None:
        path, _ = QFileDialog.getSaveFileName(
            self,
            "Save Playlist",
            "playlist.m3u8",
            "M3U8 Playlist (*.m3u8);;M3U Playlist (*.m3u)",
        )
        if path:
            self.playlist.export_m3u(Path(path))
