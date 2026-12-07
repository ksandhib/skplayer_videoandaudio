"""History, resume position, favorites, bookmarks, and per-file preferences manager."""

from __future__ import annotations

import time
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Dict, List, Optional

from PySide6.QtCore import QObject, Signal

from sk_player.core.database_manager import DatabaseManager
from sk_player.core.settings_manager import SettingsManager


@dataclass
class HistoryEntry:
    id: int
    path: str
    title: str
    duration: float
    played_at: float


@dataclass
class BookmarkEntry:
    id: int
    path: str
    label: str
    position: float
    created_at: float


@dataclass
class FavoriteEntry:
    path: str
    title: str
    media_type: str
    added_at: float


class HistoryManager(QObject):
    """Manages playback history, smart resume, favorites, bookmarks, and per-file state."""

    history_changed = Signal()
    favorites_changed = Signal()
    bookmarks_changed = Signal(str)

    def __init__(
        self,
        db: DatabaseManager,
        settings: SettingsManager,
        parent: Optional[QObject] = None,
    ) -> None:
        super().__init__(parent)
        self.db = db
        self.settings = settings

    def _is_private(self) -> bool:
        return bool(self.settings.get("privacy.private_mode", False))

    def record_play(self, path: str, title: Optional[str] = None, duration: float = 0.0) -> None:
        if self._is_private() or not self.settings.get("privacy.record_history", True):
            return
        display_title = title or Path(path).name or path
        now = time.time()
        with self.db.transaction() as conn:
            conn.execute(
                "INSERT INTO playback_history(path, title, duration, played_at) VALUES(?, ?, ?, ?);",
                (path, display_title, float(duration or 0.0), now),
            )
            conn.execute(
                """
                DELETE FROM playback_history
                WHERE id NOT IN (
                    SELECT id FROM playback_history ORDER BY played_at DESC LIMIT 2000
                );
                """
            )
        self.history_changed.emit()

    def get_history(self, limit: int = 100) -> List[HistoryEntry]:
        rows = self.db.query_all(
            "SELECT id, path, title, duration, played_at FROM playback_history ORDER BY played_at DESC LIMIT ?;",
            (limit,),
        )
        return [
            HistoryEntry(
                id=r["id"],
                path=r["path"],
                title=r["title"],
                duration=r["duration"],
                played_at=r["played_at"],
            )
            for r in rows
        ]

    def get_recent_unique(self, limit: int = 20) -> List[HistoryEntry]:
        rows = self.db.query_all(
            """
            SELECT MAX(id) AS id, path, title, MAX(duration) AS duration, MAX(played_at) AS played_at
            FROM playback_history
            GROUP BY path
            ORDER BY played_at DESC
            LIMIT ?;
            """,
            (limit,),
        )
        return [
            HistoryEntry(
                id=r["id"],
                path=r["path"],
                title=r["title"],
                duration=r["duration"],
                played_at=r["played_at"],
            )
            for r in rows
        ]

    def clear_history(self) -> None:
        with self.db.transaction() as conn:
            conn.execute("DELETE FROM playback_history;")
            conn.execute("DELETE FROM resume_positions;")
        self.history_changed.emit()

    def save_resume_position(self, path: str, position: float, duration: float) -> None:
        if self._is_private() or not self.settings.get("general.remember_last_position", True):
            return
        if not path or duration <= 0:
            return
        if position < 3.0 or (duration > 15.0 and position >= duration * 0.96):
            self.clear_resume_position(path)
            return
        self.db.execute(
            """
            INSERT OR REPLACE INTO resume_positions(path, position, duration, updated_at)
            VALUES(?, ?, ?, ?);
            """,
            (path, float(position), float(duration), time.time()),
        )

    def get_resume_position(self, path: str) -> float:
        if self._is_private():
            return 0.0
        row = self.db.query_one(
            "SELECT position, duration FROM resume_positions WHERE path=?;",
            (path,),
        )
        if not row:
            return 0.0
        return float(row["position"] or 0.0)

    def get_last_played_path(self) -> Optional[str]:
        row = self.db.query_one(
            "SELECT path FROM playback_history ORDER BY played_at DESC LIMIT 1;"
        )
        return str(row["path"]) if row else None

    def clear_resume_position(self, path: str) -> None:
        self.db.execute("DELETE FROM resume_positions WHERE path=?;", (path,))

    def is_favorite(self, path: str) -> bool:
        row = self.db.query_one("SELECT 1 FROM favorites WHERE path=?;", (path,))
        return row is not None

    def toggle_favorite(self, path: str, title: Optional[str] = None, media_type: str = "video") -> bool:
        if self.is_favorite(path):
            self.db.execute("DELETE FROM favorites WHERE path=?;", (path,))
            self.favorites_changed.emit()
            return False
        self.db.execute(
            "INSERT OR REPLACE INTO favorites(path, title, media_type, added_at) VALUES(?, ?, ?, ?);",
            (path, title or Path(path).name or path, media_type, time.time()),
        )
        self.favorites_changed.emit()
        return True

    def get_favorites(self) -> List[FavoriteEntry]:
        rows = self.db.query_all(
            "SELECT path, title, media_type, added_at FROM favorites ORDER BY added_at DESC;"
        )
        return [
            FavoriteEntry(
                path=r["path"],
                title=r["title"],
                media_type=r["media_type"],
                added_at=r["added_at"],
            )
            for r in rows
        ]

    def add_bookmark(self, path: str, position: float, label: Optional[str] = None) -> BookmarkEntry:
        now = time.time()
        text = label or f"Bookmark @ {int(position // 60):02d}:{int(position % 60):02d}"
        row_id = self.db.execute(
            "INSERT INTO bookmarks(path, label, position, created_at) VALUES(?, ?, ?, ?);",
            (path, text, float(position), now),
        )
        self.bookmarks_changed.emit(path)
        return BookmarkEntry(id=row_id, path=path, label=text, position=float(position), created_at=now)

    def get_bookmarks(self, path: str) -> List[BookmarkEntry]:
        rows = self.db.query_all(
            "SELECT id, path, label, position, created_at FROM bookmarks WHERE path=? ORDER BY position ASC;",
            (path,),
        )
        return [
            BookmarkEntry(
                id=r["id"],
                path=r["path"],
                label=r["label"],
                position=r["position"],
                created_at=r["created_at"],
            )
            for r in rows
        ]

    def delete_bookmark(self, bookmark_id: int, path: str) -> None:
        self.db.execute("DELETE FROM bookmarks WHERE id=?;", (bookmark_id,))
        self.bookmarks_changed.emit(path)

    def save_per_file_settings(self, path: str, values: Dict[str, Any]) -> None:
        if self._is_private() or not path:
            return
        existing = self.get_per_file_settings(path) or {}
        merged = {
            "speed": values.get("speed", existing.get("speed", 1.0)),
            "audio_track_id": values.get("audio_track_id", existing.get("audio_track_id", -1)),
            "subtitle_track_id": values.get("subtitle_track_id", existing.get("subtitle_track_id", -1)),
            "subtitle_file": values.get("subtitle_file", existing.get("subtitle_file", "")),
            "subtitle_delay": values.get("subtitle_delay", existing.get("subtitle_delay", 0.0)),
            "audio_delay": values.get("audio_delay", existing.get("audio_delay", 0.0)),
            "aspect_ratio": values.get("aspect_ratio", existing.get("aspect_ratio", "auto")),
            "brightness": values.get("brightness", existing.get("brightness", 0)),
            "contrast": values.get("contrast", existing.get("contrast", 0)),
            "saturation": values.get("saturation", existing.get("saturation", 0)),
            "gamma": values.get("gamma", existing.get("gamma", 0)),
            "hue": values.get("hue", existing.get("hue", 0)),
            "rotation": values.get("rotation", existing.get("rotation", 0)),
        }
        self.db.execute(
            """
            INSERT OR REPLACE INTO per_file_settings(
                path, speed, audio_track_id, subtitle_track_id, subtitle_file,
                subtitle_delay, audio_delay, aspect_ratio, brightness, contrast,
                saturation, gamma, hue, rotation, updated_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?);
            """,
            (
                path,
                float(merged["speed"]),
                int(merged["audio_track_id"]),
                int(merged["subtitle_track_id"]),
                str(merged["subtitle_file"]),
                float(merged["subtitle_delay"]),
                float(merged["audio_delay"]),
                str(merged["aspect_ratio"]),
                int(merged["brightness"]),
                int(merged["contrast"]),
                int(merged["saturation"]),
                int(merged["gamma"]),
                int(merged["hue"]),
                int(merged["rotation"]),
                time.time(),
            ),
        )

    def get_per_file_settings(self, path: str) -> Optional[Dict[str, Any]]:
        if self._is_private() or not path:
            return None
        row = self.db.query_one("SELECT * FROM per_file_settings WHERE path=?;", (path,))
        return dict(row) if row else None
