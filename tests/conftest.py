"""Pytest fixtures and QApplication setup for SK Player tests."""

from __future__ import annotations

import os
from pathlib import Path

import pytest
from PySide6.QtWidgets import QApplication

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from sk_player.core.database_manager import DatabaseManager
from sk_player.core.settings_manager import SettingsManager


@pytest.fixture(scope="session")
def qapp() -> QApplication:
    app = QApplication.instance()
    if app is None:
        app = QApplication(["pytest", "-platform", "offscreen"])
    return app


@pytest.fixture()
def temp_settings(tmp_path: Path) -> SettingsManager:
    return SettingsManager(settings_path=tmp_path / "settings.json")


@pytest.fixture()
def temp_db(tmp_path: Path) -> DatabaseManager:
    db = DatabaseManager(db_path=tmp_path / "sk_player_test.db")
    yield db
    db.close()
