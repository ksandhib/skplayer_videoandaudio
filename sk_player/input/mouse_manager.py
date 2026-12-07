"""Configurable mouse interaction manager for video canvas and drag-and-drop."""

from __future__ import annotations

from typing import Callable, Dict, List, Optional

from PySide6.QtCore import QObject, QPointF, Qt

from sk_player.core.settings_manager import SettingsManager
from sk_player.media.formats import is_media_file, is_playlist_file, is_subtitle_file


class MouseInteractionManager(QObject):
    """Translates configurable mouse events and drag-drop payloads into player actions."""

    def __init__(self, settings: SettingsManager, parent: Optional[QObject] = None) -> None:
        super().__init__(parent)
        self.settings = settings
        self._handlers: Dict[str, Callable] = {}
        self._drag_origin: Optional[QPointF] = None
        self._gesture_triggered = False

    def register_handlers(self, **handlers: Callable) -> None:
        self._handlers.update(handlers)

    def _invoke(self, name: str, *args) -> None:
        fn = self._handlers.get(name)
        if fn is not None:
            fn(*args)

    def handle_double_click(self, button: Qt.MouseButton) -> None:
        if button != Qt.MouseButton.LeftButton:
            return
        action = str(self.settings.get("mouse.double_click", "fullscreen"))
        if action == "fullscreen":
            self._invoke("toggle_fullscreen")
        elif action == "play_pause":
            self._invoke("play_pause")

    def handle_mouse_press(self, button: Qt.MouseButton, pos: QPointF) -> None:
        if button == Qt.MouseButton.MiddleButton:
            action = str(self.settings.get("mouse.middle_click", "play_pause"))
            if action == "play_pause":
                self._invoke("play_pause")
            elif action == "mute":
                self._invoke("toggle_mute")
            elif action == "fullscreen":
                self._invoke("toggle_fullscreen")
        elif button == Qt.MouseButton.LeftButton:
            if bool(self.settings.get("mouse.gesture_seek", False)):
                self._drag_origin = pos
                self._gesture_triggered = False

    def handle_mouse_move(self, buttons: Qt.MouseButton, pos: QPointF) -> None:
        if (
            bool(self.settings.get("mouse.gesture_seek", False))
            and self._drag_origin is not None
            and (buttons & Qt.MouseButton.LeftButton)
        ):
            dx = pos.x() - self._drag_origin.x()
            if abs(dx) >= 35.0:
                steps = int(dx // 35.0)
                if steps != 0:
                    self._invoke("seek_relative", steps * 5.0)
                    self._drag_origin = pos
                    self._gesture_triggered = True

    def handle_mouse_release(self, button: Qt.MouseButton) -> bool:
        was_gesture = self._gesture_triggered
        if button == Qt.MouseButton.LeftButton:
            self._drag_origin = None
            self._gesture_triggered = False
        return was_gesture

    def handle_wheel(self, angle_delta_y: int) -> None:
        if angle_delta_y == 0:
            return
        steps = 1 if angle_delta_y > 0 else -1
        action = str(self.settings.get("mouse.wheel", "volume"))
        if action == "volume":
            self._invoke("adjust_volume", steps * 5)
        elif action == "seek":
            self._invoke("seek_relative", steps * 5.0)

    def handle_context_menu(self, global_pos) -> None:
        action = str(self.settings.get("mouse.right_click", "context_menu"))
        if action == "context_menu":
            self._invoke("show_context_menu", global_pos)
        elif action == "play_pause":
            self._invoke("play_pause")

    def handle_dropped_paths(self, paths: List[str]) -> None:
        media_files: List[str] = []
        subtitle_files: List[str] = []
        playlist_files: List[str] = []
        folders: List[str] = []

        from pathlib import Path

        for raw in paths:
            p = Path(raw)
            if p.is_dir():
                folders.append(str(p))
            elif is_subtitle_file(p):
                subtitle_files.append(str(p))
            elif is_playlist_file(p):
                playlist_files.append(str(p))
            elif is_media_file(p):
                media_files.append(str(p))

        if subtitle_files:
            for sub in subtitle_files:
                self._invoke("load_subtitle", sub)
        if playlist_files:
            for pl in playlist_files:
                self._invoke("import_playlist", pl)
        if folders:
            self._invoke("open_folders", folders)
        if len(media_files) == 1:
            self._invoke("open_single", media_files[0])
        elif len(media_files) > 1:
            self._invoke("open_multiple", media_files)
