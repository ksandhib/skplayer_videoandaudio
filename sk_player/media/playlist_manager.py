"""Persistent multi-playlist manager with M3U/M3U8 import/export, shuffle, and repeat."""

from __future__ import annotations

import os
import random
import time
from dataclasses import dataclass
from pathlib import Path
from typing import List, Optional

from PySide6.QtCore import QObject, Signal

from sk_player.core.database_manager import DatabaseManager
from sk_player.core.logging_service import get_logger
from sk_player.core.settings_manager import SettingsManager
from sk_player.media.formats import is_media_file, is_stream_url

logger = get_logger("playlist")


@dataclass
class PlaylistInfo:
    id: int
    name: str
    item_count: int = 0


@dataclass
class PlaylistItem:
    id: int
    playlist_id: int
    position: int
    path: str
    title: str
    duration: float = 0.0


class PlaylistManager(QObject):
    """Manages persistent SQLite playlists, active queue index, shuffle, and M3U I/O."""

    playlists_changed = Signal()
    items_changed = Signal()
    current_index_changed = Signal(int)

    def __init__(
        self,
        db: DatabaseManager,
        settings: SettingsManager,
        parent: Optional[QObject] = None,
    ) -> None:
        super().__init__(parent)
        self.db = db
        self.settings = settings
        self._active_playlist_id: int = self._ensure_first_playlist()
        self._current_index: int = -1
        self._shuffle_history: List[int] = []

    def _ensure_first_playlist(self) -> int:
        row = self.db.query_one("SELECT id FROM playlists ORDER BY id ASC LIMIT 1;")
        if row:
            return int(row["id"])
        now = time.time()
        return self.db.execute(
            "INSERT INTO playlists(name, created_at, updated_at) VALUES(?, ?, ?);",
            ("Default Playlist", now, now),
        )

    @property
    def active_playlist_id(self) -> int:
        return self._active_playlist_id

    @property
    def current_index(self) -> int:
        return self._current_index

    def set_current_index(self, index: int) -> None:
        items = self.get_items()
        if not items or index < 0 or index >= len(items):
            self._current_index = -1
        else:
            self._current_index = index
        self.current_index_changed.emit(self._current_index)

    def get_playlists(self) -> List[PlaylistInfo]:
        rows = self.db.query_all(
            """
            SELECT p.id, p.name, COUNT(pi.id) AS cnt
            FROM playlists p
            LEFT JOIN playlist_items pi ON pi.playlist_id = p.id
            GROUP BY p.id
            ORDER BY p.id ASC;
            """
        )
        return [PlaylistInfo(id=r["id"], name=r["name"], item_count=r["cnt"]) for r in rows]

    def set_active_playlist(self, playlist_id: int) -> None:
        row = self.db.query_one("SELECT id FROM playlists WHERE id=?;", (playlist_id,))
        if row:
            self._active_playlist_id = int(playlist_id)
            self._current_index = -1
            self._shuffle_history.clear()
            self.items_changed.emit()
            self.current_index_changed.emit(-1)

    def create_playlist(self, name: str) -> int:
        clean = name.strip() or f"Playlist {int(time.time())}"
        base = clean
        counter = 1
        while self.db.query_one("SELECT id FROM playlists WHERE name=?;", (clean,)):
            counter += 1
            clean = f"{base} ({counter})"
        now = time.time()
        pl_id = self.db.execute(
            "INSERT INTO playlists(name, created_at, updated_at) VALUES(?, ?, ?);",
            (clean, now, now),
        )
        self._active_playlist_id = pl_id
        self._current_index = -1
        self.playlists_changed.emit()
        self.items_changed.emit()
        return pl_id

    def rename_playlist(self, playlist_id: int, new_name: str) -> bool:
        clean = new_name.strip()
        if not clean:
            return False
        existing = self.db.query_one(
            "SELECT id FROM playlists WHERE name=? AND id != ?;", (clean, playlist_id)
        )
        if existing:
            return False
        self.db.execute(
            "UPDATE playlists SET name=?, updated_at=? WHERE id=?;",
            (clean, time.time(), playlist_id),
        )
        self.playlists_changed.emit()
        return True

    def delete_playlist(self, playlist_id: int) -> bool:
        playlists = self.get_playlists()
        if len(playlists) <= 1:
            self.clear_playlist(playlist_id)
            return False
        self.db.execute("DELETE FROM playlists WHERE id=?;", (playlist_id,))
        if self._active_playlist_id == playlist_id:
            self._active_playlist_id = self._ensure_first_playlist()
            self._current_index = -1
        self.playlists_changed.emit()
        self.items_changed.emit()
        return True

    def get_items(self, playlist_id: Optional[int] = None) -> List[PlaylistItem]:
        pid = playlist_id or self._active_playlist_id
        rows = self.db.query_all(
            """
            SELECT id, playlist_id, position, path, title, duration
            FROM playlist_items
            WHERE playlist_id=?
            ORDER BY position ASC, id ASC;
            """,
            (pid,),
        )
        return [
            PlaylistItem(
                id=r["id"],
                playlist_id=r["playlist_id"],
                position=r["position"],
                path=r["path"],
                title=r["title"],
                duration=r["duration"],
            )
            for r in rows
        ]

    def current_item(self) -> Optional[PlaylistItem]:
        items = self.get_items()
        if 0 <= self._current_index < len(items):
            return items[self._current_index]
        return None

    def add_paths(
        self,
        paths: List[str],
        playlist_id: Optional[int] = None,
        clear_first: bool = False,
    ) -> int:
        pid = playlist_id or self._active_playlist_id
        if clear_first:
            self.clear_playlist(pid)

        existing = self.get_items(pid)
        next_pos = (existing[-1].position + 1) if existing else 0
        now = time.time()
        added = 0

        with self.db.transaction() as conn:
            for raw in paths:
                if not raw:
                    continue
                if not is_stream_url(raw):
                    p = Path(raw)
                    if p.is_dir():
                        continue
                    if not is_media_file(p) and p.exists():
                        continue
                    title = p.name
                    norm_path = str(p)
                else:
                    title = raw
                    norm_path = raw.strip()

                conn.execute(
                    """
                    INSERT INTO playlist_items(playlist_id, position, path, title, duration, added_at)
                    VALUES(?, ?, ?, ?, 0.0, ?);
                    """,
                    (pid, next_pos, norm_path, title, now),
                )
                next_pos += 1
                added += 1
            conn.execute("UPDATE playlists SET updated_at=? WHERE id=?;", (now, pid))

        if added:
            self.playlists_changed.emit()
            if pid == self._active_playlist_id:
                self.items_changed.emit()
        return added

    def add_folder(self, folder: str | Path, recursive: bool = True, playlist_id: Optional[int] = None) -> int:
        root = Path(folder)
        if not root.exists() or not root.is_dir():
            return 0
        collected: List[str] = []
        if recursive:
            for dirpath, _dirnames, filenames in os.walk(root):
                for fn in sorted(filenames):
                    fp = Path(dirpath) / fn
                    if is_media_file(fp):
                        collected.append(str(fp))
        else:
            for fp in sorted(root.iterdir()):
                if fp.is_file() and is_media_file(fp):
                    collected.append(str(fp))
        return self.add_paths(collected, playlist_id=playlist_id)

    def remove_indices(self, indices: List[int], playlist_id: Optional[int] = None) -> None:
        pid = playlist_id or self._active_playlist_id
        items = self.get_items(pid)
        to_remove = {items[i].id for i in indices if 0 <= i < len(items)}
        if not to_remove:
            return
        with self.db.transaction() as conn:
            for item_id in to_remove:
                conn.execute("DELETE FROM playlist_items WHERE id=?;", (item_id,))
        self._reindex(pid)
        if pid == self._active_playlist_id:
            remaining = self.get_items(pid)
            if self._current_index >= len(remaining):
                self._current_index = len(remaining) - 1
            self.items_changed.emit()
            self.current_index_changed.emit(self._current_index)
        self.playlists_changed.emit()

    def reorder_items(self, ordered_item_ids: List[int], playlist_id: Optional[int] = None) -> None:
        pid = playlist_id or self._active_playlist_id
        cur_item = self.current_item()
        with self.db.transaction() as conn:
            for pos, item_id in enumerate(ordered_item_ids):
                conn.execute(
                    "UPDATE playlist_items SET position=? WHERE id=? AND playlist_id=?;",
                    (pos, item_id, pid),
                )
        if cur_item and pid == self._active_playlist_id:
            for idx, item in enumerate(self.get_items(pid)):
                if item.id == cur_item.id:
                    self._current_index = idx
                    break
        self.items_changed.emit()

    def clear_playlist(self, playlist_id: Optional[int] = None) -> None:
        pid = playlist_id or self._active_playlist_id
        self.db.execute("DELETE FROM playlist_items WHERE playlist_id=?;", (pid,))
        if pid == self._active_playlist_id:
            self._current_index = -1
            self._shuffle_history.clear()
            self.items_changed.emit()
            self.current_index_changed.emit(-1)
        self.playlists_changed.emit()

    def update_item_duration(self, path: str, duration: float) -> None:
        if duration > 0:
            self.db.execute(
                "UPDATE playlist_items SET duration=? WHERE path=?;",
                (float(duration), path),
            )

    def _reindex(self, playlist_id: int) -> None:
        items = self.get_items(playlist_id)
        with self.db.transaction() as conn:
            for pos, item in enumerate(items):
                conn.execute("UPDATE playlist_items SET position=? WHERE id=?;", (pos, item.id))

    def get_repeat_mode(self) -> str:
        return str(self.settings.get("playback.repeat_mode", "off"))

    def cycle_repeat_mode(self) -> str:
        order = ["off", "all", "one"]
        cur = self.get_repeat_mode()
        nxt = order[(order.index(cur) + 1) % len(order)] if cur in order else "off"
        self.settings.set("playback.repeat_mode", nxt)
        return nxt

    def is_shuffle(self) -> bool:
        return bool(self.settings.get("playback.shuffle", False))

    def toggle_shuffle(self) -> bool:
        val = not self.is_shuffle()
        self.settings.set("playback.shuffle", val)
        self._shuffle_history.clear()
        return val

    def next_index(self, manual: bool = False) -> Optional[int]:
        items = self.get_items()
        if not items:
            return None
        repeat = self.get_repeat_mode()
        if repeat == "one" and not manual and self._current_index >= 0:
            return self._current_index
        if self.is_shuffle() and len(items) > 1:
            if self._current_index >= 0:
                self._shuffle_history.append(self._current_index)
            candidates = [i for i in range(len(items)) if i != self._current_index]
            return random.choice(candidates)
        nxt = self._current_index + 1
        if nxt < len(items):
            return nxt
        if repeat == "all":
            return 0
        return None

    def previous_index(self) -> Optional[int]:
        items = self.get_items()
        if not items:
            return None
        if self.is_shuffle() and self._shuffle_history:
            idx = self._shuffle_history.pop()
            if 0 <= idx < len(items):
                return idx
        prev = self._current_index - 1
        if prev >= 0:
            return prev
        if self.get_repeat_mode() == "all":
            return len(items) - 1
        return 0 if items else None

    def import_m3u(self, m3u_path: Path, playlist_name: Optional[str] = None) -> int:
        if not m3u_path.exists():
            return 0
        lines = m3u_path.read_text(encoding="utf-8", errors="replace").splitlines()
        entries: List[str] = []
        base_dir = m3u_path.parent
        for line in lines:
            stripped = line.strip()
            if not stripped or stripped.startswith("#"):
                continue
            if is_stream_url(stripped):
                entries.append(stripped)
            else:
                p = Path(stripped)
                if not p.is_absolute():
                    p = (base_dir / p).resolve()
                entries.append(str(p))

        pid = self.create_playlist(playlist_name or m3u_path.stem)
        return self.add_paths(entries, playlist_id=pid)

    def export_m3u(self, target_path: Path, playlist_id: Optional[int] = None) -> int:
        pid = playlist_id or self._active_playlist_id
        items = self.get_items(pid)
        lines = ["#EXTM3U"]
        for item in items:
            dur = int(round(item.duration)) if item.duration > 0 else -1
            lines.append(f"#EXTINF:{dur},{item.title}")
            lines.append(item.path)
        target_path.parent.mkdir(parents=True, exist_ok=True)
        target_path.write_text("\n".join(lines) + "\n", encoding="utf-8")
        return len(items)
