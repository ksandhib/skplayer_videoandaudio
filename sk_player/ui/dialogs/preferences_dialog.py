"""VLC-style Preferences dialog wrapping SettingsView (Tools -> Preferences / Ctrl+P)."""

from __future__ import annotations

from PySide6.QtWidgets import QDialog, QDialogButtonBox, QVBoxLayout

from sk_player.core.i18n import TranslationManager
from sk_player.core.settings_manager import SettingsManager
from sk_player.ui.views.settings_view import SettingsView


class PreferencesDialog(QDialog):
    """Modal preferences dialog with Save / Cancel buttons."""

    def __init__(
        self,
        settings: SettingsManager,
        i18n: TranslationManager,
        parent=None,
    ) -> None:
        super().__init__(parent)
        self.setWindowTitle("Simple Preferences — SK Player")
        self.resize(640, 480)

        root = QVBoxLayout(self)
        self.settings_view = SettingsView(settings, i18n, self)
        root.addWidget(self.settings_view, 1)

        buttons = QDialogButtonBox(QDialogButtonBox.Save | QDialogButtonBox.Cancel, self)
        buttons.accepted.connect(self._on_save)
        buttons.rejected.connect(self.reject)
        root.addWidget(buttons)

    def _on_save(self) -> None:
        self.settings_view.save_to_settings()
        self.accept()
