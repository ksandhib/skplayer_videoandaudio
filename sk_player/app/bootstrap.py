"""Application bootstrapper wiring logging, DB, settings, libmpv, single-instance IPC, and MainWindow."""

from __future__ import annotations

import argparse
import sys
from pathlib import Path
from typing import List

from PySide6.QtCore import Qt
from PySide6.QtWidgets import QApplication

from sk_player.app.main_window import MainWindow
from sk_player.app.single_instance import SingleInstanceManager
from sk_player.core.branding import get_data_dir, load_app_icon
from sk_player.core.database_manager import DatabaseManager
from sk_player.core.history_manager import HistoryManager
from sk_player.core.i18n import TranslationManager
from sk_player.core.logging_service import get_logger, install_exception_hook, setup_logging
from sk_player.core.settings_manager import SettingsManager
from sk_player.core.updater import UpdateManager
from sk_player.input.mouse_manager import MouseInteractionManager
from sk_player.input.shortcut_manager import ShortcutManager
from sk_player.media.audio_settings import AudioSettingsManager
from sk_player.media.library_manager import MediaLibraryManager
from sk_player.media.mpv_engine import MpvMediaEngine
from sk_player.media.playback_controller import PlaybackController
from sk_player.media.playlist_manager import PlaylistManager
from sk_player.media.subtitle_manager import SubtitleManager
from sk_player.media.thumbnail_service import ThumbnailService
from sk_player.media.video_settings import VideoSettingsManager
from sk_player.ui.widgets.video_canvas import VideoCanvas
from sk_player.version import APP_NAME, APP_ORG, APP_VERSION


def _parse_cli(argv: List[str]) -> argparse.Namespace:
    parser = argparse.ArgumentParser(prog="skplayer", add_help=False)
    parser.add_argument("--enqueue", action="store_true")
    parser.add_argument("--register-assoc", action="store_true")
    parser.add_argument("paths", nargs="*")
    args, _ = parser.parse_known_args(argv)
    return args


def run_app(argv: List[str] | None = None) -> int:
    raw_argv = list(sys.argv[1:] if argv is None else argv)
    parsed = _parse_cli(raw_argv)

    if parsed.register_assoc:
        from sk_player.platform.windows_assoc import register_file_associations

        ok, _msg = register_file_associations()
        return 0 if ok else 1

    QApplication.setHighDpiScaleFactorRoundingPolicy(Qt.HighDpiScaleFactorRoundingPolicy.PassThrough)
    app = QApplication([sys.argv[0]] + raw_argv)
    app.setApplicationName(APP_NAME)
    app.setApplicationDisplayName(APP_NAME)
    app.setOrganizationName(APP_ORG)
    app.setApplicationVersion(APP_VERSION)
    app.setStyle("Fusion")

    icon = load_app_icon()
    if not icon.isNull():
        app.setWindowIcon(icon)

    setup_logging("INFO")
    install_exception_hook()
    logger = get_logger("sk_player.app.bootstrap")

    settings = SettingsManager()
    single_instance = SingleInstanceManager()
    if settings.get("general.single_instance", True) and parsed.paths:
        if single_instance.send_arguments(parsed.paths, enqueue=parsed.enqueue):
            return 0

    is_primary = True
    if settings.get("general.single_instance", True):
        is_primary = single_instance.start_server()
        if not is_primary and parsed.paths:
            single_instance.send_arguments(parsed.paths, enqueue=parsed.enqueue)
            return 0

    db = DatabaseManager()
    history = HistoryManager(db, settings)
    i18n = TranslationManager(initial_language=str(settings.get("general.language", "en")))
    updater = UpdateManager()
    playlist = PlaylistManager(db, settings)
    thumbnails = ThumbnailService(get_data_dir() / "thumbnails")
    library = MediaLibraryManager(db, settings, thumbnails)

    video_canvas = VideoCanvas()
    engine = MpvMediaEngine(window_id=video_canvas.window_handle())
    audio = AudioSettingsManager(engine, settings)
    video = VideoSettingsManager(engine, settings)
    subtitles = SubtitleManager(engine, settings)
    controller = PlaybackController(engine, playlist, history, settings, audio, video, subtitles)
    shortcuts = ShortcutManager(settings)
    mouse_mgr = MouseInteractionManager(settings)

    window = MainWindow(
        settings=settings,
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
        video_canvas=video_canvas,
    )

    def _on_ipc(payload: dict) -> None:
        paths = payload.get("paths") or []
        enqueue = bool(payload.get("enqueue", False))
        window.open_paths(paths, enqueue=enqueue)
        window.raise_()
        window.activateWindow()

    single_instance.arguments_received.connect(_on_ipc)
    window.show()

    if parsed.paths:
        window.open_paths(parsed.paths, enqueue=parsed.enqueue)
    elif settings.get("general.startup_behavior", "player") == "resume_last":
        last_path = history.get_last_played_path()
        if last_path and Path(last_path).exists():
            window.open_paths([last_path])

    exit_code = app.exec()
    single_instance.close()
    db.close()
    logger.info("SK Player exited with code %d", exit_code)
    return exit_code
