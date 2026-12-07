"""Audio settings, equalizer presets, and channel control for SK Player."""

from __future__ import annotations

from typing import Dict, List, Optional

from PySide6.QtCore import QObject, Signal

from sk_player.core.settings_manager import SettingsManager
from sk_player.media.engine_base import AudioDevice, MediaEngine

EQ_FREQUENCIES = [31, 62, 125, 250, 500, 1000, 2000, 4000, 8000, 16000]

EQ_PRESETS: Dict[str, List[float]] = {
    "Flat": [0.0] * 10,
    "Rock": [4.5, 3.5, 2.0, 0.5, -1.0, -0.5, 1.5, 3.0, 4.0, 4.5],
    "Pop": [-1.5, -0.5, 1.5, 3.5, 4.0, 3.0, 1.0, -0.5, -1.0, -1.5],
    "Classical": [4.0, 3.0, 2.0, 1.0, -1.0, -1.0, 0.0, 2.0, 3.5, 4.0],
    "Jazz": [3.0, 2.0, 1.0, 2.0, -1.5, -1.5, 0.0, 1.5, 2.5, 3.5],
    "Movie": [3.5, 4.0, 2.0, 0.0, -0.5, 1.0, 2.5, 3.0, 2.0, 1.5],
    "Bass Boost": [7.5, 6.5, 5.0, 3.0, 1.0, 0.0, 0.0, 0.0, 0.0, 0.0],
    "Vocal": [-2.0, -2.0, -1.0, 1.5, 4.0, 4.5, 3.5, 1.5, 0.0, -1.0],
    "Custom": [0.0] * 10,
}


class AudioSettingsManager(QObject):
    """Coordinates audio volume (0%-400%), device selection, channel mode, sync, and 10-band EQ."""

    audio_changed = Signal()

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
        vol = int(self.settings.get("audio.default_volume", 100))
        muted = bool(self.settings.get("audio.muted", False))
        device = str(self.settings.get("audio.output_device", "auto"))
        delay = float(self.settings.get("audio.audio_delay", 0.0))

        self.engine.set_volume(vol)
        self.engine.set_muted(muted)
        if device:
            self.engine.set_audio_device(device)
        self.engine.set_audio_delay(delay)
        self._apply_filters()

    def _apply_filters(self) -> None:
        channel_mode = str(self.settings.get("audio.channel_mode", "stereo"))
        eq_enabled = bool(self.settings.get("audio.equalizer_enabled", False))
        eq_preamp = float(self.settings.get("audio.equalizer_preamp", 0.0))
        eq_bands = list(self.settings.get("audio.equalizer_bands", [0.0] * 10))
        if len(eq_bands) != 10:
            eq_bands = [0.0] * 10
        self.engine.apply_audio_filters(channel_mode, eq_enabled, eq_preamp, eq_bands)

    def set_volume(self, volume: int) -> None:
        clamped = max(0, min(400, int(volume)))
        self.engine.set_volume(clamped)
        self.settings.set("audio.default_volume", clamped)
        self.audio_changed.emit()

    def adjust_volume(self, delta: int) -> int:
        new_vol = max(0, min(400, self.engine.get_volume() + int(delta)))
        self.set_volume(new_vol)
        return new_vol

    def set_muted(self, muted: bool) -> None:
        self.engine.set_muted(bool(muted))
        self.settings.set("audio.muted", bool(muted))
        self.audio_changed.emit()

    def toggle_mute(self) -> bool:
        new_state = not self.engine.is_muted()
        self.set_muted(new_state)
        return new_state

    def set_audio_delay(self, delay_seconds: float) -> None:
        val = round(max(-10.0, min(10.0, float(delay_seconds))), 3)
        self.engine.set_audio_delay(val)
        self.settings.set("audio.audio_delay", val)
        self.audio_changed.emit()

    def set_channel_mode(self, mode: str) -> None:
        if mode not in ("stereo", "mono", "left", "right"):
            mode = "stereo"
        self.settings.set("audio.channel_mode", mode)
        self._apply_filters()
        self.audio_changed.emit()

    def get_devices(self) -> List[AudioDevice]:
        return self.engine.get_audio_devices()

    def set_device(self, device_name: str) -> None:
        self.engine.set_audio_device(device_name)
        self.settings.set("audio.output_device", device_name)
        self.audio_changed.emit()

    def set_equalizer_enabled(self, enabled: bool) -> None:
        self.settings.set("audio.equalizer_enabled", bool(enabled))
        self._apply_filters()
        self.audio_changed.emit()

    def set_preamp(self, preamp_db: float) -> None:
        val = round(max(-15.0, min(15.0, float(preamp_db))), 1)
        self.settings.set("audio.equalizer_preamp", val)
        self._apply_filters()
        self.audio_changed.emit()

    def apply_preset(self, preset_name: str) -> None:
        bands = list(EQ_PRESETS.get(preset_name, EQ_PRESETS["Flat"]))
        self.settings.set("audio.equalizer_preset", preset_name, save_now=False)
        self.settings.set("audio.equalizer_bands", bands)
        self._apply_filters()
        self.audio_changed.emit()

    def set_band(self, index: int, gain_db: float) -> None:
        if not (0 <= index < 10):
            return
        bands = list(self.settings.get("audio.equalizer_bands", [0.0] * 10))
        if len(bands) != 10:
            bands = [0.0] * 10
        bands[index] = round(max(-15.0, min(15.0, float(gain_db))), 1)
        self.settings.set("audio.equalizer_preset", "Custom", save_now=False)
        self.settings.set("audio.equalizer_bands", bands)
        self._apply_filters()
        self.audio_changed.emit()

    def set_bass_treble(self, bass_db: float, treble_db: float) -> None:
        bands = list(self.settings.get("audio.equalizer_bands", [0.0] * 10))
        if len(bands) != 10:
            bands = [0.0] * 10
        bass = round(max(-15.0, min(15.0, float(bass_db))), 1)
        treble = round(max(-15.0, min(15.0, float(treble_db))), 1)
        bands[0] = bass
        bands[1] = round(bass * 0.85, 1)
        bands[2] = round(bass * 0.55, 1)
        bands[7] = round(treble * 0.55, 1)
        bands[8] = round(treble * 0.85, 1)
        bands[9] = treble
        self.settings.set("audio.equalizer_preset", "Custom", save_now=False)
        self.settings.set("audio.equalizer_bands", bands)
        self._apply_filters()
        self.audio_changed.emit()

    def reset_equalizer(self) -> None:
        self.settings.set("audio.equalizer_preamp", 0.0, save_now=False)
        self.apply_preset("Flat")
