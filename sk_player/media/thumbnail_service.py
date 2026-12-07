"""Asynchronous background thumbnail and hover-preview frame generator."""

from __future__ import annotations

import hashlib
import os
import shutil
import subprocess
from pathlib import Path
from typing import Optional

from PySide6.QtCore import QObject, QRunnable, QThreadPool, Signal

from sk_player.core.branding import get_data_dir, get_executable_dir
from sk_player.core.logging_service import get_logger
from sk_player.media.formats import is_stream_url, is_video_file

logger = get_logger("thumbnails")


def find_ffmpeg_executable() -> Optional[str]:
    """Locate ffmpeg.exe on PATH or common WinGet / bundled locations."""
    for candidate in (
        get_executable_dir() / "ffmpeg.exe",
        get_executable_dir() / "tools" / "ffmpeg.exe",
    ):
        if candidate.exists():
            return str(candidate)
    found = shutil.which("ffmpeg")
    if found:
        return found
    winget_pkgs = Path(os.environ.get("LOCALAPPDATA", "")) / "Microsoft" / "WinGet" / "Packages"
    if winget_pkgs.exists():
        for exe in winget_pkgs.glob("Gyan.FFmpeg*/**/ffmpeg.exe"):
            return str(exe)
    return None


def find_ffprobe_executable() -> Optional[str]:
    ffmpeg = find_ffmpeg_executable()
    if ffmpeg:
        probe = Path(ffmpeg).with_name("ffprobe.exe")
        if probe.exists():
            return str(probe)
    return shutil.which("ffprobe")


class _ThumbnailSignals(QObject):
    ready = Signal(str, str)
    hover_ready = Signal(str, float, str)


class _ThumbJob(QRunnable):
    def __init__(
        self,
        ffmpeg_path: str,
        media_path: str,
        out_path: Path,
        timestamp: float,
        width: int,
        signals: _ThumbnailSignals,
        is_hover: bool = False,
    ) -> None:
        super().__init__()
        self.ffmpeg_path = ffmpeg_path
        self.media_path = media_path
        self.out_path = out_path
        self.timestamp = timestamp
        self.width = width
        self.signals = signals
        self.is_hover = is_hover

    def run(self) -> None:
        try:
            self.out_path.parent.mkdir(parents=True, exist_ok=True)
            creation_flags = getattr(subprocess, "CREATE_NO_WINDOW", 0)
            cmd = [
                self.ffmpeg_path,
                "-hide_banner",
                "-loglevel",
                "error",
                "-ss",
                f"{max(0.0, self.timestamp):.2f}",
                "-i",
                self.media_path,
                "-frames:v",
                "1",
                "-vf",
                f"scale={self.width}:-2",
                "-q:v",
                "4",
                "-y",
                str(self.out_path),
            ]
            res = subprocess.run(
                cmd,
                capture_output=True,
                timeout=12,
                creationflags=creation_flags,
            )
            if res.returncode == 0 and self.out_path.exists() and self.out_path.stat().st_size > 0:
                if self.is_hover:
                    self.signals.hover_ready.emit(self.media_path, self.timestamp, str(self.out_path))
                else:
                    self.signals.ready.emit(self.media_path, str(self.out_path))
        except Exception as exc:
            logger.debug("Thumbnail generation failed for %s: %s", self.media_path, exc)


class ThumbnailService(QObject):
    """Non-blocking background thumbnail & seek-hover preview generator."""

    thumbnail_ready = Signal(str, str)
    hover_preview_ready = Signal(str, float, str)

    def __init__(self, cache_dir: Optional[Path] = None, parent: Optional[QObject] = None) -> None:
        super().__init__(parent)
        self.cache_dir = cache_dir or (get_data_dir() / "cache" / "thumbnails")
        self.cache_dir.mkdir(parents=True, exist_ok=True)
        self.hover_dir = self.cache_dir / "hover"
        self.hover_dir.mkdir(parents=True, exist_ok=True)

        self._ffmpeg = find_ffmpeg_executable()
        self._pool = QThreadPool(self)
        self._pool.setMaxThreadCount(2)
        self._inflight: set[str] = set()
        self._signals = _ThumbnailSignals()
        self._signals.ready.connect(self._on_thumb_ready)
        self._signals.hover_ready.connect(self.hover_preview_ready)

    @property
    def is_available(self) -> bool:
        return self._ffmpeg is not None

    def get_cached_thumbnail(self, media_path: str) -> Optional[Path]:
        key = hashlib.sha1(media_path.encode("utf-8", errors="ignore")).hexdigest()
        p = self.cache_dir / f"{key}.jpg"
        return p if p.exists() and p.stat().st_size > 0 else None

    def request_thumbnail(self, media_path: str, duration: float = 0.0) -> Optional[Path]:
        if not media_path or is_stream_url(media_path) or not is_video_file(media_path):
            return None
        cached = self.get_cached_thumbnail(media_path)
        if cached is not None:
            return cached
        if not self._ffmpeg or media_path in self._inflight:
            return None
        if not Path(media_path).exists():
            return None

        key = hashlib.sha1(media_path.encode("utf-8", errors="ignore")).hexdigest()
        out_path = self.cache_dir / f"{key}.jpg"
        ts = min(max(2.0, duration * 0.15), 30.0) if duration > 0 else 3.0
        self._inflight.add(media_path)
        job = _ThumbJob(self._ffmpeg, media_path, out_path, ts, 320, self._signals, is_hover=False)
        self._pool.start(job)
        return None

    def request_hover_preview(self, media_path: str, timestamp: float) -> Optional[Path]:
        if not media_path or is_stream_url(media_path) or not is_video_file(media_path):
            return None
        bucket = int(max(0.0, timestamp) // 2) * 2
        key = hashlib.sha1(f"{media_path}:{bucket}".encode("utf-8", errors="ignore")).hexdigest()
        out_path = self.hover_dir / f"{key}.jpg"
        if out_path.exists() and out_path.stat().st_size > 0:
            return out_path
        if not self._ffmpeg:
            return None
        inflight_key = f"hover:{key}"
        if inflight_key in self._inflight:
            return None
        self._inflight.add(inflight_key)

        job = _ThumbJob(self._ffmpeg, media_path, out_path, float(bucket), 220, self._signals, is_hover=True)
        self._pool.start(job)
        return None

    def _on_thumb_ready(self, media_path: str, thumb_path: str) -> None:
        self._inflight.discard(media_path)
        self.thumbnail_ready.emit(media_path, thumb_path)

    def clear_cache(self) -> None:
        self._inflight.clear()
        for f in self.cache_dir.rglob("*.jpg"):
            try:
                f.unlink()
            except OSError:
                pass
