"""VLC-style MainWindow for SK Player with official logo, 8 menus, center stack, and 0%-400% volume."""

from __future__ import annotations

from pathlib import Path
from typing import List, Optional

from PySide6.QtCore import QPoint, Qt
from PySide6.QtGui import QAction, QActionGroup, QCloseEvent, QKeySequence
from PySide6.QtWidgets import (
    QFileDialog,
    QInputDialog,
    QLabel,
    QMainWindow,
    QMenu,
    QMessageBox,
    QStackedWidget,
    QStatusBar,
    QVBoxLayout,
    QWidget,
)

from sk_player.core.branding import load_app_icon
from sk_player.core.history_manager import HistoryManager
from sk_player.core.i18n import TranslationManager
from sk_player.core.logging_service import get_logger
from sk_player.core.settings_manager import SettingsManager
from sk_player.core.updater import UpdateManager
from sk_player.input.mouse_manager import MouseInteractionManager
from sk_player.input.shortcut_manager import ShortcutManager
from sk_player.media.audio_settings import AudioSettingsManager
from sk_player.media.engine_base import PlaybackState
from sk_player.media.formats import (
    build_file_dialog_filter,
    build_subtitle_dialog_filter,
    classify_media,
)
from sk_player.media.library_manager import MediaLibraryManager
from sk_player.media.playback_controller import PLAYBACK_SPEEDS, PlaybackController, format_time
from sk_player.media.playlist_manager import PlaylistManager
from sk_player.media.subtitle_manager import SubtitleManager
from sk_player.media.video_settings import ASPECT_RATIOS, CROP_PRESETS, VideoSettingsManager
from sk_player.ui.dialogs.about_dialog import AboutDialog
from sk_player.ui.dialogs.effects_dialog import EffectsAndFiltersDialog
from sk_player.ui.dialogs.messages_dialog import MessagesDialog
from sk_player.ui.dialogs.preferences_dialog import PreferencesDialog
from sk_player.ui.theme import build_stylesheet
from sk_player.ui.views.library_view import LibraryView
from sk_player.ui.widgets.control_bar import ControlBar
from sk_player.ui.widgets.fullscreen_hud import FullscreenHUD
from sk_player.ui.widgets.media_info_dialog import MediaInfoDialog
from sk_player.ui.widgets.mini_player import MiniPlayerWindow
from sk_player.ui.widgets.playlist_panel import PlaylistPanel
from sk_player.ui.widgets.video_canvas import VideoCanvas
from sk_player.version import APP_NAME

logger = get_logger("sk_player.app.main_window")


class MainWindow(QMainWindow):
    """Main VLC-style desktop window for SK Player."""

    def __init__(
        self,
        settings: SettingsManager,
        history: HistoryManager,
        i18n: TranslationManager,
        updater: UpdateManager,
        playlist: PlaylistManager,
        library: MediaLibraryManager,
        controller: PlaybackController,
        audio: AudioSettingsManager,
        video: VideoSettingsManager,
        subtitles: SubtitleManager,
        shortcuts: ShortcutManager,
        mouse_mgr: MouseInteractionManager,
        video_canvas: VideoCanvas | None = None,
        parent=None,
    ) -> None:
        super().__init__(parent)
        self.settings = settings
        self.history = history
        self.i18n = i18n
        self.updater = updater
        self.playlist = playlist
        self.library = library
        self.controller = controller
        self.audio = audio
        self.video = video
        self.subtitles = subtitles
        self.shortcuts = shortcuts
        self.mouse_mgr = mouse_mgr
        self.engine = controller.engine

        self._effects_dialog: Optional[EffectsAndFiltersDialog] = None
        self._messages_dialog: Optional[MessagesDialog] = None
        self._mini_player: Optional[MiniPlayerWindow] = None
        self._was_maximized_before_fs = False
        self._is_fullscreen = False
        self._minimal_mode = False
        self._current_title = ""

        self.setWindowTitle(APP_NAME)
        icon = load_app_icon()
        if not icon.isNull():
            self.setWindowIcon(icon)

        w = int(self.settings.get("general.default_window_width", 1080))
        h = int(self.settings.get("general.default_window_height", 640))
        self.resize(max(640, w), max(420, h))
        self.setAcceptDrops(True)

        # Central container: center QStackedWidget (no right-side playlist column) + bottom ControlBar
        central = QWidget(self)
        self.setCentralWidget(central)
        central_layout = QVBoxLayout(central)
        central_layout.setContentsMargins(0, 0, 0, 0)
        central_layout.setSpacing(0)

        self.center_stack = QStackedWidget(central)
        self.video_canvas = video_canvas or VideoCanvas(self.center_stack)
        self.playlist_panel = PlaylistPanel(self.playlist, self.center_stack)
        self.library_view = LibraryView(self.library, self.history, self.center_stack)

        self.center_stack.addWidget(self.video_canvas)     # index 0
        self.center_stack.addWidget(self.playlist_panel)   # index 1
        self.center_stack.addWidget(self.library_view)     # index 2
        central_layout.addWidget(self.center_stack, 1)

        self.control_bar = ControlBar(central)
        central_layout.addWidget(self.control_bar)

        self.fullscreen_hud = FullscreenHUD(self.video_canvas)

        status = QStatusBar(self)
        status.setSizeGripEnabled(True)
        self.lbl_status = QLabel("Idle", self)
        self.lbl_speed = QLabel("1.00x", self)
        self.lbl_clock = QLabel("--:-- / --:--", self)
        status.addWidget(self.lbl_status, 1)
        status.addPermanentWidget(self.lbl_speed)
        status.addPermanentWidget(self.lbl_clock)
        self.setStatusBar(status)

        self._build_menu_bar()
        self._connect_signals()
        self._register_shortcuts_and_mouse()
        self.apply_theme()

        self._sync_volume_ui()
        self.control_bar.set_loop_mode(self.playlist.get_repeat_mode())
        self.control_bar.set_shuffle(self.playlist.is_shuffle())
        self.video_canvas.set_idle_mode(True)

    # ------------------------------------------------------------------ Menu Bar
    def _build_menu_bar(self) -> None:
        mb = self.menuBar()
        mb.clear()

        # 1. Media
        self.menu_media = mb.addMenu("&Media")
        self._add_action(self.menu_media, "Open &File...", "Ctrl+O", self.open_file_dialog)
        self._add_action(self.menu_media, "Open &Multiple Files...", "Ctrl+Shift+O", self.open_file_dialog)
        self._add_action(self.menu_media, "Open F&older...", "Ctrl+F", self.open_folder_dialog)
        self._add_action(self.menu_media, "Open &Network Stream...", "Ctrl+N", self.open_url_dialog)
        self.menu_recent = self.menu_media.addMenu("Open &Recent Media")
        self.menu_recent.aboutToShow.connect(self._populate_recent_menu)
        self.menu_media.addSeparator()
        self._add_action(self.menu_media, "Save Playlist to File...", "Ctrl+Y", self._export_playlist)
        self.menu_media.addSeparator()
        self._add_action(self.menu_media, "&Quit", "Ctrl+Q", self.close)

        # 2. Playback
        self.menu_playback = mb.addMenu("&Playback")
        self._add_action(self.menu_playback, "&Play / Pause", "Space", self.controller.toggle_play_pause)
        self._add_action(self.menu_playback, "&Stop", "S", self.controller.stop)
        self._add_action(self.menu_playback, "P&revious", "P", self.controller.previous_item)
        self._add_action(self.menu_playback, "&Next", "N", self.controller.next_item)
        self.menu_playback.addSeparator()

        self.menu_chapters = self.menu_playback.addMenu("&Chapters")
        self.menu_chapters.aboutToShow.connect(self._populate_chapters_menu)

        self.menu_speed = self.menu_playback.addMenu("S&peed")
        self._populate_speed_menu()

        self.menu_playback.addSeparator()
        self._add_action(self.menu_playback, "Step &Forward", "Right", lambda: self.controller.seek_forward(False))
        self._add_action(self.menu_playback, "Step &Backward", "Left", lambda: self.controller.seek_backward(False))
        self._add_action(self.menu_playback, "&Next Frame", "E", self.engine.frame_step)
        self._add_action(self.menu_playback, "&Previous Frame", "", self.engine.frame_back_step)
        self.menu_playback.addSeparator()
        self._add_action(self.menu_playback, "Set A-B &Loop Point", "Shift+L", self.controller.toggle_ab_loop)
        self._add_action(self.menu_playback, "&Add Bookmark", "Ctrl+B", self._add_bookmark)

        # 3. Audio
        self.menu_audio = mb.addMenu("&Audio")
        self.menu_audio_tracks = self.menu_audio.addMenu("Audio &Track")
        self.menu_audio_tracks.aboutToShow.connect(self._populate_audio_tracks_menu)
        self.menu_audio_devices = self.menu_audio.addMenu("Audio &Device")
        self.menu_audio_devices.aboutToShow.connect(self._populate_audio_devices_menu)
        self.menu_audio.addSeparator()
        self._add_action(self.menu_audio, "Increase Volume (+10%)", "Ctrl+Up", lambda: self.audio.adjust_volume(10))
        self._add_action(self.menu_audio, "Decrease Volume (-10%)", "Ctrl+Down", lambda: self.audio.adjust_volume(-10))
        self._add_action(self.menu_audio, "&Mute", "M", self.audio.toggle_mute)

        # 4. Video
        self.menu_video = mb.addMenu("&Video")
        self.menu_video_tracks = self.menu_video.addMenu("Video &Track")
        self.menu_video_tracks.aboutToShow.connect(self._populate_video_tracks_menu)
        self.menu_video.addSeparator()
        self._add_action(self.menu_video, "&Fullscreen", "F", self.toggle_fullscreen)

        self.menu_aspect = self.menu_video.addMenu("&Aspect Ratio")
        self._populate_aspect_menu()

        self.menu_crop = self.menu_video.addMenu("&Crop")
        self._populate_crop_menu()

        self.menu_video.addSeparator()
        self._add_action(self.menu_video, "Take &Snapshot", "Shift+S", self.take_snapshot)

        # 5. Subtitle
        self.menu_subtitle = mb.addMenu("Sub&title")
        self._add_action(self.menu_subtitle, "Add &Subtitle File...", "", self.open_subtitle_dialog)
        self.menu_sub_tracks = self.menu_subtitle.addMenu("Sub &Track")
        self.menu_sub_tracks.aboutToShow.connect(self._populate_subtitle_tracks_menu)
        self.menu_subtitle.addSeparator()
        self._add_action(self.menu_subtitle, "Toggle Subtitle Visibility", "V", self.subtitles.toggle_enabled)

        # 6. Tools
        self.menu_tools = mb.addMenu("&Tools")
        self._add_action(self.menu_tools, "&Effects and Filters", "Ctrl+E", self.open_effects_dialog)
        self._add_action(self.menu_tools, "&Media Information", "Ctrl+I", self.open_media_info_dialog)
        self._add_action(self.menu_tools, "M&essages", "Ctrl+M", self.open_messages_dialog)
        self.menu_tools.addSeparator()
        self._add_action(self.menu_tools, "&Preferences", "Ctrl+P", self.open_preferences_dialog)

        # 7. View
        self.menu_view = mb.addMenu("V&iew")
        self.act_view_playlist = self._add_action(self.menu_view, "&Playlist", "Ctrl+L", self.toggle_playlist_view, checkable=True)
        self._add_action(self.menu_view, "Media &Library", "", self.show_library_view)
        self.menu_view.addSeparator()
        self.act_minimal = self._add_action(self.menu_view, "&Minimal Interface", "Ctrl+H", self.toggle_minimal_interface, checkable=True)
        self._add_action(self.menu_view, "Mini &Player Bar", "Ctrl+Shift+M", self.toggle_mini_player)
        self.act_on_top = self._add_action(self.menu_view, "Always on &Top", "", self.toggle_always_on_top, checkable=True)
        self._add_action(self.menu_view, "F&ullscreen Interface", "F11", self.toggle_fullscreen)

        # 8. Help
        self.menu_help = mb.addMenu("&Help")
        self._add_action(self.menu_help, "Check for &Updates...", "", self._check_updates)
        self.menu_help.addSeparator()
        self._add_action(self.menu_help, "&About SK Player", "Shift+F1", self.open_about_dialog)

    def _add_action(self, menu: QMenu, text: str, shortcut: str, slot, checkable: bool = False) -> QAction:
        act = QAction(text, self)
        if shortcut:
            act.setShortcut(QKeySequence(shortcut))
        act.setCheckable(checkable)
        act.triggered.connect(slot)
        menu.addAction(act)
        return act

    # ------------------------------------------------------------------ Signals
    def _connect_signals(self) -> None:
        cb = self.control_bar
        cb.play_pause_clicked.connect(self.controller.toggle_play_pause)
        cb.stop_clicked.connect(self.controller.stop)
        cb.prev_clicked.connect(self.controller.previous_item)
        cb.next_clicked.connect(lambda: self.controller.next_item(True))
        cb.fullscreen_clicked.connect(self.toggle_fullscreen)
        cb.effects_clicked.connect(self.open_effects_dialog)
        cb.playlist_clicked.connect(self.toggle_playlist_view)
        cb.loop_clicked.connect(self._cycle_loop_mode)
        cb.shuffle_clicked.connect(self._toggle_shuffle)
        cb.seek_requested.connect(self.engine.seek)
        cb.volume_changed.connect(self.audio.set_volume)
        cb.mute_toggled.connect(self.audio.toggle_mute)

        hud = self.fullscreen_hud
        hud.play_pause_clicked.connect(self.controller.toggle_play_pause)
        hud.stop_clicked.connect(self.controller.stop)
        hud.prev_clicked.connect(self.controller.previous_item)
        hud.next_clicked.connect(lambda: self.controller.next_item(True))
        hud.exit_fullscreen_clicked.connect(self.exit_fullscreen)
        hud.seek_requested.connect(self.engine.seek)
        hud.volume_changed.connect(self.audio.set_volume)
        hud.mute_toggled.connect(self.audio.toggle_mute)

        vc = self.video_canvas
        vc.files_dropped.connect(self._on_files_dropped)
        vc.mouse_moved.connect(self._on_canvas_mouse_moved)
        vc.mouse_double_clicked.connect(lambda _ev: self.toggle_fullscreen())
        vc.mouse_right_clicked.connect(self._show_context_menu)
        vc.mouse_scrolled.connect(self._on_canvas_wheel)

        self.playlist_panel.item_activated.connect(self._play_playlist_index)
        self.playlist_panel.add_files_requested.connect(self.open_file_dialog)
        self.playlist_panel.add_folder_requested.connect(self.open_folder_dialog)
        self.playlist_panel.back_to_video_requested.connect(self.show_player_view)

        self.library_view.play_requested.connect(self.open_paths_or_play)
        self.library_view.back_to_video_requested.connect(self.show_player_view)

        self.engine.playback_state_changed.connect(self._on_state_changed)
        self.engine.position_changed.connect(lambda pos: self._on_position_changed(pos, self.engine.get_duration()))
        self.engine.media_loaded.connect(self._on_media_loaded)
        self.engine.error_occurred.connect(self._on_playback_error)

        self.audio.audio_changed.connect(self._sync_volume_ui)
        self.controller.speed_changed.connect(self._on_speed_changed)
        self.controller.osd_message.connect(self.video_canvas.show_osd)

    def _register_shortcuts_and_mouse(self) -> None:
        self.shortcuts.bind_host(self)
        self.shortcuts.register_action("play_pause", self.controller.toggle_play_pause)
        self.shortcuts.register_action("fullscreen", self.toggle_fullscreen)
        self.shortcuts.register_action("exit_fullscreen", self.exit_fullscreen)
        self.shortcuts.register_action("open_file", self.open_file_dialog)
        self.shortcuts.register_action("open_folder", self.open_folder_dialog)
        self.shortcuts.register_action("toggle_playlist", self.toggle_playlist_view)
        self.shortcuts.register_action("open_stream", self.open_url_dialog)
        self.shortcuts.register_action("media_info", self.open_media_info_dialog)
        self.shortcuts.register_action("screenshot", self.take_snapshot)
        self.shortcuts.register_action("mute", self.audio.toggle_mute)
        self.shortcuts.register_action("volume_up", lambda: self.audio.adjust_volume(5))
        self.shortcuts.register_action("volume_down", lambda: self.audio.adjust_volume(-5))
        self.shortcuts.register_action("seek_backward", lambda: self.controller.seek_backward(False))
        self.shortcuts.register_action("seek_forward", lambda: self.controller.seek_forward(False))
        self.shortcuts.register_action("speed_down", lambda: self.controller.step_speed(-1))
        self.shortcuts.register_action("speed_up", lambda: self.controller.step_speed(1))
        self.shortcuts.register_action("speed_reset", self.controller.reset_speed)
        self.shortcuts.register_action("next_item", lambda: self.controller.next_item(True))
        self.shortcuts.register_action("prev_item", self.controller.previous_item)
        self.shortcuts.register_action("repeat", self._cycle_loop_mode)
        self.shortcuts.register_action("subtitle_toggle", self.subtitles.toggle_enabled)
        self.shortcuts.register_action("frame_step", self.engine.frame_step)
        self.shortcuts.register_action("frame_back_step", self.engine.frame_back_step)
        self.shortcuts.register_action("ab_loop", self.controller.toggle_ab_loop)
        self.shortcuts.register_action("mini_player", self.toggle_mini_player)
        self.shortcuts.register_action("quit", self.close)

    # ------------------------------------------------------------------ Actions
    def apply_theme(self, theme_name: str | None = None) -> None:
        t = theme_name or str(self.settings.get("interface.theme", "vlc_light"))
        accent = str(self.settings.get("interface.accent_color", "#0078D4"))
        self.setStyleSheet(build_stylesheet(t, accent))

    def show_player_view(self) -> None:
        self.center_stack.setCurrentWidget(self.video_canvas)
        self.control_bar.btn_playlist.setChecked(False)
        self.act_view_playlist.setChecked(False)

    def toggle_playlist_view(self) -> None:
        if self.center_stack.currentWidget() is self.playlist_panel:
            self.show_player_view()
        else:
            self.playlist_panel.refresh()
            self.center_stack.setCurrentWidget(self.playlist_panel)
            self.control_bar.btn_playlist.setChecked(True)
            self.act_view_playlist.setChecked(True)

    def show_library_view(self) -> None:
        self.library_view.refresh()
        self.center_stack.setCurrentWidget(self.library_view)
        self.control_bar.btn_playlist.setChecked(False)
        self.act_view_playlist.setChecked(False)

    def open_file_dialog(self) -> None:
        last_dir = str(self.settings.get("paths.last_open_dir", ""))
        files, _ = QFileDialog.getOpenFileNames(self, "Open Media Files", last_dir, build_file_dialog_filter())
        if files:
            self.settings.set("paths.last_open_dir", str(Path(files[0]).parent))
            self.open_paths(files, replace=True)

    def open_folder_dialog(self) -> None:
        last_dir = str(self.settings.get("paths.last_open_dir", ""))
        folder = QFileDialog.getExistingDirectory(self, "Open Media Folder", last_dir)
        if folder:
            self.settings.set("paths.last_open_dir", folder)
            added = self.playlist.add_folder(folder)
            if added > 0:
                idx = max(0, len(self.playlist.get_items()) - added)
                self.controller.play_playlist_index(idx)
                self.show_player_view()

    def open_url_dialog(self) -> None:
        url, ok = QInputDialog.getText(self, "Open Network Stream", "Please enter a network URL:")
        if ok and url.strip():
            self.controller.open_stream(url.strip())
            self.show_player_view()

    def open_subtitle_dialog(self) -> None:
        path, _ = QFileDialog.getOpenFileName(self, "Add Subtitle File", "", build_subtitle_dialog_filter())
        if path:
            self.subtitles.load_external_subtitle(path, select=True)
            self.video_canvas.show_osd("Subtitle loaded")

    def open_paths(self, paths: List[str], enqueue: bool = False, replace: bool = False) -> None:
        cleaned = [p for p in paths if p and Path(p).exists()]
        if not cleaned:
            return
        if not enqueue:
            self.controller.open_files(cleaned, clear_playlist=replace)
            self.show_player_view()
        else:
            start_idx = len(self.playlist.get_items())
            self.playlist.add_paths(cleaned)
            if start_idx == 0:
                self.controller.play_playlist_index(0)
                self.show_player_view()

    def open_paths_or_play(self, path: str) -> None:
        self.controller.open_file(path, add_to_playlist=True)
        self.show_player_view()

    def _on_files_dropped(self, paths: List[str]) -> None:
        self.open_paths(paths, replace=True)

    def _play_playlist_index(self, idx: int) -> None:
        self.controller.play_playlist_index(idx)
        self.show_player_view()

    def _export_playlist(self) -> None:
        path, _ = QFileDialog.getSaveFileName(self, "Save Playlist", "playlist.m3u8", "M3U8 (*.m3u8);;M3U (*.m3u)")
        if path:
            self.playlist.export_m3u(Path(path))

    def _cycle_loop_mode(self) -> None:
        mode = self.playlist.cycle_repeat_mode()
        self.control_bar.set_loop_mode(mode)
        self.video_canvas.show_osd(f"Loop: {mode.upper()}")

    def _toggle_shuffle(self) -> None:
        enabled = self.playlist.toggle_shuffle()
        self.control_bar.set_shuffle(enabled)
        self.video_canvas.show_osd(f"Random: {'On' if enabled else 'Off'}")

    def _add_bookmark(self) -> None:
        self.controller.add_bookmark()

    def take_snapshot(self) -> None:
        self.controller.capture_screenshot()

    # ------------------------------------------------------------------ Fullscreen & Window Modes
    def toggle_fullscreen(self) -> None:
        if self._is_fullscreen:
            self.exit_fullscreen()
        else:
            self.enter_fullscreen()

    def enter_fullscreen(self) -> None:
        if self._is_fullscreen:
            return
        self._is_fullscreen = True
        self._was_maximized_before_fs = self.isMaximized()
        self.show_player_view()
        self.menuBar().hide()
        self.control_bar.hide()
        self.statusBar().hide()
        self.showFullScreen()
        self.fullscreen_hud.reveal(2000)

    def exit_fullscreen(self) -> None:
        if not self._is_fullscreen:
            return
        self._is_fullscreen = False
        self.fullscreen_hud.hide()
        if self._was_maximized_before_fs:
            self.showMaximized()
        else:
            self.showNormal()
        if not self._minimal_mode:
            self.menuBar().show()
            self.control_bar.show()
            self.statusBar().show()

    def toggle_minimal_interface(self) -> None:
        self._minimal_mode = not self._minimal_mode
        self.act_minimal.setChecked(self._minimal_mode)
        visible = not self._minimal_mode
        self.menuBar().setVisible(visible)
        self.statusBar().setVisible(visible)

    def toggle_always_on_top(self) -> None:
        on_top = bool(self.act_on_top.isChecked())
        self.setWindowFlag(Qt.WindowStaysOnTopHint, on_top)
        self.show()

    def toggle_mini_player(self) -> None:
        if self._mini_player is None:
            self._mini_player = MiniPlayerWindow()
            self._mini_player.play_pause_clicked.connect(self.controller.toggle_play_pause)
            self._mini_player.prev_clicked.connect(self.controller.previous_item)
            self._mini_player.next_clicked.connect(lambda: self.controller.next_item(True))
            self._mini_player.restore_requested.connect(self._restore_from_mini)
        if self._mini_player.isVisible():
            self._restore_from_mini()
        else:
            self.hide()
            self._mini_player.show()

    def _restore_from_mini(self) -> None:
        if self._mini_player is not None:
            self._mini_player.hide()
        self.showNormal()
        self.raise_()
        self.activateWindow()

    # ------------------------------------------------------------------ Dialogs
    def open_effects_dialog(self) -> None:
        if self._effects_dialog is None:
            self._effects_dialog = EffectsAndFiltersDialog(self.audio, self.video, self.subtitles, self)
        self._effects_dialog.show()
        self._effects_dialog.raise_()
        self._effects_dialog.activateWindow()

    def open_preferences_dialog(self) -> None:
        dlg = PreferencesDialog(self.settings, self.i18n, self)
        dlg.settings_view.theme_changed.connect(lambda t: self.apply_theme(t))
        dlg.exec()

    def open_messages_dialog(self) -> None:
        if self._messages_dialog is None:
            self._messages_dialog = MessagesDialog(self)
        self._messages_dialog.reload_logs()
        self._messages_dialog.show()
        self._messages_dialog.raise_()

    def open_media_info_dialog(self) -> None:
        diag = self.engine.get_diagnostics()
        dlg = MediaInfoDialog(diag, file_path=self.controller.current_source, parent=self)
        dlg.exec()

    def open_about_dialog(self) -> None:
        dlg = AboutDialog(updater=self.updater, parent=self)
        dlg.exec()

    def _check_updates(self) -> None:
        res = self.updater.check_for_updates()
        QMessageBox.information(self, "Updates — SK Player", res.message)

    # ------------------------------------------------------------------ Dynamic Menus
    def _populate_recent_menu(self) -> None:
        self.menu_recent.clear()
        recent = self.history.get_recent_unique(limit=12)
        if not recent:
            act = self.menu_recent.addAction("(No recent media)")
            act.setEnabled(False)
            return
        for entry in recent:
            act = self.menu_recent.addAction(entry.title or Path(entry.path).name)
            act.triggered.connect(lambda _c=False, p=entry.path: self.open_paths_or_play(p))
        self.menu_recent.addSeparator()
        clear_act = self.menu_recent.addAction("Clear Recent Media")
        clear_act.triggered.connect(self.history.clear_history)

    def _populate_speed_menu(self) -> None:
        self.menu_speed.clear()
        group = QActionGroup(self.menu_speed)
        cur = self.engine.get_speed()
        for spd in PLAYBACK_SPEEDS:
            act = self.menu_speed.addAction(f"{spd:.2f}x")
            act.setCheckable(True)
            act.setChecked(abs(spd - cur) < 0.01)
            act.triggered.connect(lambda _c=False, s=spd: self.controller.set_speed(s))
            group.addAction(act)

    def _populate_aspect_menu(self) -> None:
        self.menu_aspect.clear()
        cur = str(self.settings.get("video.aspect_ratio", "auto"))
        for val in ASPECT_RATIOS:
            act = self.menu_aspect.addAction(val.title() if val in ("auto", "original") else val)
            act.setCheckable(True)
            act.setChecked(val == cur)
            act.triggered.connect(lambda _c=False, v=val: self.video.set_aspect_ratio(v))

    def _populate_crop_menu(self) -> None:
        self.menu_crop.clear()
        cur = str(self.settings.get("video.crop", "none"))
        for val in CROP_PRESETS:
            act = self.menu_crop.addAction("Default (None)" if val == "none" else val)
            act.setCheckable(True)
            act.setChecked(val == cur)
            act.triggered.connect(lambda _c=False, v=val: self.video.set_crop(v))

    def _populate_audio_tracks_menu(self) -> None:
        self.menu_audio_tracks.clear()
        tracks = [t for t in self.engine.get_tracks() if t.track_type == "audio"]
        if not tracks:
            act = self.menu_audio_tracks.addAction("Disable / None")
            act.setEnabled(False)
            return
        for t in tracks:
            act = self.menu_audio_tracks.addAction(t.display_label())
            act.setCheckable(True)
            act.setChecked(t.selected)
            act.triggered.connect(lambda _c=False, tid=t.track_id: self.engine.set_audio_track(tid))

    def _populate_audio_devices_menu(self) -> None:
        self.menu_audio_devices.clear()
        devices = self.engine.get_audio_devices()
        if not devices:
            act = self.menu_audio_devices.addAction("Auto")
            act.setEnabled(False)
            return
        for d in devices:
            act = self.menu_audio_devices.addAction(d.description or d.name)
            act.triggered.connect(lambda _c=False, name=d.name: self.audio.set_device(name))

    def _populate_video_tracks_menu(self) -> None:
        self.menu_video_tracks.clear()
        tracks = [t for t in self.engine.get_tracks() if t.track_type == "video"]
        if not tracks:
            act = self.menu_video_tracks.addAction("Disable / None")
            act.setEnabled(False)
            return
        for t in tracks:
            act = self.menu_video_tracks.addAction(t.display_label())
            act.setCheckable(True)
            act.setChecked(t.selected)
            act.setEnabled(False)

    def _populate_subtitle_tracks_menu(self) -> None:
        self.menu_sub_tracks.clear()
        disable_act = self.menu_sub_tracks.addAction("Disable")
        disable_act.triggered.connect(lambda: self.subtitles.set_enabled(False))
        tracks = self.subtitles.get_subtitle_tracks()
        for t in tracks:
            act = self.menu_sub_tracks.addAction(t.display_label())
            act.setCheckable(True)
            act.setChecked(t.selected)
            act.triggered.connect(lambda _c=False, tid=t.track_id: self.subtitles.select_track(tid))

    def _populate_chapters_menu(self) -> None:
        self.menu_chapters.clear()
        chapters = self.engine.get_chapters()
        if not chapters:
            act = self.menu_chapters.addAction("(No chapters)")
            act.setEnabled(False)
            return
        for ch in chapters:
            act = self.menu_chapters.addAction(f"{ch.title} ({format_time(ch.time)})")
            act.triggered.connect(lambda _c=False, t=ch.time: self.controller.jump_to_chapter(t))

    # ------------------------------------------------------------------ Context & Mouse
    def _show_context_menu(self, global_pos: QPoint) -> None:
        menu = QMenu(self)
        menu.addAction("Play / Pause", self.controller.toggle_play_pause)
        menu.addAction("Stop", self.controller.stop)
        menu.addSeparator()
        menu.addAction("Open File...", self.open_file_dialog)
        menu.addAction("Toggle Playlist", self.toggle_playlist_view)
        menu.addAction("Fullscreen", self.toggle_fullscreen)
        menu.addSeparator()
        menu.addMenu(self.menu_audio_tracks)
        menu.addMenu(self.menu_sub_tracks)
        menu.addAction("Effects and Filters...", self.open_effects_dialog)
        menu.addAction("Preferences...", self.open_preferences_dialog)
        menu.exec(global_pos)

    def _on_canvas_mouse_moved(self) -> None:
        if self._is_fullscreen:
            self.fullscreen_hud.reveal(2500)

    def _on_canvas_wheel(self, delta: int, _x_norm: float) -> None:
        step = 5 if delta > 0 else -5
        self.audio.adjust_volume(step)

    # ------------------------------------------------------------------ Engine State Updates
    def _sync_volume_ui(self) -> None:
        vol = self.engine.get_volume()
        muted = self.engine.is_muted()
        self.control_bar.set_volume(vol, muted)
        self.fullscreen_hud.set_volume(vol, muted)

    def _on_state_changed(self, state: PlaybackState) -> None:
        playing = state == PlaybackState.PLAYING
        self.control_bar.set_playing(playing)
        self.fullscreen_hud.set_playing(playing)
        self.lbl_status.setText(state.value.title())

        if state == PlaybackState.STOPPED:
            self.setWindowTitle(APP_NAME)
            self.video_canvas.set_idle_mode(True)
        elif state in (PlaybackState.PLAYING, PlaybackState.PAUSED):
            src = self.controller.current_source
            media_type = classify_media(src) if src else "other"
            video_tracks = [t for t in self.engine.get_tracks() if t.track_type == "video"]
            is_audio_only = media_type == "audio" or (not video_tracks and bool(src))
            self.video_canvas.set_idle_mode(is_audio_only, media_title=self._current_title)

    def _on_position_changed(self, pos: float, dur: float) -> None:
        self.control_bar.set_time(pos, dur)
        self.fullscreen_hud.set_time(pos, dur)
        if dur > 0:
            self.lbl_clock.setText(f"{format_time(pos)} / {format_time(dur)}")
        else:
            self.lbl_clock.setText("--:-- / --:--")
        if self._mini_player is not None and self._mini_player.isVisible():
            self._mini_player.set_state(
                self._current_title,
                self.engine.get_state() == PlaybackState.PLAYING,
                pos,
                dur,
            )

    def _on_media_loaded(self, source: str) -> None:
        title = Path(source).name if source else ""
        self._current_title = title
        self.setWindowTitle(f"{title} - {APP_NAME}" if title else APP_NAME)
        self.fullscreen_hud.set_title(title)
        media_type = classify_media(source) if source else "other"
        self.video_canvas.set_idle_mode(media_type == "audio", media_title=title if media_type == "audio" else "")

    def _on_speed_changed(self, speed: float) -> None:
        self.lbl_speed.setText(f"{speed:.2f}x")

    def _on_playback_error(self, message: str, title: str = "Playback Error") -> None:
        self.lbl_status.setText("Error")
        QMessageBox.warning(self, f"{title} — SK Player", message)

    # ------------------------------------------------------------------ Lifecycle
    def closeEvent(self, event: QCloseEvent) -> None:
        if self.settings.get("general.remember_window_position", True) and not self._is_fullscreen:
            self.settings.set("general.default_window_width", self.width(), save_now=False)
            self.settings.set("general.default_window_height", self.height(), save_now=True)
        self.controller.shutdown()
        self.library.shutdown()
        super().closeEvent(event)
