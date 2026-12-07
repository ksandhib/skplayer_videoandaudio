"""Supported media extensions, file type helpers, and stream URL validation."""

from __future__ import annotations

from pathlib import Path
from typing import FrozenSet
from urllib.parse import urlparse

VIDEO_EXTENSIONS: FrozenSet[str] = frozenset({
    ".mp4", ".mkv", ".avi", ".mov", ".wmv", ".flv", ".webm",
    ".mpeg", ".mpg", ".m4v", ".ts", ".mts", ".3gp", ".vob",
    ".ogv", ".asf", ".divx",
})

AUDIO_EXTENSIONS: FrozenSet[str] = frozenset({
    ".mp3", ".wav", ".flac", ".aac", ".m4a", ".ogg",
    ".opus", ".wma", ".aiff", ".alac",
})

SUBTITLE_EXTENSIONS: FrozenSet[str] = frozenset({
    ".srt", ".ass", ".ssa", ".vtt", ".sub", ".idx",
})

PLAYLIST_EXTENSIONS: FrozenSet[str] = frozenset({
    ".m3u", ".m3u8",
})

ALL_MEDIA_EXTENSIONS: FrozenSet[str] = VIDEO_EXTENSIONS | AUDIO_EXTENSIONS

SUPPORTED_STREAM_SCHEMES: FrozenSet[str] = frozenset({
    "http", "https", "rtsp", "rtsps", "rtp", "rtmp", "udp", "mms", "mmsh",
})


def is_video_file(path: str | Path) -> bool:
    return Path(path).suffix.lower() in VIDEO_EXTENSIONS


def is_audio_file(path: str | Path) -> bool:
    return Path(path).suffix.lower() in AUDIO_EXTENSIONS


def is_media_file(path: str | Path) -> bool:
    return Path(path).suffix.lower() in ALL_MEDIA_EXTENSIONS


def is_subtitle_file(path: str | Path) -> bool:
    return Path(path).suffix.lower() in SUBTITLE_EXTENSIONS


def is_playlist_file(path: str | Path) -> bool:
    return Path(path).suffix.lower() in PLAYLIST_EXTENSIONS


def classify_media(path: str) -> str:
    if is_stream_url(path):
        return "stream"
    ext = Path(path).suffix.lower()
    if ext in AUDIO_EXTENSIONS:
        return "audio"
    return "video"


def is_stream_url(source: str) -> bool:
    if not source or "://" not in source:
        return False
    parsed = urlparse(source.strip())
    return parsed.scheme.lower() in SUPPORTED_STREAM_SCHEMES and bool(parsed.netloc)


def validate_stream_url(url: str) -> tuple[bool, str]:
    cleaned = url.strip()
    if not cleaned:
        return False, "Please enter a stream URL."
    parsed = urlparse(cleaned)
    scheme = parsed.scheme.lower()
    if not scheme:
        return False, "URL must include a protocol such as http://, https://, or rtsp://."
    if scheme not in SUPPORTED_STREAM_SCHEMES:
        return (
            False,
            f"Unsupported stream protocol '{scheme}'. Supported protocols: "
            + ", ".join(sorted(SUPPORTED_STREAM_SCHEMES)),
        )
    if not parsed.netloc:
        return False, "Stream URL is missing a host name."
    return True, cleaned


def build_file_dialog_filter() -> str:
    vid = " ".join(f"*{e}" for e in sorted(VIDEO_EXTENSIONS))
    aud = " ".join(f"*{e}" for e in sorted(AUDIO_EXTENSIONS))
    all_m = f"{vid} {aud}"
    return f"All Media Files ({all_m});;Video Files ({vid});;Audio Files ({aud});;All Files (*.*)"


def build_subtitle_dialog_filter() -> str:
    subs = " ".join(f"*{e}" for e in sorted(SUBTITLE_EXTENSIONS))
    return f"Subtitle Files ({subs});;All Files (*.*)"
