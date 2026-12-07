"""Tests for SettingsManager defaults and TranslationManager."""

from __future__ import annotations

from pathlib import Path

from sk_player.core.i18n import TranslationManager
from sk_player.core.settings_manager import SettingsManager


def test_settings_persistence_and_defaults(tmp_path: Path) -> None:
    cfg = tmp_path / "settings.json"
    sm = SettingsManager(settings_path=cfg)
    assert sm.get("interface.theme") == "vlc_light"
    assert sm.get("interface.playlist_visible") is False
    assert sm.get("general.startup_behavior") == "player"

    sm.set("audio.default_volume", 250)
    sm2 = SettingsManager(settings_path=cfg)
    assert sm2.get("audio.default_volume") == 250

    sm2.reset_all()
    assert sm2.get("audio.default_volume") == 100


def test_i18n_translations() -> None:
    tm = TranslationManager(initial_language="en")
    assert len(tm.available_languages()) >= 6
    assert tm.tr("app.title") == "SK Player"
    tm.set_language("de")
    assert tm.current_info().code == "de"
