"""VLC-style Adjustments and Effects dialog (Audio Effects, Video Effects, Synchronization)."""

from __future__ import annotations

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QCheckBox,
    QComboBox,
    QDialog,
    QDialogButtonBox,
    QDoubleSpinBox,
    QFormLayout,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QSlider,
    QTabWidget,
    QVBoxLayout,
    QWidget,
)

from sk_player.media.audio_settings import AudioSettingsManager, EQ_FREQUENCIES, EQ_PRESETS
from sk_player.media.subtitle_manager import SubtitleManager
from sk_player.media.video_settings import ROTATIONS, VideoSettingsManager


class EffectsAndFiltersDialog(QDialog):
    """VLC-style Adjustments and Effects dialog (Ctrl+E)."""

    def __init__(
        self,
        audio: AudioSettingsManager,
        video: VideoSettingsManager,
        subtitles: SubtitleManager,
        parent=None,
    ) -> None:
        super().__init__(parent)
        self.audio = audio
        self.video = video
        self.subtitles = subtitles

        self.setWindowTitle("Adjustments and Effects — SK Player")
        self.resize(560, 420)

        root = QVBoxLayout(self)
        tabs = QTabWidget(self)
        tabs.addTab(self._build_audio_tab(), "Audio Effects")
        tabs.addTab(self._build_video_tab(), "Video Effects")
        tabs.addTab(self._build_sync_tab(), "Synchronization")
        root.addWidget(tabs, 1)

        buttons = QDialogButtonBox(QDialogButtonBox.Close, self)
        buttons.rejected.connect(self.reject)
        root.addWidget(buttons)

    def _build_audio_tab(self) -> QWidget:
        w = QWidget(self)
        root = QVBoxLayout(w)
        s = self.audio.settings

        top = QHBoxLayout()
        self.chk_eq = QCheckBox("Enable 10-Band Equalizer", w)
        self.chk_eq.setChecked(bool(s.get("audio.equalizer_enabled", False)))
        self.chk_eq.toggled.connect(self.audio.set_equalizer_enabled)
        top.addWidget(self.chk_eq)

        top.addStretch(1)
        top.addWidget(QLabel("Preset:", w))
        self.combo_preset = QComboBox(w)
        for name in EQ_PRESETS:
            self.combo_preset.addItem(name, name)
        cur = str(s.get("audio.equalizer_preset", "Flat"))
        idx = self.combo_preset.findData(cur)
        if idx >= 0:
            self.combo_preset.setCurrentIndex(idx)
        self.combo_preset.currentTextChanged.connect(self._apply_preset)
        top.addWidget(self.combo_preset)

        btn_reset = QPushButton("Flat", w)
        btn_reset.clicked.connect(lambda: self._apply_preset("Flat"))
        top.addWidget(btn_reset)
        root.addLayout(top)

        bands_row = QHBoxLayout()
        self._eq_sliders: list[QSlider] = []
        gains = list(s.get("audio.equalizer_bands", [0.0] * 10))
        if len(gains) != 10:
            gains = [0.0] * 10
        for i, freq in enumerate(EQ_FREQUENCIES):
            col = QVBoxLayout()
            val_lbl = QLabel(f"{gains[i]:+.0f}", w)
            val_lbl.setAlignment(Qt.AlignCenter)
            col.addWidget(val_lbl)

            slider = QSlider(Qt.Vertical, w)
            slider.setRange(-12, 12)
            slider.setValue(int(round(gains[i])))
            slider.valueChanged.connect(
                lambda val, idx=i, lbl=val_lbl: self._on_band_changed(idx, val, lbl)
            )
            col.addWidget(slider, 1, Qt.AlignHCenter)

            freq_text = f"{freq // 1000}K" if freq >= 1000 else str(freq)
            freq_lbl = QLabel(freq_text, w)
            freq_lbl.setAlignment(Qt.AlignCenter)
            col.addWidget(freq_lbl)

            bands_row.addLayout(col)
            self._eq_sliders.append(slider)
        root.addLayout(bands_row, 1)

        form = QFormLayout()
        self.combo_channel = QComboBox(w)
        for ch in ("stereo", "mono", "left", "right"):
            self.combo_channel.addItem(ch.title(), ch)
        cur_ch = str(s.get("audio.channel_mode", "stereo"))
        cidx = self.combo_channel.findData(cur_ch)
        if cidx >= 0:
            self.combo_channel.setCurrentIndex(cidx)
        self.combo_channel.currentIndexChanged.connect(
            lambda i: self.audio.set_channel_mode(str(self.combo_channel.itemData(i)))
        )
        form.addRow("Channel Mode:", self.combo_channel)
        root.addLayout(form)
        return w

    def _on_band_changed(self, band_index: int, value: int, label: QLabel) -> None:
        label.setText(f"{value:+d}")
        self.audio.set_band(band_index, float(value))

    def _apply_preset(self, name: str) -> None:
        self.audio.apply_preset(name)
        bands = list(self.audio.settings.get("audio.equalizer_bands", [0.0] * 10))
        for i, slider in enumerate(self._eq_sliders):
            slider.blockSignals(True)
            slider.setValue(int(round(bands[i] if i < len(bands) else 0.0)))
            slider.blockSignals(False)

    def _build_video_tab(self) -> QWidget:
        w = QWidget(self)
        s = self.video.settings
        root = QVBoxLayout(w)
        form = QFormLayout()

        self._video_sliders: dict[str, QSlider] = {}
        for key, title in (
            ("brightness", "Brightness"),
            ("contrast", "Contrast"),
            ("saturation", "Saturation"),
            ("gamma", "Gamma"),
            ("hue", "Hue"),
        ):
            slider = QSlider(Qt.Horizontal, w)
            slider.setRange(-100, 100)
            slider.setValue(int(s.get(f"video.{key}", 0)))
            slider.valueChanged.connect(lambda val, k=key: self.video.set_color_adjustment(k, val))
            form.addRow(title + ":", slider)
            self._video_sliders[key] = slider

        self.combo_rotate = QComboBox(w)
        for deg in ROTATIONS:
            self.combo_rotate.addItem(f"{deg}°", deg)
        cur_rot = int(s.get("video.rotation", 0))
        idx = self.combo_rotate.findData(cur_rot)
        if idx >= 0:
            self.combo_rotate.setCurrentIndex(idx)
        self.combo_rotate.currentIndexChanged.connect(
            lambda i: self.video.set_rotation(int(self.combo_rotate.itemData(i)))
        )
        form.addRow("Rotation:", self.combo_rotate)

        self.chk_hflip = QCheckBox("Horizontal Flip (Mirror)", w)
        self.chk_hflip.setChecked(bool(s.get("video.flip_horizontal", False)))
        self.chk_hflip.toggled.connect(lambda _chk: self._apply_flip())
        form.addRow("Geometry:", self.chk_hflip)

        self.chk_vflip = QCheckBox("Vertical Flip", w)
        self.chk_vflip.setChecked(bool(s.get("video.flip_vertical", False)))
        self.chk_vflip.toggled.connect(lambda _chk: self._apply_flip())
        form.addRow("", self.chk_vflip)

        root.addLayout(form)

        btn_reset = QPushButton("Reset Video Adjustments", w)
        btn_reset.clicked.connect(self._reset_video)
        root.addWidget(btn_reset, 0, Qt.AlignRight)
        root.addStretch(1)
        return w

    def _apply_flip(self) -> None:
        self.video.set_flip(self.chk_hflip.isChecked(), self.chk_vflip.isChecked())

    def _reset_video(self) -> None:
        self.video.reset_all()
        for slider in self._video_sliders.values():
            slider.blockSignals(True)
            slider.setValue(0)
            slider.blockSignals(False)
        self.combo_rotate.setCurrentIndex(0)
        self.chk_hflip.setChecked(False)
        self.chk_vflip.setChecked(False)

    def _build_sync_tab(self) -> QWidget:
        w = QWidget(self)
        form = QFormLayout(w)

        self.spin_audio_delay = QDoubleSpinBox(w)
        self.spin_audio_delay.setRange(-30.0, 30.0)
        self.spin_audio_delay.setSingleStep(0.05)
        self.spin_audio_delay.setSuffix(" s")
        self.spin_audio_delay.setValue(float(self.audio.settings.get("audio.audio_delay", 0.0)))
        self.spin_audio_delay.valueChanged.connect(self.audio.set_audio_delay)
        form.addRow("Audio track synchronization:", self.spin_audio_delay)

        self.spin_sub_delay = QDoubleSpinBox(w)
        self.spin_sub_delay.setRange(-60.0, 60.0)
        self.spin_sub_delay.setSingleStep(0.1)
        self.spin_sub_delay.setSuffix(" s")
        self.spin_sub_delay.setValue(float(self.subtitles.settings.get("subtitles.delay", 0.0)))
        self.spin_sub_delay.valueChanged.connect(self.subtitles.set_delay)
        form.addRow("Subtitle track synchronization:", self.spin_sub_delay)
        return w
