"""UI smoke tests verifying VLC-style layout, logo, 400% volume wedge, and single-instance IPC."""

from __future__ import annotations

import threading
import time

from PySide6.QtTest import QTest

from sk_player.app.main_window import MainWindow
from sk_player.app.single_instance import SingleInstanceManager
from sk_player.core.history_manager import HistoryManager
from sk_player.core.i18n import TranslationManager
from sk_player.core.updater import UpdateManager
from sk_player.input.mouse_manager import MouseInteractionManager
from sk_player.input.shortcut_manager import ShortcutManager
from sk_player.media.audio_settings import AudioSettingsManager
from sk_player.media.engine_base import MediaDiagnostics, MediaEngine, PlaybackState
from sk_player.media.library_manager import MediaLibraryManager
from sk_player.media.playback_controller import PlaybackController
from sk_player.media.playlist_manager import PlaylistManager
from sk_player.media.subtitle_manager import SubtitleManager
from sk_player.media.thumbnail_service import ThumbnailService
from sk_player.media.video_settings import VideoSettingsManager


class DummyMediaEngine(MediaEngine):
    def __init__(self) -> None:
        super().__init__()
        self._state = PlaybackState.STOPPED
        self._vol = 100
        self._muted = False
        self._speed = 1.0
        self._pos = 0.0
        self._dur = 0.0

    def attach_window(self, window_id: int) -> None:
        pass

    def shutdown(self) -> None:
        pass

    def engine_name(self) -> str:
        return "dummy"

    def engine_version(self) -> str:
        return "1.0"

    def supported_hwdec_modes(self):
        return ["auto"]

    def load(self, source: str, start_time: float = 0.0) -> bool:
        self._pos = start_time
        self._dur = 120.0
        self._state = PlaybackState.PLAYING
        self.playback_state_changed.emit(self._state)
        self.media_loaded.emit(source)
        return True

    def play(self) -> None:
        self._state = PlaybackState.PLAYING
        self.playback_state_changed.emit(self._state)

    def pause(self) -> None:
        self._state = PlaybackState.PAUSED
        self.playback_state_changed.emit(self._state)

    def toggle_pause(self) -> None:
        if self._state == PlaybackState.PLAYING:
            self.pause()
        else:
            self.play()

    def stop(self) -> None:
        self._state = PlaybackState.STOPPED
        self.playback_state_changed.emit(self._state)

    def seek(self, position_seconds: float, exact: bool = False) -> None:
        self._pos = max(0.0, position_seconds)
        self.position_changed.emit(self._pos)

    def seek_relative(self, delta_seconds: float) -> None:
        self.seek(self._pos + delta_seconds)

    def frame_step(self) -> None:
        pass

    def frame_back_step(self) -> None:
        pass

    def set_speed(self, speed: float) -> None:
        self._speed = float(speed)

    def get_speed(self) -> float:
        return self._speed

    def get_position(self) -> float:
        return self._pos

    def get_duration(self) -> float:
        return self._dur

    def get_state(self) -> PlaybackState:
        return self._state

    def set_volume(self, volume: int) -> None:
        self._vol = max(0, min(400, int(volume)))

    def get_volume(self) -> int:
        return self._vol

    def set_muted(self, muted: bool) -> None:
        self._muted = bool(muted)

    def is_muted(self) -> bool:
        return self._muted

    def set_audio_track(self, track_id: int) -> None:
        pass

    def set_audio_delay(self, delay_seconds: float) -> None:
        pass

    def get_audio_devices(self):
        return []

    def set_audio_device(self, device_name: str) -> None:
        pass

    def apply_audio_filters(self, channel_mode: str, eq_enabled: bool, eq_preamp: float, eq_bands) -> None:
        pass

    def set_subtitle_track(self, track_id: int) -> None:
        pass

    def set_subtitles_visible(self, visible: bool) -> None:
        pass

    def add_subtitle_file(self, path: str, select: bool = True) -> None:
        pass

    def set_subtitle_delay(self, delay_seconds: float) -> None:
        pass

    def apply_subtitle_style(self, **kwargs) -> None:
        pass

    def set_hwdec(self, mode: str) -> None:
        pass

    def set_video_adjustments(self, **kwargs) -> None:
        pass

    def set_aspect_ratio(self, ratio: str) -> None:
        pass

    def set_video_zoom(self, zoom: float = 0.0, panscan: float = 0.0) -> None:
        pass

    def set_video_crop(self, crop: str) -> None:
        pass

    def set_video_rotation(self, degrees: int) -> None:
        pass

    def set_deinterlace(self, enabled: bool) -> None:
        pass

    def apply_video_filters(self, **kwargs) -> None:
        pass

    def take_screenshot(self, output_path: str) -> bool:
        return True

    def set_cache_settings(self, cache_secs: int, max_bytes_mb: int) -> None:
        pass

    def get_tracks(self):
        return []

    def get_chapters(self):
        return []

    def get_diagnostics(self) -> MediaDiagnostics:
        return MediaDiagnostics()


def test_main_window_vlc_layout_and_400_volume(qapp, temp_db, temp_settings, tmp_path) -> None:
    engine = DummyMediaEngine()
    history = HistoryManager(temp_db, temp_settings)
    i18n = TranslationManager("en")
    updater = UpdateManager()
    playlist = PlaylistManager(temp_db, temp_settings)
    library = MediaLibraryManager(temp_db, temp_settings, ThumbnailService(tmp_path / "thumbs"))
    audio = AudioSettingsManager(engine, temp_settings)
    video = VideoSettingsManager(engine, temp_settings)
    subtitles = SubtitleManager(engine, temp_settings)
    controller = PlaybackController(engine, playlist, history, temp_settings, audio, video, subtitles)
    shortcuts = ShortcutManager(temp_settings)
    mouse_mgr = MouseInteractionManager(temp_settings)

    win = MainWindow(
        settings=temp_settings,
        history=history,
        i18n=i18n,
        updater=updater,
        playlist=playlist,
        library=library,
        controller=controller,
        audio=audio,
        video=video,
        subtitles=subtitles,
        shortcuts=shortcuts,
        mouse_mgr=mouse_mgr,
    )
    assert win.center_stack.currentWidget() is win.video_canvas
    assert win.control_bar.volume_widget.MAX_VOLUME == 400

    audio.set_volume(350)
    assert win.control_bar.volume_widget.volume() == 350

    win.toggle_playlist_view()
    assert win.center_stack.currentWidget() is win.playlist_panel
    win.toggle_playlist_view()
    assert win.center_stack.currentWidget() is win.video_canvas

    win.close()


def test_single_instance_ipc(qapp) -> None:
    srv = SingleInstanceManager(server_name=f"sk_test_ipc_{int(time.time() * 1000)}")
    received = []
    srv.arguments_received.connect(received.append)
    assert srv.start_server() is True

    def _client():
        cli = SingleInstanceManager(server_name=srv.server_name)
        cli.send_arguments(["C:/Videos/test.mp4"], enqueue=True)

    t = threading.Thread(target=_client, daemon=True)
    t.start()
    for _ in range(30):
        QTest.qWait(50)
        if received:
            break
    t.join(timeout=2.0)
    srv.close()

    assert len(received) == 1
    assert received[0]["paths"] == ["C:/Videos/test.mp4"]
    assert received[0]["enqueue"] is True
