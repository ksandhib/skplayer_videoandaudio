"""libmpv backend implementation for SK Player."""

from __future__ import annotations

import os
import queue
import sys
from pathlib import Path
from typing import Any, List, Optional

from PySide6.QtCore import QObject, QTimer

from sk_player.core.branding import get_app_root, get_executable_dir
from sk_player.core.logging_service import get_logger
from sk_player.media.engine_base import (
    AudioDevice,
    ChapterInfo,
    MediaDiagnostics,
    MediaEngine,
    MediaEngineError,
    MediaTrack,
    PlaybackState,
)
from sk_player.media.formats import is_stream_url

logger = get_logger("mpv_engine")

EQ_BAND_FREQUENCIES = [31, 62, 125, 250, 500, 1000, 2000, 4000, 8000, 16000]


def prepare_mpv_dll_environment() -> Optional[Path]:
    """Locate libmpv-2.dll / mpv-2.dll and add its directory to PATH and DLL search."""
    candidates = [
        get_executable_dir(),
        get_executable_dir() / "mpv",
        get_app_root(),
        get_app_root() / "third_party" / "mpv",
        get_app_root() / "mpv",
    ]
    dll_names = ("libmpv-2.dll", "mpv-2.dll", "mpv-1.dll")
    for folder in candidates:
        if not folder.exists():
            continue
        for name in dll_names:
            candidate = folder / name
            if candidate.exists():
                folder_str = str(folder)
                if folder_str not in os.environ.get("PATH", ""):
                    os.environ["PATH"] = folder_str + os.pathsep + os.environ.get("PATH", "")
                if hasattr(os, "add_dll_directory"):
                    try:
                        os.add_dll_directory(folder_str)
                    except OSError:
                        pass
                logger.info("Found media engine DLL: %s", candidate)
                return candidate
    return None


def is_libmpv_available() -> bool:
    """Return True if libmpv DLL can be located and python-mpv imports cleanly."""
    prepare_mpv_dll_environment()
    try:
        import mpv  # noqa: F401
        return True
    except Exception:
        return False


def _rgba_to_mpv_argb(hex_rgb: str, alpha_0_255: int = 255) -> str:
    cleaned = hex_rgb.strip().lstrip("#")
    if len(cleaned) != 6:
        cleaned = "FFFFFF"
    alpha = max(0, min(255, int(alpha_0_255)))
    return f"#{alpha:02X}{cleaned.upper()}"


class MpvMediaEngine(MediaEngine):
    """MediaEngine implementation backed by libmpv via python-mpv."""

    def __init__(self, window_id: Optional[int] = None, parent: Optional[QObject] = None) -> None:
        super().__init__(parent)
        self._mpv = None
        self._mpv_mod = None
        self._state = PlaybackState.STOPPED
        self._current_source = ""
        self._duration = 0.0
        self._position = 0.0
        self._hwdec_requested = "auto-safe"
        self._stopping_manually = False
        self._last_error_msg = ""
        self._cached_tracks: List[MediaTrack] = []
        self._cached_chapters: List[ChapterInfo] = []
        self._event_queue: queue.SimpleQueue = queue.SimpleQueue()

        self._pump_timer = QTimer(self)
        self._pump_timer.setInterval(20)
        self._pump_timer.timeout.connect(self._drain_event_queue)
        self._pump_timer.start()

        self._diag_timer = QTimer(self)
        self._diag_timer.setInterval(750)
        self._diag_timer.timeout.connect(self._emit_diagnostics)

        self._init_mpv(window_id)

    def _init_mpv(self, window_id: Optional[int]) -> None:
        prepare_mpv_dll_environment()
        try:
            import mpv as mpv_mod
            self._mpv_mod = mpv_mod
        except OSError as exc:
            raise MediaEngineError(
                "libmpv-2.dll was not found. Ensure third_party/mpv/libmpv-2.dll or bundled DLL is present."
            ) from exc
        except Exception as exc:
            raise MediaEngineError(f"Failed to import python-mpv: {exc}") from exc

        kwargs: dict[str, Any] = {
            "wid": str(int(window_id)) if window_id else None,
            "vo": "gpu" if window_id else "null",
            "gpu_context": "d3d11" if (window_id and sys.platform == "win32") else "auto",
            "hwdec": "auto-safe",
            "keep_open": "yes",
            "idle": "yes",
            "osc": False,
            "osd_level": 0,
            "input_default_bindings": False,
            "input_vo_keyboard": False,
            "cursor_autohide": "no",
            "volume_max": 400,
            "sub_auto": "fuzzy",
            "screenshot_format": "png",
            "log_handler": self._mpv_log_handler,
        }
        kwargs = {k: v for k, v in kwargs.items() if v is not None}

        try:
            self._mpv = self._mpv_mod.MPV(**kwargs)
        except Exception as exc:
            logger.warning("Primary MPV init failed (%s), retrying with auto gpu-context...", exc)
            kwargs["gpu_context"] = "auto"
            kwargs["hwdec"] = "no"
            try:
                self._mpv = self._mpv_mod.MPV(**kwargs)
            except Exception as exc2:
                raise MediaEngineError(f"Could not initialize libmpv: {exc2}") from exc2

        self._register_observers()

    def _mpv_log_handler(self, loglevel: str, component: str, message: str) -> None:
        msg = message.strip()
        if not msg:
            return
        if loglevel in ("fatal", "error"):
            logger.error("[mpv:%s] %s", component, msg)
            if "Failed to open" in msg or "Cannot open" in msg or "Failed to recognize" in msg:
                self._last_error_msg = msg
        elif loglevel == "warn":
            logger.warning("[mpv:%s] %s", component, msg)

    def _register_observers(self) -> None:
        assert self._mpv is not None

        def observe(prop: str) -> None:
            @self._mpv.property_observer(prop)
            def _cb(_name, value):
                self._event_queue.put(("prop", prop, value))

        for prop_name in (
            "time-pos",
            "duration",
            "pause",
            "core-idle",
            "paused-for-cache",
            "demuxer-cache-duration",
            "track-list",
            "chapter-list",
            "eof-reached",
        ):
            observe(prop_name)

        @self._mpv.event_callback("file-loaded")
        def _on_loaded(_event):
            self._event_queue.put(("event", "file-loaded", None))

        @self._mpv.event_callback("end-file")
        def _on_end(event):
            reason = "eof"
            err = None
            try:
                ev = event.as_dict() if hasattr(event, "as_dict") else {}
                raw_reason = ev.get("reason", "")
                if isinstance(raw_reason, bytes):
                    raw_reason = raw_reason.decode("utf-8", errors="ignore")
                if raw_reason:
                    reason = str(raw_reason)
                err = ev.get("file_error")
            except Exception:
                pass
            self._event_queue.put(("event", "end-file", (reason, err)))

    def _drain_event_queue(self) -> None:
        while not self._event_queue.empty():
            try:
                kind, name, val = self._event_queue.get_nowait()
            except queue.Empty:
                break
            if kind == "prop":
                self._on_prop_changed(name, val)
            elif kind == "event":
                self._on_mpv_event(name, val)

    def _on_prop_changed(self, prop: str, value: Any) -> None:
        if prop == "time-pos":
            if value is not None:
                self._position = float(value)
                self.position_changed.emit(self._position)
        elif prop == "duration":
            if value is not None:
                self._duration = float(value)
                self.duration_changed.emit(self._duration)
        elif prop in ("pause", "core-idle", "paused-for-cache"):
            self._recompute_state()
        elif prop == "demuxer-cache-duration":
            cache_sec = float(value or 0.0)
            pct = 0.0
            if self._duration > 0:
                pct = min(100.0, ((self._position + cache_sec) / self._duration) * 100.0)
            self.buffer_changed.emit(cache_sec, pct)
        elif prop == "track-list":
            self._cached_tracks = self._parse_tracks(value)
            self.tracks_changed.emit(self._cached_tracks)
        elif prop == "chapter-list":
            self._cached_chapters = self._parse_chapters(value)
            self.chapters_changed.emit(self._cached_chapters)
        elif prop == "eof-reached":
            if value is True and self._current_source and not self._stopping_manually:
                self._set_state(PlaybackState.STOPPED)
                self.media_ended.emit("eof")

    def _on_mpv_event(self, event_name: str, payload: Any) -> None:
        if event_name == "file-loaded":
            self._last_error_msg = ""
            self._recompute_state()
            self._diag_timer.start()
            self.tracks_changed.emit(self.get_tracks())
            self.chapters_changed.emit(self.get_chapters())
            self._emit_diagnostics()
            self.media_loaded.emit(self._current_source)
        elif event_name == "end-file":
            reason, err = payload if isinstance(payload, tuple) else ("eof", None)
            if self._stopping_manually:
                self._stopping_manually = False
                self._diag_timer.stop()
                self._set_state(PlaybackState.STOPPED)
                return
            if "error" in str(reason).lower() or err:
                self._diag_timer.stop()
                self._set_state(PlaybackState.ERROR)
                detail = self._last_error_msg or f"mpv end-file reason={reason}, error={err}"
                user_msg = self._friendly_error_message(self._current_source, detail)
                self.error_occurred.emit(user_msg, str(detail))
                self.media_ended.emit("error")
            elif "eof" in str(reason).lower():
                self._diag_timer.stop()
                self._set_state(PlaybackState.STOPPED)
                self.media_ended.emit("eof")

    def _friendly_error_message(self, source: str, detail: str) -> str:
        if not source:
            return "Unable to play media."
        if is_stream_url(source):
            return f"Unable to open network stream:\n{source}\n\nPlease verify the URL and network connectivity."
        p = Path(source)
        if not p.exists():
            return f"Media file not found:\n{source}"
        if not os.access(p, os.R_OK):
            return f"Permission denied when reading media file:\n{source}"
        return f"Unable to decode or open media file:\n{p.name}\n\nThe file may be corrupted or use an unsupported codec."

    def _recompute_state(self) -> None:
        if not self._mpv or not self._current_source:
            self._set_state(PlaybackState.STOPPED)
            return
        try:
            paused_cache = bool(getattr(self._mpv, "paused_for_cache", False))
            if paused_cache:
                self._set_state(PlaybackState.BUFFERING)
                return
            paused = bool(getattr(self._mpv, "pause", False))
            if paused:
                self._set_state(PlaybackState.PAUSED)
            else:
                self._set_state(PlaybackState.PLAYING)
        except Exception:
            pass

    def _set_state(self, state: PlaybackState) -> None:
        if state != self._state:
            self._state = state
            self.playback_state_changed.emit(state)

    def attach_window(self, window_id: int) -> None:
        if self._mpv and window_id:
            try:
                self._mpv.wid = str(int(window_id))
                self._mpv.vo = "gpu"
            except Exception as exc:
                logger.warning("Failed to attach WID %s: %s", window_id, exc)

    def shutdown(self) -> None:
        self._pump_timer.stop()
        self._diag_timer.stop()
        if self._mpv is not None:
            mpv_obj = self._mpv
            self._mpv = None
            try:
                mpv_obj.command("stop")
            except Exception:
                pass
            try:
                mpv_obj.terminate()
            except Exception:
                pass

    def engine_name(self) -> str:
        return "libmpv"

    def engine_version(self) -> str:
        if not self._mpv:
            return "Unavailable"
        try:
            mpv_v = getattr(self._mpv, "mpv_version", "unknown")
            ff_v = getattr(self._mpv, "ffmpeg_version", "unknown")
            return f"{mpv_v} (FFmpeg {ff_v})"
        except Exception:
            return "libmpv"

    def supported_hwdec_modes(self) -> List[str]:
        return ["auto-safe", "d3d11va", "dxva2", "cuda", "no"]

    def load(self, source: str, start_time: float = 0.0) -> None:
        if not self._mpv:
            raise MediaEngineError("Media engine is not initialized.")
        self._last_error_msg = ""
        self._cached_tracks = []
        self._cached_chapters = []
        self._stopping_manually = False
        self._current_source = source
        self._position = max(0.0, float(start_time))
        self._duration = 0.0
        self._set_state(PlaybackState.LOADING)
        try:
            self._mpv.start = f"{max(0.0, float(start_time)):.3f}" if start_time > 0 else "none"
            self._mpv.pause = False
            self._mpv.play(source)
        except Exception as exc:
            self._set_state(PlaybackState.ERROR)
            self.error_occurred.emit(self._friendly_error_message(source, str(exc)), str(exc))

    def play(self) -> None:
        if self._mpv:
            self._mpv.pause = False
            self._recompute_state()

    def pause(self) -> None:
        if self._mpv:
            self._mpv.pause = True
            self._recompute_state()

    def toggle_pause(self) -> None:
        if self._mpv:
            self._mpv.pause = not bool(self._mpv.pause)
            self._recompute_state()

    def stop(self) -> None:
        self._diag_timer.stop()
        if self._mpv:
            self._stopping_manually = True
            self._current_source = ""
            self._position = 0.0
            self._duration = 0.0
            try:
                self._mpv.command("stop")
            except Exception:
                pass
            self._set_state(PlaybackState.STOPPED)
            self.position_changed.emit(0.0)
            self.duration_changed.emit(0.0)

    def seek(self, position_seconds: float, exact: bool = True) -> None:
        if not self._mpv or not self._current_source:
            return
        pos = max(0.0, float(position_seconds))
        if self._duration > 0:
            pos = min(pos, self._duration)
        try:
            mode = "absolute+exact" if exact else "absolute+keyframes"
            self._mpv.seek(pos, reference=mode)
        except Exception as exc:
            logger.debug("Seek error: %s", exc)

    def seek_relative(self, delta_seconds: float) -> None:
        if not self._mpv or not self._current_source:
            return
        try:
            self._mpv.seek(float(delta_seconds), reference="relative")
        except Exception as exc:
            logger.debug("Relative seek error: %s", exc)

    def frame_step(self) -> None:
        if self._mpv and self._current_source:
            try:
                self._mpv.command("frame-step")
                self._recompute_state()
            except Exception as exc:
                logger.debug("Frame step error: %s", exc)

    def frame_back_step(self) -> None:
        if self._mpv and self._current_source:
            try:
                self._mpv.command("frame-back-step")
                self._recompute_state()
            except Exception as exc:
                logger.debug("Frame back step error: %s", exc)

    def set_speed(self, speed: float) -> None:
        if self._mpv:
            self._mpv.speed = max(0.1, min(8.0, float(speed)))

    def get_speed(self) -> float:
        return float(getattr(self._mpv, "speed", 1.0) or 1.0) if self._mpv else 1.0

    def get_position(self) -> float:
        return self._position

    def get_duration(self) -> float:
        return self._duration

    def get_state(self) -> PlaybackState:
        return self._state

    def set_volume(self, volume: int) -> None:
        if self._mpv:
            self._mpv.volume = max(0, min(400, int(volume)))

    def get_volume(self) -> int:
        return int(round(float(getattr(self._mpv, "volume", 100) or 100))) if self._mpv else 100

    def set_muted(self, muted: bool) -> None:
        if self._mpv:
            self._mpv.mute = bool(muted)

    def is_muted(self) -> bool:
        return bool(getattr(self._mpv, "mute", False)) if self._mpv else False

    def set_audio_track(self, track_id: int) -> None:
        if self._mpv:
            self._mpv.aid = int(track_id) if track_id > 0 else "no"
            self.tracks_changed.emit(self.get_tracks())

    def set_audio_delay(self, delay_seconds: float) -> None:
        if self._mpv:
            self._mpv.audio_delay = float(delay_seconds)

    def get_audio_devices(self) -> List[AudioDevice]:
        if not self._mpv:
            return [AudioDevice(name="auto", description="Auto Select")]
        try:
            raw = getattr(self._mpv, "audio_device_list", []) or []
            return [
                AudioDevice(
                    name=str(d.get("name", "auto")),
                    description=str(d.get("description", d.get("name", "Audio Device"))),
                )
                for d in raw
            ]
        except Exception:
            return [AudioDevice(name="auto", description="Auto Select")]

    def set_audio_device(self, device_name: str) -> None:
        if self._mpv and device_name:
            try:
                self._mpv.audio_device = device_name
            except Exception as exc:
                self.error_occurred.emit(f"Could not switch audio device to {device_name}.", str(exc))

    def apply_audio_filters(
        self,
        channel_mode: str,
        eq_enabled: bool,
        eq_preamp: float,
        eq_bands: List[float],
    ) -> None:
        if not self._mpv:
            return
        filters: List[str] = []
        if channel_mode == "mono":
            filters.append("pan=mono|c0=0.5*c0+0.5*c1")
        elif channel_mode == "left":
            filters.append("pan=stereo|c0=c0|c1=c0")
        elif channel_mode == "right":
            filters.append("pan=stereo|c0=c1|c1=c1")

        if eq_enabled:
            if abs(eq_preamp) > 0.05:
                filters.append(f"volume={eq_preamp:.1f}dB")
            for freq, gain in zip(EQ_BAND_FREQUENCIES, eq_bands):
                if abs(gain) > 0.05:
                    clamped = max(-15.0, min(15.0, float(gain)))
                    filters.append(f"equalizer=f={freq}:t=q:w=1.2:g={clamped:.1f}")

        try:
            self._mpv.af = f"lavfi=[{','.join(filters)}]" if filters else ""
        except Exception as exc:
            logger.warning("Failed to apply audio filters (%s): %s", filters, exc)

    def set_subtitle_track(self, track_id: int) -> None:
        if self._mpv:
            self._mpv.sid = int(track_id) if track_id > 0 else "no"
            self.tracks_changed.emit(self.get_tracks())

    def set_subtitles_visible(self, visible: bool) -> None:
        if self._mpv:
            self._mpv.sub_visibility = bool(visible)

    def add_subtitle_file(self, path: str, select: bool = True) -> bool:
        if not self._mpv:
            return False
        if not Path(path).exists():
            self.error_occurred.emit(f"Subtitle file not found:\n{path}", "Missing subtitle file")
            return False
        try:
            self._mpv.sub_add(path, "select" if select else "auto")
            self.tracks_changed.emit(self.get_tracks())
            return True
        except Exception as exc:
            self.error_occurred.emit(f"Could not load subtitle file:\n{Path(path).name}", str(exc))
            return False

    def set_subtitle_delay(self, delay_seconds: float) -> None:
        if self._mpv:
            self._mpv.sub_delay = float(delay_seconds)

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
        if not self._mpv:
            return
        try:
            self._mpv.sub_font = font or "Segoe UI"
            self._mpv.sub_font_size = max(12, min(120, int(size)))
            self._mpv.sub_color = _rgba_to_mpv_argb(color, 255)
            self._mpv.sub_border_size = max(0, min(10, int(outline_size)))
            self._mpv.sub_shadow_offset = max(0, min(10, int(shadow_offset)))
            self._mpv.sub_back_color = _rgba_to_mpv_argb(back_color, back_alpha)
            self._mpv.sub_pos = max(0, min(150, int(pos)))
            self._mpv.sub_align_y = alignment if alignment in ("top", "center", "bottom") else "bottom"
            self._mpv.sub_codepage = encoding if encoding and encoding != "auto" else "auto"
        except Exception as exc:
            logger.warning("Failed to apply subtitle styling: %s", exc)

    def set_hwdec(self, mode: str) -> None:
        mapping = {
            "auto": "auto-safe",
            "enabled": "auto-safe",
            "disabled": "no",
            "d3d11va": "d3d11va",
            "dxva2": "dxva2",
            "cuda": "cuda",
            "auto-safe": "auto-safe",
            "no": "no",
        }
        target = mapping.get(mode, "auto-safe")
        self._hwdec_requested = target
        if self._mpv:
            try:
                self._mpv.hwdec = target
            except Exception as exc:
                logger.warning("Failed to set hwdec=%s, falling back to software: %s", target, exc)
                self._mpv.hwdec = "no"

    def set_video_adjustments(
        self,
        brightness: int,
        contrast: int,
        saturation: int,
        gamma: int,
        hue: int,
    ) -> None:
        if not self._mpv:
            return
        self._mpv.brightness = max(-100, min(100, int(brightness)))
        self._mpv.contrast = max(-100, min(100, int(contrast)))
        self._mpv.saturation = max(-100, min(100, int(saturation)))
        self._mpv.gamma = max(-100, min(100, int(gamma)))
        self._mpv.hue = max(-100, min(100, int(hue)))

    def set_aspect_ratio(self, ratio: str) -> None:
        if not self._mpv:
            return
        val = "no" if ratio in ("auto", "original", "") else ratio
        try:
            self._mpv.video_aspect_override = val
        except Exception as exc:
            logger.warning("Aspect ratio error (%s): %s", ratio, exc)

    def set_video_zoom(self, zoom: float, panscan: float = 0.0) -> None:
        if not self._mpv:
            return
        self._mpv.video_zoom = max(-2.0, min(3.0, float(zoom)))
        self._mpv.panscan = max(0.0, min(1.0, float(panscan)))

    def set_video_crop(self, crop: str) -> None:
        if not self._mpv:
            return
        try:
            self._mpv.video_crop = "" if crop in ("none", "auto", "") else crop
        except Exception as exc:
            logger.warning("Video crop error (%s): %s", crop, exc)

    def set_video_rotation(self, degrees: int) -> None:
        if self._mpv:
            self._mpv.video_rotate = int(degrees) % 360

    def set_deinterlace(self, enabled: bool) -> None:
        if self._mpv:
            self._mpv.deinterlace = "yes" if enabled else "no"

    def apply_video_filters(
        self,
        flip_horizontal: bool,
        flip_vertical: bool,
        sharpness: float,
    ) -> None:
        if not self._mpv:
            return
        filters: List[str] = []
        if flip_horizontal:
            filters.append("hflip")
        if flip_vertical:
            filters.append("vflip")
        if sharpness > 0.05:
            amount = min(2.0, float(sharpness))
            filters.append(f"unsharp=5:5:{amount:.2f}:5:5:0.0")
        try:
            self._mpv.vf = f"lavfi=[{','.join(filters)}]" if filters else ""
        except Exception as exc:
            logger.warning("Failed to apply video filters (%s): %s", filters, exc)

    def take_screenshot(self, output_path: str) -> bool:
        if not self._mpv or not self._current_source:
            return False
        out = Path(output_path)
        out.parent.mkdir(parents=True, exist_ok=True)
        try:
            fmt = "jpg" if out.suffix.lower() in (".jpg", ".jpeg") else "png"
            self._mpv.screenshot_format = fmt
            self._mpv.screenshot_to_file(str(out), "video")
            return out.exists()
        except Exception as exc:
            logger.error("Screenshot failed: %s", exc)
            self.error_occurred.emit("Failed to capture screenshot.", str(exc))
            return False

    def set_cache_settings(self, cache_secs: int, max_bytes_mb: int) -> None:
        if not self._mpv:
            return
        try:
            self._mpv.cache_secs = max(2, int(cache_secs))
            self._mpv.demuxer_max_bytes = f"{max(16, int(max_bytes_mb))}MiB"
        except Exception as exc:
            logger.debug("Cache settings warning: %s", exc)

    @staticmethod
    def _parse_tracks(raw: Any) -> List[MediaTrack]:
        tracks: List[MediaTrack] = []
        if not raw:
            return tracks
        try:
            for t in raw:
                tracks.append(
                    MediaTrack(
                        track_id=int(t.get("id", 0)),
                        track_type=str(t.get("type", "")),
                        title=str(t.get("title", "") or ""),
                        lang=str(t.get("lang", "") or ""),
                        codec=str(t.get("codec", "") or ""),
                        selected=bool(t.get("selected", False)),
                        external=bool(t.get("external", False)),
                        default=bool(t.get("default", False)),
                    )
                )
        except Exception:
            pass
        return tracks

    @staticmethod
    def _parse_chapters(raw: Any) -> List[ChapterInfo]:
        chapters: List[ChapterInfo] = []
        if not raw:
            return chapters
        try:
            for idx, ch in enumerate(raw):
                chapters.append(
                    ChapterInfo(
                        index=idx,
                        title=str(ch.get("title") or f"Chapter {idx + 1}"),
                        time=float(ch.get("time", 0.0) or 0.0),
                    )
                )
        except Exception:
            pass
        return chapters

    def get_tracks(self) -> List[MediaTrack]:
        if self._cached_tracks:
            return list(self._cached_tracks)
        if not self._mpv:
            return []
        try:
            raw = getattr(self._mpv, "track_list", []) or []
            self._cached_tracks = self._parse_tracks(raw)
        except Exception:
            pass
        return list(self._cached_tracks)

    def get_chapters(self) -> List[ChapterInfo]:
        if self._cached_chapters:
            return list(self._cached_chapters)
        if not self._mpv:
            return []
        try:
            raw = getattr(self._mpv, "chapter_list", []) or []
            self._cached_chapters = self._parse_chapters(raw)
        except Exception:
            pass
        return list(self._cached_chapters)

    def _safe_prop(self, name: str, default: Any = None) -> Any:
        if not self._mpv:
            return default
        try:
            val = getattr(self._mpv, name)
            return default if val is None else val
        except Exception:
            return default

    def get_diagnostics(self) -> MediaDiagnostics:
        audio_params = self._safe_prop("audio_params", {}) or {}
        if not isinstance(audio_params, dict):
            audio_params = {}
        metadata = self._safe_prop("metadata", {}) or {}
        if not isinstance(metadata, dict):
            metadata = {}

        file_size = int(self._safe_prop("file_size", 0) or 0)
        if file_size == 0 and self._current_source and not is_stream_url(self._current_source):
            try:
                file_size = Path(self._current_source).stat().st_size
            except OSError:
                file_size = 0

        hw_cur = str(self._safe_prop("hwdec_current", "") or "")
        return MediaDiagnostics(
            source=self._current_source,
            filename=Path(self._current_source).name if self._current_source and not is_stream_url(self._current_source) else self._current_source,
            container=str(self._safe_prop("file_format", "") or ""),
            file_size_bytes=file_size,
            duration=self._duration,
            video_codec=str(self._safe_prop("video_codec", "") or ""),
            audio_codec=str(self._safe_prop("audio_codec_name", "") or ""),
            width=int(self._safe_prop("width", 0) or 0),
            height=int(self._safe_prop("height", 0) or 0),
            fps=float(self._safe_prop("estimated_vf_fps", 0.0) or 0.0),
            video_bitrate=int(self._safe_prop("video_bitrate", 0) or 0),
            audio_bitrate=int(self._safe_prop("audio_bitrate", 0) or 0),
            audio_channels=int(audio_params.get("channel-count", 0) or 0),
            audio_sample_rate=int(audio_params.get("samplerate", 0) or 0),
            hwdec_active=hw_cur if hw_cur else "software",
            hwdec_requested=self._hwdec_requested,
            vo_driver=str(self._safe_prop("current_vo", "") or ""),
            cache_duration=float(self._safe_prop("demuxer_cache_duration", 0.0) or 0.0),
            metadata=metadata,
        )

    def _emit_diagnostics(self) -> None:
        if self._current_source:
            self.diagnostics_updated.emit(self.get_diagnostics())
