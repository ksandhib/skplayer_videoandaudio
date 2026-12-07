"""Subtitle appearance and synchronization panel."""

from __future__ import annotations

from PySide6.QtCore import Signal
from PySide6.QtWidgets import (
    QCheckBox,
    QComboBox,
    QDoubleSpinBox,
    QFormLayout,
    QHBoxLayout,
    QPushButton,
    QSpinBox,
    QVBoxLayout,
    QWidget,
)

from sk_player.media.subtitle_manager import SUBTITLE_ENCODINGS, SubtitleManager


class SubtitlePanel(QWidget):
    """Controls subtitle visibility, delay, encoding, size, and external file loading."""

    load_external_requested = Signal()

    def __init__(self, subtitles: SubtitleManager, parent=None) -> None:
        super().__init__(parent)
        self.subtitles = subtitles
        s = self.subtitles.settings

        root = QVBoxLayout(self)
        form = QFormLayout()

        self.chk_visible = QCheckBox("Enable Subtitles", self)
        self.chk_visible.setChecked(bool(s.get("subtitles.enabled", True)))
        self.chk_visible.toggled.connect(self.subtitles.set_enabled)
        form.addRow("Visibility:", self.chk_visible)

        self.spin_delay = QDoubleSpinBox(self)
        self.spin_delay.setRange(-60.0, 60.0)
        self.spin_delay.setSingleStep(0.1)
        self.spin_delay.setSuffix(" s")
        self.spin_delay.setValue(float(s.get("subtitles.delay", 0.0)))
        self.spin_delay.valueChanged.connect(self.subtitles.set_delay)
        form.addRow("Subtitle Delay:", self.spin_delay)

        self.spin_size = QSpinBox(self)
        self.spin_size.setRange(16, 120)
        self.spin_size.setValue(int(s.get("subtitles.font_size", 44)))
        self.spin_size.valueChanged.connect(self._on_size_changed)
        form.addRow("Font Size:", self.spin_size)

        self.spin_pos = QSpinBox(self)
        self.spin_pos.setRange(0, 150)
        self.spin_pos.setValue(int(s.get("subtitles.position", 100)))
        self.spin_pos.valueChanged.connect(self._on_pos_changed)
        form.addRow("Vertical Position:", self.spin_pos)

        self.combo_encoding = QComboBox(self)
        for enc_id in SUBTITLE_ENCODINGS:
            self.combo_encoding.addItem(enc_id, enc_id)
        cur_enc = str(s.get("subtitles.encoding", "auto"))
        idx = self.combo_encoding.findData(cur_enc)
        if idx >= 0:
            self.combo_encoding.setCurrentIndex(idx)
        self.combo_encoding.currentIndexChanged.connect(self._on_encoding_changed)
        form.addRow("Encoding:", self.combo_encoding)

        root.addLayout(form)

        row = QHBoxLayout()
        btn_load = QPushButton("Load Subtitle File...", self)
        btn_load.clicked.connect(self.load_external_requested)
        row.addWidget(btn_load)

        btn_reset = QPushButton("Reset Delay", self)
        btn_reset.clicked.connect(lambda: self.spin_delay.setValue(0.0))
        row.addWidget(btn_reset)
        row.addStretch(1)
        root.addLayout(row)
        root.addStretch(1)

    def _on_size_changed(self, size: int) -> None:
        self.subtitles.settings.set("subtitles.font_size", int(size))
        self.subtitles.update_style()

    def _on_pos_changed(self, pos: int) -> None:
        self.subtitles.settings.set("subtitles.position", int(pos))
        self.subtitles.update_style()

    def _on_encoding_changed(self, idx: int) -> None:
        enc = str(self.combo_encoding.itemData(idx) or "auto")
        self.subtitles.settings.set("subtitles.encoding", enc)
        self.subtitles.update_style()
