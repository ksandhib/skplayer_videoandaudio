"""Tests for DatabaseManager and HistoryManager."""

from __future__ import annotations

from pathlib import Path

from sk_player.core.history_manager import HistoryManager


def test_history_favorites_and_bookmarks(temp_db, temp_settings, tmp_path: Path) -> None:
    history = HistoryManager(temp_db, temp_settings)
    sample = tmp_path / "demo_movie.mp4"
    sample.write_bytes(b"fake")

    history.record_play(str(sample), title="Demo Movie", duration=120.0)
    history.save_resume_position(str(sample), position=42.5, duration=120.0)
    assert history.get_last_played_path() == str(sample)
    assert abs(history.get_resume_position(str(sample)) - 42.5) < 0.01

    assert history.toggle_favorite(str(sample), title="Demo Movie", media_type="video") is True
    assert history.is_favorite(str(sample)) is True
    assert len(history.get_favorites()) == 1

    bm = history.add_bookmark(str(sample), position=65.0, label="Intro")
    assert bm.id > 0
    assert len(history.get_bookmarks(str(sample))) == 1

    backup = tmp_path / "backup.db"
    temp_db.backup_to(backup)
    assert backup.exists() and backup.stat().st_size > 0
