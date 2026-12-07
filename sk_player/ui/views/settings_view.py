"""Comprehensive Preferences / Settings view widget."""

from __future__ import annotations

from pathlib import Path

from PySide6.QtCore import Signal
from PySide6.QtWidgets import (
    QCheckBox,
    QComboBox,
    QFileDialog,
    QFormLayout,
    QHBoxLayout,
    QLabel,
    QMessageBox,
    QPushButton,
    QSpinBox,
    QTabWidget,
    QVBoxLayout,
    QWidget,
)

from sk_player.core.i18n import TranslationManager
from sk_player.core.logging_service import export_diagnostics
from sk_player.core.settings_manager import SettingsManager
from sk_player.platform.windows_assoc import (
    get_association_status,
    get_default_player_instructions,
    open_windows_default_apps_settings,
    register_file_associations,
    unregister_file_associations,
)
from sk_player.ui.theme import available_themes


class SettingsView(QWidget):
    """Settings widget embedded inside PreferencesDialog (Tools -> Preferences / Ctrl+P)."""

    theme_changed = Signal(str)
    language_changed = Signal(str)
    settings_reset = Signal()

    def __init__(
        self,
        settings: SettingsManager,
        i18n: TranslationManager,
        parent=None,
    ) -> None:
        super().__init__(parent)
        self.settings = settings
        self.i18n = i18n

        root = QVBoxLayout(self)
        tabs = QTabWidget(self)
        root.addWidget(tabs, 1)

        tabs.addTab(self._build_interface_tab(), "Interface")
        tabs.addTab(self._build_playback_tab(), "Playback & Audio")
        tabs.addTab(self._build_video_tab(), "Video & Hardware")
        tabs.addTab(self._build_windows_tab(), "Windows & Diagnostics")

        self.load_from_settings()

    def _build_interface_tab(self) -> QWidget:
        w = QWidget(self)
        form = QFormLayout(w)

        self.combo_theme = QComboBox(w)
        for key, display in available_themes():
            self.combo_theme.addItem(display, key)
        form.addRow("Theme:", self.combo_theme)

        self.combo_lang = QComboBox(w)
        for info in self.i18n.available_languages():
            self.combo_lang.addItem(f"{info.native_name} ({info.code})", info.code)
        form.addRow("Language:", self.combo_lang)

        self.combo_startup = QComboBox(w)
        self.combo_startup.addItem("VLC-Style Player Canvas (Default)", "player")
        self.combo_startup.addItem("Resume Last Played Media", "resume_last")
        form.addRow("Startup Behavior:", self.combo_startup)

        self.chk_remember_geo = QCheckBox("Remember window size and position", w)
        form.addRow("Window Geometry:", self.chk_remember_geo)
        return w

    def _build_playback_tab(self) -> QWidget:
        w = QWidget(self)
        form = QFormLayout(w)

        self.spin_vol = QSpinBox(w)
        self.spin_vol.setRange(0, 400)
        self.spin_vol.setSuffix(" %")
        form.addRow("Default Volume (0% - 400%):", self.spin_vol)

        self.combo_resume = QComboBox(w)
        self.combo_resume.addItem("Resume Automatically", "resume")
        self.combo_resume.addItem("Ask / Resume Automatically", "ask_or_resume")
        self.combo_resume.addItem("Always Start from Beginning", "never")
        form.addRow("Resume Playback:", self.combo_resume)

        self.spin_seek_short = QSpinBox(w)
        self.spin_seek_short.setRange(1, 60)
        self.spin_seek_short.setSuffix(" s")
        form.addRow("Short Skip Step:", self.spin_seek_short)

        self.spin_seek_long = QSpinBox(w)
        self.spin_seek_long.setRange(10, 600)
        self.spin_seek_long.setSuffix(" s")
        form.addRow("Long Skip Step:", self.spin_seek_long)
        return w

    def _build_video_tab(self) -> QWidget:
        w = QWidget(self)
        form = QFormLayout(w)

        self.combo_hwdec = QComboBox(w)
        self.combo_hwdec.addItem("Auto-Safe (Recommended for 4K/8K)", "auto-safe")
        self.combo_hwdec.addItem("Auto", "auto")
        self.combo_hwdec.addItem("D3D11VA Hardware Decode", "d3d11va")
        self.combo_hwdec.addItem("DXVA2-Copy", "dxva2-copy")
        self.combo_hwdec.addItem("Software Decode (Disabled)", "no")
        form.addRow("Hardware Decoding:", self.combo_hwdec)

        self.chk_deinterlace = QCheckBox("Enable Deinterlacing", w)
        form.addRow("Deinterlace:", self.chk_deinterlace)
        return w

    def _build_windows_tab(self) -> QWidget:
        w = QWidget(self)
        root = QVBoxLayout(w)

        self.lbl_assoc = QLabel("", w)
        self.lbl_assoc.setWordWrap(True)
        root.addWidget(self.lbl_assoc)

        row = QHBoxLayout()
        btn_reg = QPushButton("Register File Associations", w)
        btn_reg.clicked.connect(self._register_assoc)
        row.addWidget(btn_reg)

        btn_unreg = QPushButton("Unregister Associations", w)
        btn_unreg.clicked.connect(self._unregister_assoc)
        row.addWidget(btn_unreg)

        btn_win = QPushButton("Open Windows Default Apps", w)
        btn_win.clicked.connect(open_windows_default_apps_settings)
        row.addWidget(btn_win)
        root.addLayout(row)

        instr = get_default_player_instructions()
        instr_text = "\n".join(instr.get("steps", [])) + "\n\n" + str(instr.get("note", ""))
        instructions = QLabel(instr_text, w)
        instructions.setWordWrap(True)
        root.addWidget(instructions)

        diag_row = QHBoxLayout()
        btn_diag = QPushButton("Export Diagnostics Bundle...", w)
        btn_diag.clicked.connect(self._export_diag)
        diag_row.addWidget(btn_diag)

        btn_reset = QPushButton("Reset All Preferences", w)
        btn_reset.clicked.connect(self._reset_all)
        diag_row.addWidget(btn_reset)
        diag_row.addStretch(1)
        root.addLayout(diag_row)
        root.addStretch(1)
        self._refresh_assoc_status()
        return w

    def _refresh_assoc_status(self) -> None:
        status = get_association_status()
        if status.registered:
            self.lbl_assoc.setText(
                f"Registered for {status.registered_count} of {status.total_supported} media formats."
            )
        else:
            self.lbl_assoc.setText("File associations are not currently registered in HKCU.")

    def _register_assoc(self) -> None:
        ok, msg = register_file_associations()
        self._refresh_assoc_status()
        QMessageBox.information(self, "File Associations", msg if ok else f"Failed: {msg}")

    def _unregister_assoc(self) -> None:
        ok, msg = unregister_file_associations()
        self._refresh_assoc_status()
        QMessageBox.information(self, "File Associations", msg if ok else f"Failed: {msg}")

    def _export_diag(self) -> None:
        path, _ = QFileDialog.getSaveFileName(
            self, "Export Diagnostics", "skplayer_diagnostics.zip", "ZIP Archive (*.zip)"
        )
        if path:
            export_diagnostics(Path(path))
            QMessageBox.information(self, "Diagnostics", f"Diagnostics bundle written to:\n{path}")

    def _reset_all(self) -> None:
        self.settings.reset_all()
        self.load_from_settings()
        self.settings_reset.emit()

    def load_from_settings(self) -> None:
        theme = str(self.settings.get("interface.theme", "vlc_light"))
        idx = self.combo_theme.findData(theme)
        if idx >= 0:
            self.combo_theme.setCurrentIndex(idx)

        lang = str(self.settings.get("general.language", "en"))
        idx = self.combo_lang.findData(lang)
        if idx >= 0:
            self.combo_lang.setCurrentIndex(idx)

        startup = str(self.settings.get("general.startup_behavior", "player"))
        idx = self.combo_startup.findData(startup)
        if idx >= 0:
            self.combo_startup.setCurrentIndex(idx)

        self.chk_remember_geo.setChecked(bool(self.settings.get("general.remember_window_position", True)))

        self.spin_vol.setValue(max(0, min(400, int(self.settings.get("audio.default_volume", 100)))))
        resume = str(self.settings.get("playback.resume_mode", "ask_or_resume"))
        idx = self.combo_resume.findData(resume)
        if idx >= 0:
            self.combo_resume.setCurrentIndex(idx)
        self.spin_seek_short.setValue(int(self.settings.get("playback.seek_interval_seconds", 5)))
        self.spin_seek_long.setValue(int(self.settings.get("playback.long_seek_seconds", 30)))

        hw = str(self.settings.get("video.hwdec_mode", "auto"))
        idx = self.combo_hwdec.findData(hw)
        if idx >= 0:
            self.combo_hwdec.setCurrentIndex(idx)
        self.chk_deinterlace.setChecked(bool(self.settings.get("video.deinterlace", False)))

    def save_to_settings(self) -> None:
        new_theme = str(self.combo_theme.currentData() or "vlc_light")
        new_lang = str(self.combo_lang.currentData() or "en")
        self.settings.set("interface.theme", new_theme, save_now=False)
        self.settings.set("general.language", new_lang, save_now=False)
        self.settings.set("general.startup_behavior", str(self.combo_startup.currentData() or "player"), save_now=False)
        self.settings.set("general.remember_window_position", self.chk_remember_geo.isChecked(), save_now=False)

        self.settings.set("audio.default_volume", int(self.spin_vol.value()), save_now=False)
        self.settings.set("playback.resume_mode", str(self.combo_resume.currentData() or "ask_or_resume"), save_now=False)
        self.settings.set("playback.seek_interval_seconds", int(self.spin_seek_short.value()), save_now=False)
        self.settings.set("playback.long_seek_seconds", int(self.spin_seek_long.value()), save_now=False)

        self.settings.set("video.hwdec_mode", str(self.combo_hwdec.currentData() or "auto"), save_now=False)
        self.settings.set("video.deinterlace", self.chk_deinterlace.isChecked(), save_now=True)

        self.theme_changed.emit(new_theme)
        self.language_changed.emit(new_lang)
