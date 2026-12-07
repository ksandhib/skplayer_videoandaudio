"""VLC-style Messages / Log viewer dialog (Tools -> Messages / Ctrl+M)."""

from __future__ import annotations

from PySide6.QtWidgets import (
    QDialog,
    QDialogButtonBox,
    QHBoxLayout,
    QPlainTextEdit,
    QPushButton,
    QVBoxLayout,
)

from sk_player.core.logging_service import get_main_log_path


class MessagesDialog(QDialog):
    """Displays recent SK Player / libmpv diagnostic log messages."""

    def __init__(self, parent=None) -> None:
        super().__init__(parent)
        self.setWindowTitle("Messages — SK Player")
        self.resize(620, 380)

        root = QVBoxLayout(self)
        self.text = QPlainTextEdit(self)
        self.text.setReadOnly(True)
        root.addWidget(self.text, 1)

        row = QHBoxLayout()
        btn_refresh = QPushButton("Refresh", self)
        btn_refresh.clicked.connect(self.reload_logs)
        row.addWidget(btn_refresh)
        row.addStretch(1)

        buttons = QDialogButtonBox(QDialogButtonBox.Close, self)
        buttons.rejected.connect(self.reject)
        row.addWidget(buttons)
        root.addLayout(row)

        self.reload_logs()

    def reload_logs(self) -> None:
        log_path = get_main_log_path()
        if log_path.exists():
            lines = log_path.read_text(encoding="utf-8", errors="replace").splitlines()
            self.text.setPlainText("\n".join(lines[-250:]))
        else:
            self.text.setPlainText("No log entries recorded yet.")
