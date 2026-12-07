"""Integration tests for MpvMediaEngine, AudioSettingsManager (0-400%), and PlaybackController."""

from __future__ import annotations

from pathlib import Path

import pytest
from PySide6.QtTest import QTest

from sk_player.core.history_manager import HistoryManager
from sk_player.media.audio_settings import AudioSettingsManager
from sk_player.media.engine_base import PlaybackState
from sk_player.media.mpv_engine import MpvMediaEngine, is_libmpv_available
from sk_player.media.playback_controller import PlaybackController
from sk_player.media.playlist_manager import PlaylistManager
from sk_player.media.subtitle_manager import SubtitleManager
from sk_player.media.video_settings import VideoSettingsManager

TEST_MEDIA_DIR = Path(__file__).resolve().parent / "test_media"
SAMPLE_MP4 = TEST_MEDIA_DIR / "sample.mp4"
SAMPLE_MP3 = TEST_MEDIA_DIR / "sample.mp3"


@pytest.mark.skipif(not is_libmpv_available(), reason="libmpv-2.dll not available")
def test_mpv_playback_volume_400_and_tracks(qapp, temp_db, temp_settings) -> None:
    if not SAMPLE_MP4.exists():
        pytest.skip("tests/test_media/sample.mp4 not generated")

    engine = MpvMediaEngine(window_id=None)
    playlist = PlaylistManager(temp_db, temp_settings)
    history = HistoryManager(temp_db, temp_settings)
    audio = AudioSettingsManager(engine, temp_settings)
    video = VideoSettingsManager(engine, temp_settings)
    subtitles = SubtitleManager(engine, temp_settings)
    controller = PlaybackController(engine, playlist, history, temp_settings, audio, video, subtitles)

    audio.set_volume(320)
    assert engine.get_volume() == 320
    audio.set_volume(550)
    assert engine.get_volume() == 400

    assert controller.open_file(str(SAMPLE_MP4)) is True
    for _ in range(40):
        QTest.qWait(50)
        if engine.get_state() in (PlaybackState.PLAYING, PlaybackState.PAUSED):
            break
    assert engine.get_state() in (PlaybackState.PLAYING, PlaybackState.PAUSED)

    controller.stop()
    for _ in range(15):
        QTest.qWait(40)
        if engine.get_state() == PlaybackState.STOPPED:
            break
    controller.shutdown()
    engine.shutdown()


@pytest.mark.skipif(not is_libmpv_available(), reason="libmpv-2.dll not available")
def test_mpv_raw_mp3_audio_playback(qapp) -> None:
    if not SAMPLE_MP3.exists():
        pytest.skip("tests/test_media/sample.mp3 not generated")

    engine = MpvMediaEngine(window_id=None)
    engine.load(str(SAMPLE_MP3))
    for _ in range(30):
        QTest.qWait(50)
        if engine.get_state() == PlaybackState.PLAYING:
            break
    assert engine.get_state() == PlaybackState.PLAYING
    engine.stop()
    engine.shutdown()
