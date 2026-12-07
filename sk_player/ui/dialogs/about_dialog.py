"""VLC-style About dialog showing the official SK Player logo and version info (Shift+F1)."""

from __future__ import annotations

from PySide6.QtWidgets import QDialog, QDialogButtonBox, QVBoxLayout

from sk_player.core.updater import UpdateManager
from sk_player.ui.views.about_view import AboutView


class AboutDialog(QDialog):
    """Modal About dialog featuring the official SK Player logo and update check."""

    def __init__(self, updater: UpdateManager | None = None, parent=None) -> None:
        super().__init__(parent)
        self.setWindowTitle("About SK Player")
        self.resize(440, 340)

        root = QVBoxLayout(self)
        root.addWidget(AboutView(updater=updater, parent=self), 1)

        buttons = QDialogButtonBox(QDialogButtonBox.Close, self)
        buttons.rejected.connect(self.reject)
        root.addWidget(buttons)
