"""Tests for Windows file association helpers and diagnostics."""

from __future__ import annotations

from sk_player.platform.windows_assoc import (
    ASSOCIATED_EXTENSIONS,
    get_association_status,
    get_default_player_instructions,
)


def test_windows_assoc_metadata() -> None:
    assert ".mp4" in ASSOCIATED_EXTENSIONS
    assert ".mp3" in ASSOCIATED_EXTENSIONS
    assert ".mkv" in ASSOCIATED_EXTENSIONS
    status = get_association_status()
    assert status.total_supported == len(ASSOCIATED_EXTENSIONS)
    instr = get_default_player_instructions()
    assert isinstance(instr, dict)
    assert any("Windows" in step for step in instr.get("steps", []))
