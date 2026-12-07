"""Media Information / Codec Details dialog (Tools -> Media Information / Ctrl+I)."""

from __future__ import annotations

from PySide6.QtWidgets import (
    QDialog,
    QDialogButtonBox,
    QFormLayout,
    QLabel,
    QPlainTextEdit,
    QVBoxLayout,
)

from sk_player.media.engine_base import MediaDiagnostics


class MediaInfoDialog(QDialog):
    """Displays codec, resolution, audio channels, and hardware decode info."""

    def __init__(self, diagnostics: MediaDiagnostics, file_path: str = "", parent=None) -> None:
        super().__init__(parent)
        self.setWindowTitle("Media Information — SK Player")
        self.resize(500, 380)

        layout = QVBoxLayout(self)
        form = QFormLayout()
        form.addRow("Location:", QLabel(file_path or diagnostics.source or "(No file loaded)", self))
        form.addRow("Container:", QLabel(diagnostics.container or "—", self))
        form.addRow(
            "Video:",
            QLabel(
                f"{diagnostics.video_codec or '—'}  "
                f"({diagnostics.width}x{diagnostics.height} @ {diagnostics.fps:.2f} fps)",
                self,
            ),
        )
        form.addRow("Hardware Decode:", QLabel(diagnostics.hwdec_active or "software", self))
        form.addRow("VO Driver:", QLabel(diagnostics.vo_driver or "—", self))
        form.addRow(
            "Audio:",
            QLabel(
                f"{diagnostics.audio_codec or '—'}  "
                f"({diagnostics.audio_channels} ch @ {diagnostics.audio_sample_rate} Hz)",
                self,
            ),
        )
        layout.addLayout(form)

        raw = QPlainTextEdit(self)
        raw.setReadOnly(True)
        raw.setPlainText(
            f"Path: {file_path or diagnostics.source or 'None'}\n"
            f"Container: {diagnostics.container}\n"
            f"Video Codec: {diagnostics.video_codec}\n"
            f"Resolution: {diagnostics.resolution}\n"
            f"Frame Rate: {diagnostics.fps:.3f} fps\n"
            f"Bitrate (video): {diagnostics.video_bitrate} bps\n"
            f"Hardware Decoder: {diagnostics.hwdec_active or diagnostics.hwdec_requested}\n"
            f"Audio Codec: {diagnostics.audio_codec}\n"
            f"Audio Channels: {diagnostics.audio_channels}\n"
            f"Sample Rate: {diagnostics.audio_sample_rate} Hz\n"
            f"Bitrate (audio): {diagnostics.audio_bitrate} bps\n"
        )
        layout.addWidget(raw, 1)

        buttons = QDialogButtonBox(QDialogButtonBox.Close, self)
        buttons.rejected.connect(self.reject)
        layout.addWidget(buttons)
