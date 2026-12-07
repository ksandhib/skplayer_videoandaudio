"""Tests for PlaylistManager, M3U import/export, and MediaLibraryManager."""

from __future__ import annotations

from pathlib import Path

from PySide6.QtTest import QTest

from sk_player.media.library_manager import MediaLibraryManager
from sk_player.media.playlist_manager import PlaylistManager
from sk_player.media.thumbnail_service import ThumbnailService


def test_playlist_m3u_and_modes(temp_db, temp_settings, tmp_path: Path) -> None:
    pl = PlaylistManager(temp_db, temp_settings)
    f1 = tmp_path / "track1.mp3"
    f2 = tmp_path / "clip2.mp4"
    f1.write_bytes(b"mp3")
    f2.write_bytes(b"mp4")

    added = pl.add_paths([str(f1), str(f2)])
    assert added == 2
    assert len(pl.get_items()) == 2

    m3u_path = tmp_path / "out.m3u8"
    pl.export_m3u(m3u_path)
    assert m3u_path.exists()

    pl_id = pl.create_playlist("Second")
    pl.set_active_playlist(pl_id)
    assert pl.import_m3u(m3u_path) == 2

    assert pl.cycle_repeat_mode() == "all"
    assert pl.cycle_repeat_mode() == "one"
    assert pl.cycle_repeat_mode() == "off"


def test_media_library_scan(qapp, temp_db, temp_settings, tmp_path: Path) -> None:
    import shutil

    test_media = Path(__file__).resolve().parent / "test_media"
    media_dir = tmp_path / "media"
    media_dir.mkdir()
    if (test_media / "sample.mp4").exists():
        shutil.copy2(test_media / "sample.mp4", media_dir / "video_test.mp4")
    else:
        (media_dir / "video_test.mkv").write_bytes(b"mkv")
    if (test_media / "sample.mp3").exists():
        shutil.copy2(test_media / "sample.mp3", media_dir / "audio_test.mp3")
    else:
        (media_dir / "audio_test.flac").write_bytes(b"flac")
    (media_dir / "readme.txt").write_text("ignore", encoding="utf-8")

    temp_settings.set("library.generate_thumbnails", False)
    temp_settings.set("library.watch_folders", False)
    lib = MediaLibraryManager(temp_db, temp_settings, ThumbnailService(tmp_path / "thumbs"))
    done = []
    lib.scan_finished.connect(done.append)
    assert lib.add_folder(str(media_dir), scan_immediately=True) is True
    for _ in range(160):
        QTest.qWait(50)
        if done:
            break
    if lib._worker is not None:
        lib._worker.wait(5000)
    QTest.qWait(50)
    rows = lib.query_items()
    lib.shutdown()
    assert len(rows) == 2
