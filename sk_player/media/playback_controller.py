"""Central playback controller coordinating engine, playlist, resume, A-B loop, and screenshots."""

from __future__ import annotations

import os
from datetime import datetime
from pathlib import Path
from typing import List, Optional, Tuple

from PySide6.QtCore import QObject, QTimer, Signal

from sk_player.core.branding import get_data_dir
from sk_player.core.history_manager import HistoryManager
from sk_player.core.logging_service import get_logger
from sk_player.core.settings_manager import SettingsManager
from sk_player.media.audio_settings import AudioSettingsManager
from sk_player.media.engine_base import MediaEngine, PlaybackState
from sk_player.media.formats import is_stream_url, validate_stream_url
from sk_player.media.playlist_manager import PlaylistManager
from sk_player.media.subtitle_manager import SubtitleManager
from sk_player.media.video_settings import VideoSettingsManager

logger = get_logger("playback_controller")

PLAYBACK_SPEEDS = [0.25, 0.5, 0.75, 1.0, 1.25, 1.5, 1.75, 2.0, 2.5, 3.0, 4.0]


def format_time(seconds: float) -> str:
    """Format duration or timestamp in seconds as M:SS or H:MM:SS."""
    s = max(0, int(seconds))
    h, rem = divmod(s, 3600)
    m, sec = divmod(rem, 60)
    return f"{h:d}:{m:02d}:{sec:02d}" if h else f"{m:02d}:{sec:02d}"


class PlaybackController(QObject):
    """Coordinates media playback, playlist progression, A-B loop, resume, and screenshots."""

    current_media_changed = Signal(str)
    osd_message = Signal(str)
    ab_loop_changed = Signal(object, object)
    screenshot_saved = Signal(str)
    speed_changed = Signal(float)
    resume_prompt_requested = Signal(str, float)

    def __init__(
        self,
        engine: MediaEngine,
        playlist: PlaylistManager,
        history: HistoryManager,
        settings: SettingsManager,
        audio: AudioSettingsManager,
        video: VideoSettingsManager,
        subtitles: SubtitleManager,
        parent: Optional[QObject] = None,
    ) -> None:
        super().__init__(parent)
        self.engine = engine
        self.playlist = playlist
        self.history = history
        self.settings = settings
        self.audio = audio
        self.video = video
        self.subtitles = subtitles

        self._current_source: str = ""
        self._ab_a: Optional[float] = None
        self._ab_b: Optional[float] = None
        self._pending_per_file_restore: bool = False

        self._resume_timer = QTimer(self)
        self._resume_timer.setInterval(5000)
        self._resume_timer.timeout.connect(self._save_current_position)

        self.engine.position_changed.connect(self._on_position_changed)
        self.engine.duration_changed.connect(self._on_duration_changed)
        self.engine.media_loaded.connect(self._on_media_loaded)
        self.engine.media_ended.connect(self._on_media_ended)
        self.engine.playback_state_changed.connect(self._on_state_changed)

        if bool(self.settings.get("playback.remember_speed", True)):
            self.engine.set_speed(float(self.settings.get("playback.default_speed", 1.0)))

    @property
    def current_source(self) -> str:
        return self._current_source

    @property
    def ab_loop(self) -> Tuple[Optional[float], Optional[float]]:
        return (self._ab_a, self._ab_b)

    def open_file(self, path: str, add_to_playlist: bool = True, start_time: Optional[float] = None) -> bool:
        if not path:
            return False
        if not is_stream_url(path):
            p = Path(path)
            if not p.exists():
                self.engine.error_occurred.emit(
                    f"Missing media file:\n{path}",
                    "File does not exist",
                )
                return False
            if not os.access(p, os.R_OK):
                self.engine.error_occurred.emit(
                    f"Access denied:\n{path}",
                    "Insufficient permissions to read file",
                )
                return False
            norm = str(p)
        else:
            ok, msg_or_url = validate_stream_url(path)
            if not ok:
                self.engine.error_occurred.emit(msg_or_url, "Invalid stream URL")
                return False
            norm = msg_or_url

        if add_to_playlist:
            items = self.playlist.get_items()
            found_idx = next((i for i, it in enumerate(items) if it.path == norm), -1)
            if found_idx == -1:
                self.playlist.add_paths([norm])
                items = self.playlist.get_items()
                found_idx = len(items) - 1
            self.playlist.set_current_index(found_idx)

        self._play_source(norm, start_time=start_time)
        return True

    def open_files(self, paths: List[str], clear_playlist: bool = False) -> None:
        if not paths:
            return
        if clear_playlist:
            self.playlist.clear_playlist()
        start_idx = len(self.playlist.get_items())
        added = self.playlist.add_paths(paths)
        if added > 0:
            self.play_playlist_index(start_idx)

    def open_stream(self, url: str) -> bool:
        ok, result = validate_stream_url(url)
        if not ok:
            self.engine.error_occurred.emit(result, "Stream validation failed")
            return False
        cache_secs = int(self.settings.get("advanced.cache_secs", 30))
        max_mb = int(self.settings.get("advanced.demuxer_max_bytes_mb", 150))
        self.engine.set_cache_settings(cache_secs, max_mb)
        return self.open_file(result, add_to_playlist=True)

    def play_playlist_index(self, index: int, start_time: Optional[float] = None) -> None:
        items = self.playlist.get_items()
        if not (0 <= index < len(items)):
            return
        self.playlist.set_current_index(index)
        self._play_source(items[index].path, start_time=start_time)

    def _play_source(self, source: str, start_time: Optional[float] = None) -> None:
        self._save_current_position()
        self._save_current_per_file_settings()
        self.clear_ab_loop()

        self._current_source = source
        self._pending_per_file_restore = True
        self.current_media_changed.emit(source)

        resume_pos = 0.0
        if start_time is not None:
            resume_pos = max(0.0, float(start_time))
        elif not is_stream_url(source):
            mode = str(self.settings.get("playback.resume_mode", "ask_or_resume"))
            saved = self.history.get_resume_position(source)
            if saved >= 3.0:
                if mode == "resume":
                    resume_pos = saved
                elif mode == "ask_or_resume":
                    resume_pos = saved
                    self.resume_prompt_requested.emit(source, saved)

        self.engine.load(source, start_time=resume_pos)
        if resume_pos >= 3.0:
            self.osd_message.emit(f"Resumed at {self._format_time(resume_pos)}")

    def toggle_play_pause(self) -> None:
        state = self.engine.get_state()
        if state == PlaybackState.STOPPED and self._current_source:
            self._play_source(self._current_source, start_time=0.0)
            return
        if state == PlaybackState.STOPPED and self.playlist.get_items():
            idx = self.playlist.current_index
            self.play_playlist_index(idx if idx >= 0 else 0)
            return
        self.engine.toggle_pause()
        self.osd_message.emit("Paused" if self.engine.get_state() == PlaybackState.PAUSED else "Playing")

    def stop(self) -> None:
        self._save_current_position()
        self._save_current_per_file_settings()
        self.clear_ab_loop()
        self._resume_timer.stop()
        self.engine.stop()
        self.osd_message.emit("Stopped")

    def next_item(self, manual: bool = True) -> None:
        nxt = self.playlist.next_index(manual=manual)
        if nxt is not None:
            self.play_playlist_index(nxt)

    def previous_item(self) -> None:
        if self.engine.get_position() > 4.0:
            self.engine.seek(0.0)
            self.osd_message.emit("Restarted")
            return
        prev = self.playlist.previous_index()
        if prev is not None:
            self.play_playlist_index(prev)

    def seek_forward(self, long_seek: bool = False) -> None:
        key = "playback.long_seek_seconds" if long_seek else "playback.seek_interval_seconds"
        sec = float(self.settings.get(key, 30 if long_seek else 5))
        self.engine.seek_relative(sec)
        self.osd_message.emit(f"Seek +{int(sec)}s")

    def seek_backward(self, long_seek: bool = False) -> None:
        key = "playback.long_seek_seconds" if long_seek else "playback.seek_interval_seconds"
        sec = float(self.settings.get(key, 30 if long_seek else 5))
        self.engine.seek_relative(-sec)
        self.osd_message.emit(f"Seek -{int(sec)}s")

    def set_speed(self, speed: float) -> None:
        clamped = round(max(0.25, min(4.0, float(speed))), 2)
        self.engine.set_speed(clamped)
        if bool(self.settings.get("playback.remember_speed", True)):
            self.settings.set("playback.default_speed", clamped)
        self.speed_changed.emit(clamped)
        self.osd_message.emit(f"Speed: {clamped:.2f}x")

    def step_speed(self, direction: int) -> float:
        cur = self.engine.get_speed()
        if direction > 0:
            for s in PLAYBACK_SPEEDS:
                if s > cur + 0.01:
                    self.set_speed(s)
                    return s
            self.set_speed(PLAYBACK_SPEEDS[-1])
            return PLAYBACK_SPEEDS[-1]
        for s in reversed(PLAYBACK_SPEEDS):
            if s < cur - 0.01:
                self.set_speed(s)
                return s
        self.set_speed(PLAYBACK_SPEEDS[0])
        return PLAYBACK_SPEEDS[0]

    def reset_speed(self) -> None:
        self.set_speed(1.0)

    def toggle_ab_loop(self) -> None:
        pos = self.engine.get_position()
        if self._ab_a is None:
            self._ab_a = pos
            self.ab_loop_changed.emit(self._ab_a, self._ab_b)
            self.osd_message.emit(f"A-B Loop: Point A set ({self._format_time(pos)})")
        elif self._ab_b is None:
            if pos <= self._ab_a + 0.2:
                self.osd_message.emit("Point B must be after Point A")
                return
            self._ab_b = pos
            self.ab_loop_changed.emit(self._ab_a, self._ab_b)
            self.osd_message.emit(
                f"A-B Loop active: {self._format_time(self._ab_a)} -> {self._format_time(self._ab_b)}"
            )
            self.engine.seek(self._ab_a)
        else:
            self.clear_ab_loop()
            self.osd_message.emit("A-B Loop cleared")

    def clear_ab_loop(self) -> None:
        self._ab_a = None
        self._ab_b = None
        self.ab_loop_changed.emit(None, None)

    def capture_screenshot(self) -> Optional[str]:
        if not self._current_source:
            self.osd_message.emit("No active video frame to capture")
            return None
        folder_cfg = str(self.settings.get("playback.screenshot_dir", "")).strip()
        if folder_cfg:
            out_dir = Path(folder_cfg)
        else:
            pics = Path.home() / "Pictures" / "SK Player Screenshots"
            out_dir = pics if pics.parent.exists() else (get_data_dir() / "screenshots")
        out_dir.mkdir(parents=True, exist_ok=True)

        fmt = str(self.settings.get("playback.screenshot_format", "png")).lower()
        if fmt not in ("png", "jpg"):
            fmt = "png"
        template = str(self.settings.get("playback.screenshot_template", "SKPlayer_%Y%m%d_%H%M%S"))
        stem = datetime.now().strftime(template)
        target = out_dir / f"{stem}.{fmt}"
        counter = 1
        while target.exists():
            target = out_dir / f"{stem}_{counter}.{fmt}"
            counter += 1

        if self.engine.take_screenshot(str(target)):
            self.screenshot_saved.emit(str(target))
            self.osd_message.emit(f"Screenshot saved: {target.name}")
            return str(target)
        return None

    def add_bookmark(self, label: Optional[str] = None) -> None:
        if not self._current_source:
            return
        pos = self.engine.get_position()
        bm = self.history.add_bookmark(self._current_source, pos, label=label)
        self.osd_message.emit(f"Bookmarked: {bm.label}")

    def jump_to_chapter(self, chapter_time: float) -> None:
        self.engine.seek(chapter_time, exact=True)

    def _on_state_changed(self, state: PlaybackState) -> None:
        if state == PlaybackState.PLAYING:
            self._resume_timer.start()
        elif state in (PlaybackState.PAUSED, PlaybackState.STOPPED, PlaybackState.ERROR):
            self._resume_timer.stop()
            if state == PlaybackState.PAUSED:
                self._save_current_position()

    def _on_position_changed(self, pos: float) -> None:
        if self._ab_a is not None and self._ab_b is not None and pos >= self._ab_b:
            self.engine.seek(self._ab_a, exact=True)

    def _on_duration_changed(self, duration: float) -> None:
        if self._current_source and duration > 0:
            self.playlist.update_item_duration(self._current_source, duration)

    def _on_media_loaded(self, source: str) -> None:
        dur = self.engine.get_duration()
        self.history.record_play(source, duration=dur)

        for sub_path in self.subtitles.auto_detect_folder_subtitles(source):
            self.engine.add_subtitle_file(str(sub_path), select=False)

        if self._pending_per_file_restore:
            self._pending_per_file_restore = False
            self._restore_per_file_settings(source)

    def _on_media_ended(self, reason: str) -> None:
        self._resume_timer.stop()
        if reason == "eof":
            if self._current_source:
                self.history.clear_resume_position(self._current_source)
            if bool(self.settings.get("playback.auto_play_next", True)):
                nxt = self.playlist.next_index(manual=False)
                if nxt is not None:
                    self.play_playlist_index(nxt)

    def _save_current_position(self) -> None:
        if self._current_source and not is_stream_url(self._current_source):
            self.history.save_resume_position(
                self._current_source,
                self.engine.get_position(),
                self.engine.get_duration(),
            )

    def _save_current_per_file_settings(self) -> None:
        if not self._current_source or is_stream_url(self._current_source):
            return
        tracks = self.engine.get_tracks()
        aid = next((t.track_id for t in tracks if t.track_type == "audio" and t.selected), -1)
        sid = next((t.track_id for t in tracks if t.track_type == "sub" and t.selected), -1)
        self.history.save_per_file_settings(
            self._current_source,
            {
                "speed": self.engine.get_speed(),
                "audio_track_id": aid,
                "subtitle_track_id": sid,
                "subtitle_file": self.subtitles.last_external_sub_path,
                "subtitle_delay": float(self.settings.get("subtitles.delay", 0.0)),
                "audio_delay": float(self.settings.get("audio.audio_delay", 0.0)),
                "aspect_ratio": str(self.settings.get("video.aspect_ratio", "auto")),
                "brightness": int(self.settings.get("video.brightness", 0)),
                "contrast": int(self.settings.get("video.contrast", 0)),
                "saturation": int(self.settings.get("video.saturation", 0)),
                "gamma": int(self.settings.get("video.gamma", 0)),
                "hue": int(self.settings.get("video.hue", 0)),
                "rotation": int(self.settings.get("video.rotation", 0)),
            },
        )

    def _restore_per_file_settings(self, source: str) -> None:
        saved = self.history.get_per_file_settings(source)
        if not saved:
            return
        if bool(self.settings.get("playback.remember_audio_track", True)) and saved.get("audio_track_id", -1) > 0:
            self.engine.set_audio_track(int(saved["audio_track_id"]))
        if bool(self.settings.get("playback.remember_subtitle_track", True)):
            ext_sub = saved.get("subtitle_file", "")
            if ext_sub and Path(ext_sub).exists():
                self.subtitles.load_external_subtitle(ext_sub, select=True)
            elif saved.get("subtitle_track_id", -1) > 0:
                self.engine.set_subtitle_track(int(saved["subtitle_track_id"]))
        if bool(self.settings.get("playback.remember_per_file_video", True)):
            self.engine.set_video_adjustments(
                brightness=int(saved.get("brightness", 0)),
                contrast=int(saved.get("contrast", 0)),
                saturation=int(saved.get("saturation", 0)),
                gamma=int(saved.get("gamma", 0)),
                hue=int(saved.get("hue", 0)),
            )
            self.engine.set_aspect_ratio(str(saved.get("aspect_ratio", "auto")))
            self.engine.set_video_rotation(int(saved.get("rotation", 0)))

    def shutdown(self) -> None:
        self._save_current_position()
        self._save_current_per_file_settings()
        self._resume_timer.stop()

    @staticmethod
    def _format_time(seconds: float) -> str:
        s = max(0, int(seconds))
        h, rem = divmod(s, 3600)
        m, sec = divmod(rem, 60)
        return f"{h:d}:{m:02d}:{sec:02d}" if h else f"{m:02d}:{sec:02d}"
