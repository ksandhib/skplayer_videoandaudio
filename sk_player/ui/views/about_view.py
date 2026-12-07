"""About view displaying SK Player logo, version, and engine details."""

from __future__ import annotations

from PySide6.QtCore import Qt
from PySide6.QtWidgets import QLabel, QPushButton, QVBoxLayout, QWidget

from sk_player.core.updater import UpdateManager
from sk_player.ui.widgets.logo_widget import SKLogoWidget
from sk_player.version import APP_DESCRIPTION, APP_NAME, APP_ORG, APP_VERSION


class AboutView(QWidget):
    """Information and version details view for SK Player."""

    def __init__(self, updater: UpdateManager | None = None, parent=None) -> None:
        super().__init__(parent)
        self.updater = updater

        layout = QVBoxLayout(self)
        layout.setContentsMargins(20, 20, 20, 20)
        layout.setSpacing(10)
        layout.setAlignment(Qt.AlignTop | Qt.AlignHCenter)

        logo = SKLogoWidget(size=120, mark_only=False, parent=self)
        layout.addWidget(logo, 0, Qt.AlignCenter)

        title = QLabel(f"{APP_NAME}  v{APP_VERSION}", self)
        title.setStyleSheet("font-size: 14pt; font-weight: 700;")
        title.setAlignment(Qt.AlignCenter)
        layout.addWidget(title)

        desc = QLabel(f"{APP_DESCRIPTION}\nPublished by {APP_ORG}", self)
        desc.setAlignment(Qt.AlignCenter)
        layout.addWidget(desc)

        self.lbl_update = QLabel("", self)
        self.lbl_update.setAlignment(Qt.AlignCenter)
        layout.addWidget(self.lbl_update)

        if self.updater is not None:
            btn_check = QPushButton("Check for Updates", self)
            btn_check.clicked.connect(self._check_updates)
            layout.addWidget(btn_check, 0, Qt.AlignCenter)

    def _check_updates(self) -> None:
        if self.updater is None:
            return
        res = self.updater.check_for_updates()
        self.lbl_update.setText(res.message)
