"""Persistent JSON settings manager for SK Player."""

from __future__ import annotations

import copy
import json
from pathlib import Path
from typing import Any, Dict, Optional

from PySide6.QtCore import QObject, Signal

from sk_player.core.branding import get_data_dir
from sk_player.core.logging_service import get_logger

logger = get_logger("settings")

DEFAULT_SETTINGS: Dict[str, Any] = {
    "general": {
        "language": "en",
        "startup_behavior": "player",
        "default_window_width": 1080,
        "default_window_height": 640,
        "remember_window_position": True,
        "window_geometry": None,
        "remember_last_position": True,
        "restore_fullscreen_state": False,
        "check_updates_on_startup": False,
    },
    "playback": {
        "default_speed": 1.0,
        "remember_speed": True,
        "seek_interval_seconds": 5,
        "long_seek_seconds": 30,
        "auto_play_next": True,
        "resume_mode": "ask_or_resume",
        "repeat_mode": "off",
        "shuffle": False,
        "remember_audio_track": True,
        "remember_subtitle_track": True,
        "remember_per_file_video": True,
        "idle_behavior": "branding",
        "screenshot_dir": "",
        "screenshot_format": "png",
        "screenshot_template": "SKPlayer_%Y%m%d_%H%M%S",
    },
    "audio": {
        "default_volume": 100,
        "muted": False,
        "output_device": "auto",
        "audio_delay": 0.0,
        "channel_mode": "stereo",
        "equalizer_enabled": False,
        "equalizer_preset": "Flat",
        "equalizer_preamp": 0.0,
        "equalizer_bands": [0.0] * 10,
    },
    "video": {
        "hwdec_mode": "auto",
        "vo_backend": "gpu",
        "aspect_ratio": "auto",
        "zoom_mode": "fit",
        "custom_zoom": 0.0,
        "crop": "none",
        "rotation": 0,
        "flip_horizontal": False,
        "flip_vertical": False,
        "deinterlace": False,
        "brightness": 0,
        "contrast": 0,
        "saturation": 0,
        "gamma": 0,
        "hue": 0,
        "sharpness": 0.0,
        "persist_adjustments": True,
    },
    "subtitles": {
        "enabled": True,
        "default_language": "en,eng",
        "auto_load_folder": True,
        "font": "Segoe UI",
        "font_size": 44,
        "color": "#FFFFFF",
        "outline_size": 2,
        "shadow_offset": 1,
        "background_color": "#000000",
        "background_alpha": 0,
        "position": 100,
        "alignment": "bottom",
        "delay": 0.0,
        "encoding": "auto",
    },
    "interface": {
        "theme": "vlc_light",
        "accent_color": "#0078D4",
        "ui_scale": 1.0,
        "animations": True,
        "sidebar_collapsed": False,
        "playlist_visible": False,
        "docked_playlist": True,
        "minimal_interface": False,
        "show_status_bar": True,
        "always_on_top": False,
        "osd_duration_ms": 1800,
        "fullscreen_hide_ms": 2500,
        "hover_preview_enabled": True,
    },
    "keyboard": {
        "shortcuts": {
            "play_pause": "Space",
            "fullscreen": "F",
            "exit_fullscreen": "Escape",
            "open_file": "Ctrl+O",
            "open_folder": "Ctrl+Shift+O",
            "toggle_playlist": "Ctrl+P",
            "open_stream": "Ctrl+L",
            "media_info": "Ctrl+E",
            "screenshot": "Ctrl+S",
            "mute": "Ctrl+M",
            "volume_up": "Ctrl+Up",
            "volume_down": "Ctrl+Down",
            "seek_backward": "Left",
            "seek_forward": "Right",
            "prev_item_alt": "Shift+Left",
            "next_item_alt": "Shift+Right",
            "prev_playlist": "PgUp",
            "next_playlist": "PgDown",
            "speed_down": "[",
            "speed_up": "]",
            "speed_reset": "Backspace",
            "next_item": "N",
            "prev_item": "P",
            "repeat": "R",
            "subtitle_toggle": "T",
            "subtitle_delay_down": "G",
            "subtitle_delay_up": "H",
            "audio_track": "A",
            "aspect_cycle": "Z",
            "crop_cycle": "C",
            "video_settings": "B",
            "quit": "Q",
            "frame_step": ".",
            "frame_back_step": ",",
            "ab_loop": "L",
            "mini_player": "Ctrl+Shift+M",
        }
    },
    "mouse": {
        "double_click": "fullscreen",
        "wheel": "volume",
        "middle_click": "play_pause",
        "right_click": "context_menu",
        "gesture_seek": False,
    },
    "library": {
        "auto_scan_on_startup": True,
        "watch_folders": True,
        "generate_thumbnails": True,
        "duplicate_detection": True,
        "last_scan_timestamp": None,
    },
    "privacy": {
        "record_history": True,
        "private_mode": False,
    },
    "advanced": {
        "cache_secs": 30,
        "demuxer_max_bytes_mb": 150,
        "log_level": "INFO",
        "custom_cache_dir": "",
        "mpv_extra_options": "",
    },
}


def _deep_merge(base: Dict[str, Any], override: Dict[str, Any]) -> Dict[str, Any]:
    result = copy.deepcopy(base)
    for k, v in override.items():
        if isinstance(v, dict) and isinstance(result.get(k), dict):
            result[k] = _deep_merge(result[k], v)
        else:
            result[k] = copy.deepcopy(v)
    return result


class SettingsManager(QObject):
    """Thread-safe JSON-backed application settings store."""

    setting_changed = Signal(str, object)
    settings_reset = Signal()

    def __init__(self, settings_path: Optional[Path] = None, parent: Optional[QObject] = None) -> None:
        super().__init__(parent)
        self.path = settings_path or (get_data_dir() / "settings.json")
        self._data: Dict[str, Any] = copy.deepcopy(DEFAULT_SETTINGS)
        self.load()

    def load(self) -> None:
        if not self.path.exists():
            self.save()
            return
        try:
            raw = self.path.read_text(encoding="utf-8")
            parsed = json.loads(raw)
            if isinstance(parsed, dict):
                self._data = _deep_merge(DEFAULT_SETTINGS, parsed)
            else:
                logger.warning("Settings file root is not an object; restoring defaults.")
                self._data = copy.deepcopy(DEFAULT_SETTINGS)
        except Exception as exc:
            logger.error("Failed to load settings from %s: %s", self.path, exc)
            self._data = copy.deepcopy(DEFAULT_SETTINGS)

    def save(self) -> None:
        try:
            self.path.parent.mkdir(parents=True, exist_ok=True)
            tmp_path = self.path.with_suffix(".json.tmp")
            tmp_path.write_text(json.dumps(self._data, indent=2, ensure_ascii=False), encoding="utf-8")
            tmp_path.replace(self.path)
        except Exception as exc:
            logger.error("Failed to save settings to %s: %s", self.path, exc)

    def get(self, key: str, default: Any = None) -> Any:
        parts = key.split(".")
        cur: Any = self._data
        for part in parts:
            if not isinstance(cur, dict) or part not in cur:
                return default
            cur = cur[part]
        return cur

    def set(self, key: str, value: Any, save_now: bool = True) -> None:
        parts = key.split(".")
        cur: Any = self._data
        for part in parts[:-1]:
            if part not in cur or not isinstance(cur[part], dict):
                cur[part] = {}
            cur = cur[part]
        old = cur.get(parts[-1], object())
        cur[parts[-1]] = value
        if old != value:
            self.setting_changed.emit(key, value)
        if save_now:
            self.save()

    def get_section(self, section: str) -> Dict[str, Any]:
        val = self._data.get(section, {})
        return copy.deepcopy(val) if isinstance(val, dict) else {}

    def reset_all(self) -> None:
        self._data = copy.deepcopy(DEFAULT_SETTINGS)
        self.save()
        self.settings_reset.emit()

    def reset_section(self, section: str) -> None:
        if section in DEFAULT_SETTINGS:
            self._data[section] = copy.deepcopy(DEFAULT_SETTINGS[section])
            self.save()
            self.setting_changed.emit(section, self._data[section])

    def all_data(self) -> Dict[str, Any]:
        return copy.deepcopy(self._data)
