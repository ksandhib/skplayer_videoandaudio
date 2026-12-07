"""Subtitle discovery, loading, synchronization, and styling manager."""

from __future__ import annotations

from pathlib import Path
from typing import List, Optional

from PySide6.QtCore import QObject, Signal

from sk_player.core.logging_service import get_logger
from sk_player.core.settings_manager import SettingsManager
from sk_player.media.engine_base import MediaEngine, MediaTrack
from sk_player.media.formats import SUBTITLE_EXTENSIONS, is_stream_url

logger = get_logger("subtitles")

SUBTITLE_ENCODINGS = [
    "auto",
    "UTF-8",
    "UTF-16",
    "CP1252",
    "ISO-8859-1",
    "CP1251",
    "CP1256",
    "Shift_JIS",
    "GBK",
]


class SubtitleManager(QObject):
    """Handles external/embedded subtitle loading, styling, and delay sync."""

    subtitles_changed = Signal()

    def __init__(
        self,
        engine: MediaEngine,
        settings: SettingsManager,
        parent: Optional[QObject] = None,
    ) -> None:
        super().__init__(parent)
        self.engine = engine
        self.settings = settings
        self.last_external_sub_path = ""
        self.apply_from_settings()

    def apply_from_settings(self) -> None:
        self.engine.set_subtitles_visible(bool(self.settings.get("subtitles.enabled", True)))
        self.engine.set_subtitle_delay(float(self.settings.get("subtitles.delay", 0.0)))
        self.engine.apply_subtitle_style(
            font=str(self.settings.get("subtitles.font", "Segoe UI")),
            size=int(self.settings.get("subtitles.font_size", 44)),
            color=str(self.settings.get("subtitles.color", "#FFFFFF")),
            outline_size=int(self.settings.get("subtitles.outline_size", 2)),
            shadow_offset=int(self.settings.get("subtitles.shadow_offset", 1)),
            back_color=str(self.settings.get("subtitles.background_color", "#000000")),
            back_alpha=int(self.settings.get("subtitles.background_alpha", 0)),
            pos=int(self.settings.get("subtitles.position", 100)),
            alignment=str(self.settings.get("subtitles.alignment", "bottom")),
            encoding=str(self.settings.get("subtitles.encoding", "auto")),
        )

    def auto_detect_folder_subtitles(self, media_path: str) -> List[Path]:
        if not media_path or is_stream_url(media_path):
            return []
        if not bool(self.settings.get("subtitles.auto_load_folder", True)):
            return []
        video_file = Path(media_path)
        if not video_file.exists() or not video_file.parent.exists():
            return []
        stem_lower = video_file.stem.lower()
        found: List[Path] = []
        try:
            for item in video_file.parent.iterdir():
                if item.is_file() and item.suffix.lower() in SUBTITLE_EXTENSIONS:
                    if item.stem.lower().startswith(stem_lower):
                        found.append(item)
        except OSError as exc:
            logger.debug("Subtitle folder scan failed for %s: %s", media_path, exc)
        return sorted(found)

    def load_external_subtitle(self, sub_path: str, select: bool = True) -> bool:
        ok = self.engine.add_subtitle_file(sub_path, select=select)
        if ok:
            self.last_external_sub_path = sub_path
            self.settings.set("subtitles.enabled", True)
            self.engine.set_subtitles_visible(True)
            self.subtitles_changed.emit()
        return ok

    def select_track(self, track_id: int) -> None:
        self.engine.set_subtitle_track(track_id)
        if track_id > 0:
            self.settings.set("subtitles.enabled", True)
            self.engine.set_subtitles_visible(True)
        self.subtitles_changed.emit()

    def set_enabled(self, enabled: bool) -> None:
        self.settings.set("subtitles.enabled", bool(enabled))
        self.engine.set_subtitles_visible(bool(enabled))
        self.subtitles_changed.emit()

    def toggle_enabled(self) -> bool:
        new_val = not bool(self.settings.get("subtitles.enabled", True))
        self.set_enabled(new_val)
        return new_val

    def set_delay(self, delay_seconds: float) -> float:
        val = round(max(-30.0, min(30.0, float(delay_seconds))), 2)
        self.settings.set("subtitles.delay", val)
        self.engine.set_subtitle_delay(val)
        self.subtitles_changed.emit()
        return val

    def adjust_delay(self, delta_seconds: float) -> float:
        cur = float(self.settings.get("subtitles.delay", 0.0))
        return self.set_delay(cur + delta_seconds)

    def update_style(self, **kwargs) -> None:
        for key, value in kwargs.items():
            self.settings.set(f"subtitles.{key}", value, save_now=False)
        self.settings.save()
        self.apply_from_settings()
        self.subtitles_changed.emit()

    def get_subtitle_tracks(self) -> List[MediaTrack]:
        return [t for t in self.engine.get_tracks() if t.track_type == "sub"]
