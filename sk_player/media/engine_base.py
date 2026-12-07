"""Backend-independent media engine abstraction for SK Player."""

from __future__ import annotations

from dataclasses import dataclass, field
from enum import Enum
from typing import Any, Dict, List, Optional

from PySide6.QtCore import QObject, Signal


class PlaybackState(str, Enum):
    STOPPED = "stopped"
    LOADING = "loading"
    PLAYING = "playing"
    PAUSED = "paused"
    BUFFERING = "buffering"
    ERROR = "error"


@dataclass(frozen=True)
class MediaTrack:
    track_id: int
    track_type: str
    title: str
    lang: str
    codec: str
    selected: bool = False
    external: bool = False
    default: bool = False

    @property
    def display_label(self) -> str:
        parts = [f"Track {self.track_id}"]
        if self.title:
            parts.append(self.title)
        if self.lang:
            parts.append(f"[{self.lang.upper()}]")
        if self.codec:
            parts.append(f"({self.codec})")
        if self.external:
            parts.append("(External)")
        return " - ".join(parts)


@dataclass(frozen=True)
class ChapterInfo:
    index: int
    title: str
    time: float


@dataclass(frozen=True)
class AudioDevice:
    name: str
    description: str


@dataclass
class MediaDiagnostics:
    source: str = ""
    filename: str = ""
    container: str = ""
    file_size_bytes: int = 0
    duration: float = 0.0
    video_codec: str = ""
    audio_codec: str = ""
    width: int = 0
    height: int = 0
    fps: float = 0.0
    video_bitrate: int = 0
    audio_bitrate: int = 0
    audio_channels: int = 0
    audio_sample_rate: int = 0
    hwdec_active: str = ""
    hwdec_requested: str = "auto"
    vo_driver: str = ""
    cache_duration: float = 0.0
    metadata: Dict[str, Any] = field(default_factory=dict)

    @property
    def resolution(self) -> str:
        if self.width > 0 and self.height > 0:
            return f"{self.width}x{self.height}"
        return "N/A"


class MediaEngineError(RuntimeError):
    """Raised when the media engine cannot initialize or perform a command."""


class MediaEngine(QObject):
    """Abstract media engine contract decoupling SK Player from libmpv."""

    playback_state_changed = Signal(object)
    position_changed = Signal(float)
    duration_changed = Signal(float)
    buffer_changed = Signal(float, float)
    tracks_changed = Signal(list)
    chapters_changed = Signal(list)
    media_loaded = Signal(str)
    media_ended = Signal(str)
    diagnostics_updated = Signal(object)
    error_occurred = Signal(str, str)

    def __init__(self, parent: Optional[QObject] = None) -> None:
        super().__init__(parent)

    def attach_window(self, window_id: int) -> None:
        raise NotImplementedError

    def shutdown(self) -> None:
        raise NotImplementedError

    def engine_name(self) -> str:
        raise NotImplementedError

    def engine_version(self) -> str:
        raise NotImplementedError

    def supported_hwdec_modes(self) -> List[str]:
        raise NotImplementedError

    def load(self, source: str, start_time: float = 0.0) -> None:
        raise NotImplementedError

    def play(self) -> None:
        raise NotImplementedError

    def pause(self) -> None:
        raise NotImplementedError

    def toggle_pause(self) -> None:
        raise NotImplementedError

    def stop(self) -> None:
        raise NotImplementedError

    def seek(self, position_seconds: float, exact: bool = True) -> None:
        raise NotImplementedError

    def seek_relative(self, delta_seconds: float) -> None:
        raise NotImplementedError

    def frame_step(self) -> None:
        raise NotImplementedError

    def frame_back_step(self) -> None:
        raise NotImplementedError

    def set_speed(self, speed: float) -> None:
        raise NotImplementedError

    def get_speed(self) -> float:
        raise NotImplementedError

    def get_position(self) -> float:
        raise NotImplementedError

    def get_duration(self) -> float:
        raise NotImplementedError

    def get_state(self) -> PlaybackState:
        raise NotImplementedError

    def set_volume(self, volume: int) -> None:
        raise NotImplementedError

    def get_volume(self) -> int:
        raise NotImplementedError

    def set_muted(self, muted: bool) -> None:
        raise NotImplementedError

    def is_muted(self) -> bool:
        raise NotImplementedError

    def set_audio_track(self, track_id: int) -> None:
        raise NotImplementedError

    def set_audio_delay(self, delay_seconds: float) -> None:
        raise NotImplementedError

    def get_audio_devices(self) -> List[AudioDevice]:
        raise NotImplementedError

    def set_audio_device(self, device_name: str) -> None:
        raise NotImplementedError

    def apply_audio_filters(
        self,
        channel_mode: str,
        eq_enabled: bool,
        eq_preamp: float,
        eq_bands: List[float],
    ) -> None:
        raise NotImplementedError

    def set_subtitle_track(self, track_id: int) -> None:
        raise NotImplementedError

    def set_subtitles_visible(self, visible: bool) -> None:
        raise NotImplementedError

    def add_subtitle_file(self, path: str, select: bool = True) -> bool:
        raise NotImplementedError

    def set_subtitle_delay(self, delay_seconds: float) -> None:
        raise NotImplementedError

    def apply_subtitle_style(
        self,
        font: str,
        size: int,
        color: str,
        outline_size: int,
        shadow_offset: int,
        back_color: str,
        back_alpha: int,
        pos: int,
        alignment: str,
        encoding: str,
    ) -> None:
        raise NotImplementedError

    def set_hwdec(self, mode: str) -> None:
        raise NotImplementedError

    def set_video_adjustments(
        self,
        brightness: int,
        contrast: int,
        saturation: int,
        gamma: int,
        hue: int,
    ) -> None:
        raise NotImplementedError

    def set_aspect_ratio(self, ratio: str) -> None:
        raise NotImplementedError

    def set_video_zoom(self, zoom: float, panscan: float = 0.0) -> None:
        raise NotImplementedError

    def set_video_crop(self, crop: str) -> None:
        raise NotImplementedError

    def set_video_rotation(self, degrees: int) -> None:
        raise NotImplementedError

    def set_deinterlace(self, enabled: bool) -> None:
        raise NotImplementedError

    def apply_video_filters(
        self,
        flip_horizontal: bool,
        flip_vertical: bool,
        sharpness: float,
    ) -> None:
        raise NotImplementedError

    def take_screenshot(self, output_path: str) -> bool:
        raise NotImplementedError

    def set_cache_settings(self, cache_secs: int, max_bytes_mb: int) -> None:
        raise NotImplementedError

    def get_tracks(self) -> List[MediaTrack]:
        raise NotImplementedError

    def get_chapters(self) -> List[ChapterInfo]:
        raise NotImplementedError

    def get_diagnostics(self) -> MediaDiagnostics:
        raise NotImplementedError
