"""Local media library scanner, folder watcher, search/sort, and duplicate detection."""

from __future__ import annotations

import hashlib
import json
import os
import subprocess
import time
from dataclasses import dataclass
from pathlib import Path
from typing import Dict, List, Optional

from PySide6.QtCore import QObject, QThread, Signal
from watchdog.events import FileSystemEventHandler
from watchdog.observers import Observer

from sk_player.core.database_manager import DatabaseManager
from sk_player.core.logging_service import get_logger
from sk_player.core.settings_manager import SettingsManager
from sk_player.media.formats import classify_media, is_media_file
from sk_player.media.thumbnail_service import ThumbnailService, find_ffprobe_executable

logger = get_logger("library")


@dataclass
class LibraryItem:
    id: int
    path: str
    filename: str
    folder: str
    media_type: str
    extension: str
    size_bytes: int
    duration: float
    width: int
    height: int
    video_codec: str
    audio_codec: str
    file_hash: str
    thumbnail_path: str
    added_at: float


def _quick_file_hash(path: Path, size_bytes: int) -> str:
    try:
        h = hashlib.sha1()
        h.update(str(size_bytes).encode("ascii"))
        with path.open("rb") as f:
            h.update(f.read(65536))
            if size_bytes > 131072:
                f.seek(max(0, size_bytes - 65536))
                h.update(f.read(65536))
        return h.hexdigest()
    except OSError:
        return ""


def _probe_media_metadata(path: Path, ffprobe_path: Optional[str]) -> dict:
    info = {
        "duration": 0.0,
        "width": 0,
        "height": 0,
        "video_codec": "",
        "audio_codec": "",
    }
    if ffprobe_path:
        try:
            creation_flags = getattr(subprocess, "CREATE_NO_WINDOW", 0)
            res = subprocess.run(
                [
                    ffprobe_path,
                    "-v",
                    "quiet",
                    "-print_format",
                    "json",
                    "-show_format",
                    "-show_streams",
                    str(path),
                ],
                capture_output=True,
                text=True,
                timeout=8,
                creationflags=creation_flags,
            )
            if res.returncode == 0 and res.stdout:
                data = json.loads(res.stdout)
                fmt = data.get("format", {})
                info["duration"] = float(fmt.get("duration", 0.0) or 0.0)
                for st in data.get("streams", []):
                    ctype = st.get("codec_type")
                    if ctype == "video" and not info["video_codec"]:
                        info["video_codec"] = str(st.get("codec_name", ""))
                        info["width"] = int(st.get("width", 0) or 0)
                        info["height"] = int(st.get("height", 0) or 0)
                    elif ctype == "audio" and not info["audio_codec"]:
                        info["audio_codec"] = str(st.get("codec_name", ""))
                return info
        except Exception:
            pass

    if classify_media(str(path)) == "audio":
        try:
            from mutagen import File as MutagenFile

            mf = MutagenFile(str(path))
            if mf and getattr(mf, "info", None):
                info["duration"] = float(getattr(mf.info, "length", 0.0) or 0.0)
        except Exception:
            pass
    return info


class _LibraryScanWorker(QThread):
    progress = Signal(int, int, str)
    finished_scan = Signal(int)

    def __init__(
        self,
        db: DatabaseManager,
        folders: List[str],
        generate_thumbnails: bool,
        thumbnails: ThumbnailService,
    ) -> None:
        super().__init__()
        self.db = db
        self.folders = folders
        self.generate_thumbnails = generate_thumbnails
        self.thumbnails = thumbnails
        self._cancel = False

    def cancel(self) -> None:
        self._cancel = True

    def run(self) -> None:
        ffprobe = find_ffprobe_executable()
        candidates: List[Path] = []
        for folder in self.folders:
            root = Path(folder)
            if not root.exists() or not root.is_dir():
                continue
            for dirpath, _dirnames, filenames in os.walk(root):
                if self._cancel:
                    return
                for fn in filenames:
                    fp = Path(dirpath) / fn
                    if is_media_file(fp):
                        candidates.append(fp)

        total = len(candidates)
        indexed = 0
        now = time.time()
        seen_paths: set[str] = set()

        for idx, fp in enumerate(candidates, start=1):
            if self._cancel:
                return
            norm = str(fp)
            seen_paths.add(norm)
            try:
                stat = fp.stat()
            except OSError:
                continue

            existing = self.db.query_one(
                "SELECT id, file_mtime, duration FROM media_library WHERE path=?;",
                (norm,),
            )
            if existing and abs(float(existing["file_mtime"]) - stat.st_mtime) < 1.0:
                if self.generate_thumbnails:
                    self.thumbnails.request_thumbnail(norm, float(existing["duration"] or 0.0))
                self.progress.emit(idx, total, fp.name)
                indexed += 1
                continue

            meta = _probe_media_metadata(fp, ffprobe)
            fhash = _quick_file_hash(fp, stat.st_size)
            mtype = classify_media(norm)
            cached_thumb = self.thumbnails.get_cached_thumbnail(norm)
            thumb_str = str(cached_thumb) if cached_thumb else ""

            self.db.execute(
                """
                INSERT INTO media_library(
                    path, filename, folder, media_type, extension, size_bytes,
                    duration, width, height, video_codec, audio_codec,
                    file_mtime, file_hash, thumbnail_path, added_at, updated_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                ON CONFLICT(path) DO UPDATE SET
                    size_bytes=excluded.size_bytes,
                    duration=excluded.duration,
                    width=excluded.width,
                    height=excluded.height,
                    video_codec=excluded.video_codec,
                    audio_codec=excluded.audio_codec,
                    file_mtime=excluded.file_mtime,
                    file_hash=excluded.file_hash,
                    updated_at=excluded.updated_at;
                """,
                (
                    norm,
                    fp.name,
                    str(fp.parent),
                    mtype,
                    fp.suffix.lower(),
                    stat.st_size,
                    meta["duration"],
                    meta["width"],
                    meta["height"],
                    meta["video_codec"],
                    meta["audio_codec"],
                    stat.st_mtime,
                    fhash,
                    thumb_str,
                    now,
                    now,
                ),
            )
            if self.generate_thumbnails and mtype == "video":
                self.thumbnails.request_thumbnail(norm, meta["duration"])
            indexed += 1
            self.progress.emit(idx, total, fp.name)

        all_rows = self.db.query_all("SELECT id, path FROM media_library;")
        with self.db.transaction() as conn:
            for row in all_rows:
                p = row["path"]
                if p not in seen_paths or not Path(p).exists():
                    conn.execute("DELETE FROM media_library WHERE id=?;", (row["id"],))

        self.finished_scan.emit(indexed)


class _FolderEventHandler(FileSystemEventHandler):
    def __init__(self, on_change) -> None:
        super().__init__()
        self._on_change = on_change

    def on_any_event(self, event) -> None:
        if event.is_directory:
            return
        if is_media_file(event.src_path):
            self._on_change()


class MediaLibraryManager(QObject):
    """Manages watched library folders, background indexing, search, and duplicates."""

    library_updated = Signal()
    scan_progress = Signal(int, int, str)
    scan_finished = Signal(int)
    folders_changed = Signal()

    def __init__(
        self,
        db: DatabaseManager,
        settings: SettingsManager,
        thumbnails: ThumbnailService,
        parent: Optional[QObject] = None,
    ) -> None:
        super().__init__(parent)
        self.db = db
        self.settings = settings
        self.thumbnails = thumbnails
        self._worker: Optional[_LibraryScanWorker] = None
        self._observer: Optional[Observer] = None
        self._pending_watch_rescan = False

        self.thumbnails.thumbnail_ready.connect(self._on_thumbnail_ready)
        self._sync_watchers()

    def get_folders(self) -> List[str]:
        rows = self.db.query_all("SELECT path FROM library_folders ORDER BY added_at ASC;")
        return [str(r["path"]) for r in rows]

    def add_folder(self, folder: str | Path, scan_immediately: bool = True) -> bool:
        p = Path(folder).resolve()
        if not p.exists() or not p.is_dir():
            return False
        self.db.execute(
            "INSERT OR IGNORE INTO library_folders(path, added_at) VALUES(?, ?);",
            (str(p), time.time()),
        )
        self.folders_changed.emit()
        self._sync_watchers()
        if scan_immediately:
            self.scan_all()
        return True

    def remove_folder(self, folder: str) -> None:
        norm = str(Path(folder).resolve())
        with self.db.transaction() as conn:
            conn.execute("DELETE FROM library_folders WHERE path=? OR path=?;", (folder, norm))
            conn.execute(
                "DELETE FROM media_library WHERE folder LIKE ? OR path LIKE ?;",
                (f"{norm}%", f"{norm}%"),
            )
        self.folders_changed.emit()
        self.library_updated.emit()
        self._sync_watchers()

    def scan_all(self) -> None:
        if self._worker and self._worker.isRunning():
            return
        folders = self.get_folders()
        gen_thumbs = bool(self.settings.get("library.generate_thumbnails", True))
        self._worker = _LibraryScanWorker(self.db, folders, gen_thumbs, self.thumbnails)
        self._worker.progress.connect(self.scan_progress)
        self._worker.finished_scan.connect(self._on_scan_finished)
        self._worker.start()

    def _on_scan_finished(self, count: int) -> None:
        self.settings.set("library.last_scan_timestamp", time.time())
        self.library_updated.emit()
        self.scan_finished.emit(count)

    def _on_thumbnail_ready(self, media_path: str, thumb_path: str) -> None:
        self.db.execute(
            "UPDATE media_library SET thumbnail_path=? WHERE path=?;",
            (thumb_path, media_path),
        )
        self.library_updated.emit()

    def query_items(
        self,
        media_type: Optional[str] = None,
        search: str = "",
        sort_by: str = "name",
        descending: bool = False,
    ) -> List[LibraryItem]:
        clauses: List[str] = []
        params: List[object] = []
        if media_type in ("video", "audio"):
            clauses.append("media_type = ?")
            params.append(media_type)
        if search.strip():
            like = f"%{search.strip()}%"
            clauses.append("(filename LIKE ? OR path LIKE ? OR video_codec LIKE ? OR audio_codec LIKE ?)")
            params.extend([like, like, like, like])

        where_sql = f"WHERE {' AND '.join(clauses)}" if clauses else ""
        sort_map = {
            "name": "filename COLLATE NOCASE",
            "date": "added_at",
            "duration": "duration",
            "size": "size_bytes",
        }
        order_col = sort_map.get(sort_by, "filename COLLATE NOCASE")
        direction = "DESC" if descending else "ASC"

        rows = self.db.query_all(
            f"""
            SELECT id, path, filename, folder, media_type, extension, size_bytes,
                   duration, width, height, video_codec, audio_codec, file_hash,
                   thumbnail_path, added_at
            FROM media_library
            {where_sql}
            ORDER BY {order_col} {direction};
            """,
            tuple(params),
        )
        return [
            LibraryItem(
                id=r["id"],
                path=r["path"],
                filename=r["filename"],
                folder=r["folder"],
                media_type=r["media_type"],
                extension=r["extension"],
                size_bytes=r["size_bytes"],
                duration=r["duration"],
                width=r["width"],
                height=r["height"],
                video_codec=r["video_codec"],
                audio_codec=r["audio_codec"],
                file_hash=r["file_hash"],
                thumbnail_path=r["thumbnail_path"],
                added_at=r["added_at"],
            )
            for r in rows
        ]

    def find_duplicates(self) -> Dict[str, List[LibraryItem]]:
        rows = self.db.query_all(
            """
            SELECT file_hash FROM media_library
            WHERE file_hash != ''
            GROUP BY file_hash
            HAVING COUNT(*) > 1;
            """
        )
        dups: Dict[str, List[LibraryItem]] = {}
        for r in rows:
            fhash = r["file_hash"]
            items = self.db.query_all(
                "SELECT * FROM media_library WHERE file_hash=? ORDER BY path ASC;", (fhash,)
            )
            dups[fhash] = [
                LibraryItem(
                    id=it["id"],
                    path=it["path"],
                    filename=it["filename"],
                    folder=it["folder"],
                    media_type=it["media_type"],
                    extension=it["extension"],
                    size_bytes=it["size_bytes"],
                    duration=it["duration"],
                    width=it["width"],
                    height=it["height"],
                    video_codec=it["video_codec"],
                    audio_codec=it["audio_codec"],
                    file_hash=it["file_hash"],
                    thumbnail_path=it["thumbnail_path"],
                    added_at=it["added_at"],
                )
                for it in items
            ]
        return dups

    def _sync_watchers(self) -> None:
        self.stop_watchers()
        if not bool(self.settings.get("library.watch_folders", True)):
            return
        folders = [f for f in self.get_folders() if Path(f).exists()]
        if not folders:
            return
        try:
            obs = Observer()
            handler = _FolderEventHandler(self._trigger_watch_rescan)
            for f in folders:
                obs.schedule(handler, f, recursive=True)
            obs.start()
            self._observer = obs
        except Exception as exc:
            logger.warning("Folder watcher could not start: %s", exc)

    def _trigger_watch_rescan(self) -> None:
        if not self._pending_watch_rescan:
            self._pending_watch_rescan = True
            from PySide6.QtCore import QTimer

            QTimer.singleShot(1500, self._run_watch_rescan)

    def _run_watch_rescan(self) -> None:
        self._pending_watch_rescan = False
        self.scan_all()

    def stop_watchers(self) -> None:
        if self._observer is not None:
            try:
                self._observer.stop()
                self._observer.join(timeout=2)
            except Exception:
                pass
            self._observer = None

    def shutdown(self) -> None:
        self.stop_watchers()
        if self._worker and self._worker.isRunning():
            self._worker.cancel()
            self._worker.wait(2000)
