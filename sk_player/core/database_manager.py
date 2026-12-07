"""SQLite database manager with migrations, WAL crash safety, and backup support."""

from __future__ import annotations

import shutil
import sqlite3
import threading
from contextlib import contextmanager
from pathlib import Path
from typing import Iterator, List, Optional, Tuple

from sk_player.core.branding import get_data_dir
from sk_player.core.logging_service import get_logger

logger = get_logger("database")

SCHEMA_VERSION = 1

MIGRATIONS: List[Tuple[int, str]] = [
    (
        1,
        """
        CREATE TABLE IF NOT EXISTS app_meta (
            key TEXT PRIMARY KEY,
            value TEXT NOT NULL
        );

        CREATE TABLE IF NOT EXISTS library_folders (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            path TEXT NOT NULL UNIQUE,
            added_at REAL NOT NULL
        );

        CREATE TABLE IF NOT EXISTS media_library (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            path TEXT NOT NULL UNIQUE,
            filename TEXT NOT NULL,
            folder TEXT NOT NULL,
            media_type TEXT NOT NULL,
            extension TEXT NOT NULL,
            size_bytes INTEGER DEFAULT 0,
            duration REAL DEFAULT 0.0,
            width INTEGER DEFAULT 0,
            height INTEGER DEFAULT 0,
            video_codec TEXT DEFAULT '',
            audio_codec TEXT DEFAULT '',
            file_mtime REAL DEFAULT 0.0,
            file_hash TEXT DEFAULT '',
            thumbnail_path TEXT DEFAULT '',
            added_at REAL NOT NULL,
            updated_at REAL NOT NULL
        );

        CREATE INDEX IF NOT EXISTS idx_media_folder ON media_library(folder);
        CREATE INDEX IF NOT EXISTS idx_media_type ON media_library(media_type);
        CREATE INDEX IF NOT EXISTS idx_media_filename ON media_library(filename);

        CREATE TABLE IF NOT EXISTS playlists (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT NOT NULL UNIQUE,
            created_at REAL NOT NULL,
            updated_at REAL NOT NULL
        );

        CREATE TABLE IF NOT EXISTS playlist_items (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            playlist_id INTEGER NOT NULL,
            position INTEGER NOT NULL,
            path TEXT NOT NULL,
            title TEXT DEFAULT '',
            duration REAL DEFAULT 0.0,
            added_at REAL NOT NULL,
            FOREIGN KEY (playlist_id) REFERENCES playlists(id) ON DELETE CASCADE
        );

        CREATE INDEX IF NOT EXISTS idx_playlist_items_order ON playlist_items(playlist_id, position);

        CREATE TABLE IF NOT EXISTS playback_history (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            path TEXT NOT NULL,
            title TEXT DEFAULT '',
            duration REAL DEFAULT 0.0,
            played_at REAL NOT NULL
        );

        CREATE INDEX IF NOT EXISTS idx_history_played_at ON playback_history(played_at DESC);

        CREATE TABLE IF NOT EXISTS resume_positions (
            path TEXT PRIMARY KEY,
            position REAL NOT NULL DEFAULT 0.0,
            duration REAL NOT NULL DEFAULT 0.0,
            updated_at REAL NOT NULL
        );

        CREATE TABLE IF NOT EXISTS favorites (
            path TEXT PRIMARY KEY,
            title TEXT DEFAULT '',
            media_type TEXT DEFAULT 'video',
            added_at REAL NOT NULL
        );

        CREATE TABLE IF NOT EXISTS bookmarks (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            path TEXT NOT NULL,
            label TEXT NOT NULL,
            position REAL NOT NULL,
            created_at REAL NOT NULL
        );

        CREATE INDEX IF NOT EXISTS idx_bookmarks_path ON bookmarks(path, position);

        CREATE TABLE IF NOT EXISTS per_file_settings (
            path TEXT PRIMARY KEY,
            speed REAL DEFAULT 1.0,
            audio_track_id INTEGER DEFAULT -1,
            subtitle_track_id INTEGER DEFAULT -1,
            subtitle_file TEXT DEFAULT '',
            subtitle_delay REAL DEFAULT 0.0,
            audio_delay REAL DEFAULT 0.0,
            aspect_ratio TEXT DEFAULT 'auto',
            brightness INTEGER DEFAULT 0,
            contrast INTEGER DEFAULT 0,
            saturation INTEGER DEFAULT 0,
            gamma INTEGER DEFAULT 0,
            hue INTEGER DEFAULT 0,
            rotation INTEGER DEFAULT 0,
            updated_at REAL NOT NULL
        );
        """,
    )
]


class DatabaseManager:
    """Thread-safe SQLite manager with WAL journaling and automatic migration."""

    def __init__(self, db_path: Optional[Path] = None) -> None:
        self.db_path = db_path or (get_data_dir() / "sk_player.db")
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        self._lock = threading.RLock()
        self._conn = self._open_connection()
        self._migrate()

    def _open_connection(self) -> sqlite3.Connection:
        try:
            conn = sqlite3.connect(
                str(self.db_path),
                check_same_thread=False,
                timeout=15.0,
            )
            conn.row_factory = sqlite3.Row
            conn.execute("PRAGMA foreign_keys = ON;")
            conn.execute("PRAGMA journal_mode = WAL;")
            conn.execute("PRAGMA synchronous = NORMAL;")
            conn.execute("PRAGMA busy_timeout = 10000;")
            integrity = conn.execute("PRAGMA integrity_check;").fetchone()
            if integrity and integrity[0] != "ok":
                raise sqlite3.DatabaseError(f"SQLite integrity check failed: {integrity[0]}")
            return conn
        except sqlite3.DatabaseError as exc:
            logger.error("Database open/integrity error on %s: %s", self.db_path, exc)
            if self.db_path.exists():
                corrupt_backup = self.db_path.with_suffix(".corrupt.bak")
                try:
                    shutil.copy2(self.db_path, corrupt_backup)
                    self.db_path.unlink()
                    logger.warning("Corrupted DB backed up to %s and recreated.", corrupt_backup)
                except Exception as inner_exc:
                    logger.error("Could not rotate corrupted DB: %s", inner_exc)
            conn = sqlite3.connect(str(self.db_path), check_same_thread=False, timeout=15.0)
            conn.row_factory = sqlite3.Row
            conn.execute("PRAGMA foreign_keys = ON;")
            conn.execute("PRAGMA journal_mode = WAL;")
            return conn

    def _migrate(self) -> None:
        with self._lock:
            cur = self._conn.cursor()
            row = cur.execute(
                "SELECT name FROM sqlite_master WHERE type='table' AND name='app_meta';"
            ).fetchone()
            current_version = 0
            if row:
                v_row = cur.execute("SELECT value FROM app_meta WHERE key='schema_version';").fetchone()
                if v_row:
                    try:
                        current_version = int(v_row["value"])
                    except ValueError:
                        current_version = 0

            for version, sql in MIGRATIONS:
                if version > current_version:
                    logger.info("Applying SQLite migration v%d", version)
                    self._conn.executescript(sql)
                    self._conn.execute(
                        "INSERT OR REPLACE INTO app_meta(key, value) VALUES('schema_version', ?);",
                        (str(version),),
                    )
                    self._conn.commit()
                    current_version = version

            existing_pl = self._conn.execute("SELECT id FROM playlists LIMIT 1;").fetchone()
            if not existing_pl:
                import time
                now = time.time()
                self._conn.execute(
                    "INSERT INTO playlists(name, created_at, updated_at) VALUES(?, ?, ?);",
                    ("Default Playlist", now, now),
                )
                self._conn.commit()

    @contextmanager
    def transaction(self) -> Iterator[sqlite3.Connection]:
        with self._lock:
            try:
                yield self._conn
                self._conn.commit()
            except Exception:
                self._conn.rollback()
                raise

    def query_all(self, sql: str, params: tuple = ()) -> List[sqlite3.Row]:
        with self._lock:
            return self._conn.execute(sql, params).fetchall()

    def query_one(self, sql: str, params: tuple = ()) -> Optional[sqlite3.Row]:
        with self._lock:
            return self._conn.execute(sql, params).fetchone()

    def execute(self, sql: str, params: tuple = ()) -> int:
        with self._lock:
            cur = self._conn.execute(sql, params)
            self._conn.commit()
            return cur.lastrowid

    def backup_to(self, target_path: Path) -> Path:
        target_path.parent.mkdir(parents=True, exist_ok=True)
        with self._lock:
            dest = sqlite3.connect(str(target_path))
            try:
                self._conn.backup(dest)
            finally:
                dest.close()
        return target_path

    def wipe_user_data(self) -> None:
        with self.transaction() as conn:
            for table in (
                "playback_history",
                "resume_positions",
                "favorites",
                "bookmarks",
                "per_file_settings",
                "playlist_items",
                "playlists",
                "media_library",
                "library_folders",
            ):
                conn.execute(f"DELETE FROM {table};")
        self._migrate()

    def close(self) -> None:
        with self._lock:
            try:
                self._conn.execute("PRAGMA wal_checkpoint(TRUNCATE);")
            except Exception:
                pass
            self._conn.close()
