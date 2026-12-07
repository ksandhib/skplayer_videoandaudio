"""Tests for ShortcutManager and MouseInteractionManager."""

from __future__ import annotations

from PySide6.QtWidgets import QWidget

from sk_player.input.mouse_manager import MouseInteractionManager
from sk_player.input.shortcut_manager import ShortcutManager


def test_shortcuts_binding_and_override(qapp, temp_settings) -> None:
    host = QWidget()
    sm = ShortcutManager(temp_settings)
    sm.bind_host(host)
    called = []
    sm.register_action("play_pause", lambda: called.append(True))
    assert sm.set_binding("play_pause", "K")[0] is True
    assert sm.get_key_for("play_pause") == "K"
    sm.reset_defaults()
    assert sm.get_key_for("play_pause") == "Space"


def test_mouse_wheel_volume_and_seek(temp_settings) -> None:
    mm = MouseInteractionManager(temp_settings)
    events = []
    mm.register_handlers(
        adjust_volume=lambda d: events.append(("vol", d)),
        seek_relative=lambda d: events.append(("seek", d)),
    )
    mm.handle_wheel(120)
    temp_settings.set("mouse.wheel", "seek")
    mm.handle_wheel(-120)
    assert events == [("vol", 5), ("seek", -5.0)]
