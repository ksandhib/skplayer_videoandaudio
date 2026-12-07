"""Video adjustments, aspect ratio, zoom, crop, rotation, and hardware decoding control."""

from __future__ import annotations

from typing import Optional

from PySide6.QtCore import QObject, Signal

from sk_player.core.settings_manager import SettingsManager
from sk_player.media.engine_base import MediaEngine

ASPECT_RATIOS = ["auto", "original", "16:9", "4:3", "21:9", "1:1"]
CROP_PRESETS = ["none", "16:9", "16:10", "4:3", "2.35:1", "1:1"]
ROTATIONS = [0, 90, 180, 270]


class VideoSettingsManager(QObject):
    """Coordinates color adjustments, geometry transforms, filters, and hwdec."""

    video_changed = Signal()

    def __init__(
        self,
        engine: MediaEngine,
        settings: SettingsManager,
        parent: Optional[QObject] = None,
    ) -> None:
        super().__init__(parent)
        self.engine = engine
        self.settings = settings
        self.apply_from_settings()

    def apply_from_settings(self) -> None:
        self.engine.set_hwdec(str(self.settings.get("video.hwdec_mode", "auto")))
        self.engine.set_video_adjustments(
            brightness=int(self.settings.get("video.brightness", 0)),
            contrast=int(self.settings.get("video.contrast", 0)),
            saturation=int(self.settings.get("video.saturation", 0)),
            gamma=int(self.settings.get("video.gamma", 0)),
            hue=int(self.settings.get("video.hue", 0)),
        )
        self.engine.set_aspect_ratio(str(self.settings.get("video.aspect_ratio", "auto")))
        self._apply_zoom_mode(str(self.settings.get("video.zoom_mode", "fit")))
        self.engine.set_video_crop(str(self.settings.get("video.crop", "none")))
        self.engine.set_video_rotation(int(self.settings.get("video.rotation", 0)))
        self.engine.set_deinterlace(bool(self.settings.get("video.deinterlace", False)))
        self._apply_filters()

    def _apply_zoom_mode(self, mode: str) -> None:
        custom_zoom = float(self.settings.get("video.custom_zoom", 0.0))
        if mode == "fit":
            self.engine.set_video_zoom(0.0, 0.0)
        elif mode == "fill":
            self.engine.set_video_zoom(0.0, 1.0)
        elif mode == "original":
            self.engine.set_video_zoom(0.0, 0.0)
        else:
            self.engine.set_video_zoom(custom_zoom, 0.0)

    def _apply_filters(self) -> None:
        self.engine.apply_video_filters(
            flip_horizontal=bool(self.settings.get("video.flip_horizontal", False)),
            flip_vertical=bool(self.settings.get("video.flip_vertical", False)),
            sharpness=float(self.settings.get("video.sharpness", 0.0)),
        )

    def _persist(self) -> bool:
        return bool(self.settings.get("video.persist_adjustments", True))

    def set_color_adjustment(self, name: str, value: int) -> None:
        if name not in ("brightness", "contrast", "saturation", "gamma", "hue"):
            return
        clamped = max(-100, min(100, int(value)))
        self.settings.set(f"video.{name}", clamped, save_now=self._persist())
        self.engine.set_video_adjustments(
            brightness=int(self.settings.get("video.brightness", 0)),
            contrast=int(self.settings.get("video.contrast", 0)),
            saturation=int(self.settings.get("video.saturation", 0)),
            gamma=int(self.settings.get("video.gamma", 0)),
            hue=int(self.settings.get("video.hue", 0)),
        )
        self.video_changed.emit()

    def set_sharpness(self, sharpness: float) -> None:
        val = round(max(0.0, min(2.0, float(sharpness))), 2)
        self.settings.set("video.sharpness", val, save_now=self._persist())
        self._apply_filters()
        self.video_changed.emit()

    def set_aspect_ratio(self, ratio: str) -> None:
        self.settings.set("video.aspect_ratio", ratio, save_now=self._persist())
        self.engine.set_aspect_ratio(ratio)
        self.video_changed.emit()

    def cycle_aspect_ratio(self) -> str:
        cur = str(self.settings.get("video.aspect_ratio", "auto"))
        idx = (ASPECT_RATIOS.index(cur) + 1) % len(ASPECT_RATIOS) if cur in ASPECT_RATIOS else 0
        nxt = ASPECT_RATIOS[idx]
        self.set_aspect_ratio(nxt)
        return nxt

    def set_zoom_mode(self, mode: str) -> None:
        self.settings.set("video.zoom_mode", mode, save_now=self._persist())
        self._apply_zoom_mode(mode)
        self.video_changed.emit()

    def set_custom_zoom(self, zoom: float) -> None:
        val = round(max(-1.0, min(2.5, float(zoom))), 2)
        self.settings.set("video.custom_zoom", val, save_now=False)
        self.settings.set("video.zoom_mode", "custom", save_now=self._persist())
        self.engine.set_video_zoom(val, 0.0)
        self.video_changed.emit()

    def zoom_step(self, delta: float) -> float:
        cur = float(self.settings.get("video.custom_zoom", 0.0))
        nxt = round(max(-1.0, min(2.5, cur + delta)), 2)
        self.set_custom_zoom(nxt)
        return nxt

    def set_crop(self, crop: str) -> None:
        self.settings.set("video.crop", crop, save_now=self._persist())
        self.engine.set_video_crop(crop)
        self.video_changed.emit()

    def cycle_crop(self) -> str:
        cur = str(self.settings.get("video.crop", "none"))
        idx = (CROP_PRESETS.index(cur) + 1) % len(CROP_PRESETS) if cur in CROP_PRESETS else 0
        nxt = CROP_PRESETS[idx]
        self.set_crop(nxt)
        return nxt

    def set_rotation(self, degrees: int) -> None:
        deg = int(degrees) % 360
        self.settings.set("video.rotation", deg, save_now=self._persist())
        self.engine.set_video_rotation(deg)
        self.video_changed.emit()

    def set_flip(self, horizontal: Optional[bool] = None, vertical: Optional[bool] = None) -> None:
        if horizontal is not None:
            self.settings.set("video.flip_horizontal", bool(horizontal), save_now=self._persist())
        if vertical is not None:
            self.settings.set("video.flip_vertical", bool(vertical), save_now=self._persist())
        self._apply_filters()
        self.video_changed.emit()

    def set_deinterlace(self, enabled: bool) -> None:
        self.settings.set("video.deinterlace", bool(enabled), save_now=self._persist())
        self.engine.set_deinterlace(bool(enabled))
        self.video_changed.emit()

    def set_hwdec_mode(self, mode: str) -> None:
        self.settings.set("video.hwdec_mode", mode)
        self.engine.set_hwdec(mode)
        self.video_changed.emit()

    def reset_all(self) -> None:
        defaults = {
            "brightness": 0,
            "contrast": 0,
            "saturation": 0,
            "gamma": 0,
            "hue": 0,
            "sharpness": 0.0,
            "aspect_ratio": "auto",
            "zoom_mode": "fit",
            "custom_zoom": 0.0,
            "crop": "none",
            "rotation": 0,
            "flip_horizontal": False,
            "flip_vertical": False,
            "deinterlace": False,
        }
        for k, v in defaults.items():
            self.settings.set(f"video.{k}", v, save_now=False)
        self.settings.save()
        self.apply_from_settings()
        self.video_changed.emit()
