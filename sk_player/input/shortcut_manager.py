"""Configurable keyboard shortcut manager with conflict detection."""

from __future__ import annotations

from typing import Callable, Dict, List, Optional, Tuple

from PySide6.QtCore import QObject, Qt, Signal
from PySide6.QtGui import QKeySequence, QShortcut
from PySide6.QtWidgets import QWidget

from sk_player.core.settings_manager import DEFAULT_SETTINGS, SettingsManager

SHORTCUT_DESCRIPTIONS: Dict[str, str] = {
    "play_pause": "Play / Pause",
    "fullscreen": "Toggle Fullscreen",
    "exit_fullscreen": "Exit Fullscreen",
    "open_file": "Open File",
    "open_folder": "Open Folder",
    "toggle_playlist": "Toggle Playlist",
    "open_stream": "Open Network Stream",
    "media_info": "Show Media Information",
    "screenshot": "Capture Screenshot",
    "mute": "Mute / Unmute",
    "volume_up": "Increase Volume",
    "volume_down": "Decrease Volume",
    "seek_backward": "Seek Backward",
    "seek_forward": "Seek Forward",
    "prev_item_alt": "Previous Item (Shift+Left)",
    "next_item_alt": "Next Item (Shift+Right)",
    "prev_playlist": "Previous Playlist Item",
    "next_playlist": "Next Playlist Item",
    "speed_down": "Decrease Playback Speed",
    "speed_up": "Increase Playback Speed",
    "speed_reset": "Reset Playback Speed (1.0x)",
    "next_item": "Next Track / Video",
    "prev_item": "Previous Track / Video",
    "repeat": "Cycle Repeat Mode",
    "subtitle_toggle": "Toggle Subtitles",
    "subtitle_delay_down": "Decrease Subtitle Delay",
    "subtitle_delay_up": "Increase Subtitle Delay",
    "audio_track": "Cycle Audio Track",
    "aspect_cycle": "Cycle Aspect Ratio",
    "crop_cycle": "Cycle Crop Mode",
    "video_settings": "Open Video Settings",
    "quit": "Quit SK Player",
    "frame_step": "Next Frame",
    "frame_back_step": "Previous Frame",
    "ab_loop": "Toggle A-B Loop",
    "mini_player": "Toggle Mini Player",
}


class ShortcutManager(QObject):
    """Registers QShortcuts on the main window, detects conflicts, and persists bindings."""

    shortcuts_updated = Signal()

    def __init__(self, settings: SettingsManager, parent: Optional[QObject] = None) -> None:
        super().__init__(parent)
        self.settings = settings
        self._host: Optional[QWidget] = None
        self._callbacks: Dict[str, Callable[[], None]] = {}
        self._shortcuts: Dict[str, QShortcut] = {}

    def bind_host(self, host_widget: QWidget) -> None:
        self._host = host_widget
        self.rebuild_shortcuts()

    def register_action(self, action_id: str, callback: Callable[[], None]) -> None:
        self._callbacks[action_id] = callback
        if self._host is not None:
            self._bind_single(action_id)

    def get_bindings(self) -> Dict[str, str]:
        defaults = DEFAULT_SETTINGS["keyboard"]["shortcuts"]
        stored = self.settings.get("keyboard.shortcuts", {}) or {}
        merged = dict(defaults)
        merged.update({k: str(v) for k, v in stored.items()})
        return merged

    def get_key_for(self, action_id: str) -> str:
        return self.get_bindings().get(action_id, "")

    def find_conflict(self, action_id: str, key_sequence: str) -> Optional[str]:
        norm = QKeySequence(key_sequence).toString(QKeySequence.SequenceFormat.PortableText)
        if not norm:
            return None
        for existing_id, existing_seq in self.get_bindings().items():
            if existing_id == action_id:
                continue
            existing_norm = QKeySequence(existing_seq).toString(QKeySequence.SequenceFormat.PortableText)
            if existing_norm == norm:
                return existing_id
        return None

    def set_binding(self, action_id: str, key_sequence: str) -> Tuple[bool, Optional[str]]:
        norm = QKeySequence(key_sequence).toString(QKeySequence.SequenceFormat.PortableText)
        if norm:
            conflict = self.find_conflict(action_id, norm)
            if conflict is not None:
                return False, conflict
        bindings = self.get_bindings()
        bindings[action_id] = norm
        self.settings.set("keyboard.shortcuts", bindings)
        self.rebuild_shortcuts()
        self.shortcuts_updated.emit()
        return True, None

    def reset_defaults(self) -> None:
        self.settings.set("keyboard.shortcuts", dict(DEFAULT_SETTINGS["keyboard"]["shortcuts"]))
        self.rebuild_shortcuts()
        self.shortcuts_updated.emit()

    def rebuild_shortcuts(self) -> None:
        for sc in self._shortcuts.values():
            sc.setEnabled(False)
            sc.deleteLater()
        self._shortcuts.clear()
        if self._host is None:
            return
        for action_id in self._callbacks:
            self._bind_single(action_id)

    def _bind_single(self, action_id: str) -> None:
        if self._host is None or action_id not in self._callbacks:
            return
        old = self._shortcuts.pop(action_id, None)
        if old is not None:
            old.setEnabled(False)
            old.deleteLater()

        seq_str = self.get_key_for(action_id)
        if not seq_str:
            return
        sc = QShortcut(QKeySequence(seq_str), self._host)
        sc.setContext(Qt.ShortcutContext.WindowShortcut)
        sc.activated.connect(self._callbacks[action_id])
        self._shortcuts[action_id] = sc

    def list_items(self) -> List[Tuple[str, str, str]]:
        bindings = self.get_bindings()
        return [
            (action_id, SHORTCUT_DESCRIPTIONS.get(action_id, action_id), bindings.get(action_id, ""))
            for action_id in SHORTCUT_DESCRIPTIONS
        ]
