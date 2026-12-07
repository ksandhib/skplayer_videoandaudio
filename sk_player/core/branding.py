"""Branding and official SK Player logo/icon resolution."""

from __future__ import annotations

import os
import sys
from pathlib import Path
from typing import Optional

from PySide6.QtCore import Qt
from PySide6.QtGui import QIcon, QPainter, QPixmap
from PySide6.QtSvg import QSvgRenderer


def get_app_root() -> Path:
    if getattr(sys, "frozen", False):
        meipass = getattr(sys, "_MEIPASS", None)
        if meipass:
            return Path(meipass)
        return Path(sys.executable).resolve().parent
    return Path(__file__).resolve().parents[2]


def get_executable_dir() -> Path:
    if getattr(sys, "frozen", False):
        return Path(sys.executable).resolve().parent
    return Path(__file__).resolve().parents[2]


def is_portable_mode() -> bool:
    if os.environ.get("SKPLAYER_PORTABLE") == "1":
        return True
    exe_dir = get_executable_dir()
    return (exe_dir / "portable.flag").exists() or (exe_dir / "SKPlayer_Portable.flag").exists()


def get_data_dir(custom_dir: Optional[str] = None) -> Path:
    if custom_dir:
        p = Path(custom_dir).expanduser()
        p.mkdir(parents=True, exist_ok=True)
        return p
    if is_portable_mode():
        p = get_executable_dir() / "data"
        p.mkdir(parents=True, exist_ok=True)
        return p
    local_app_data = os.environ.get("LOCALAPPDATA") or str(Path.home() / "AppData" / "Local")
    p = Path(local_app_data) / "SK Player"
    p.mkdir(parents=True, exist_ok=True)
    return p


def get_branding_dir() -> Path:
    exe_branding = get_executable_dir() / "assets" / "branding"
    if exe_branding.exists():
        return exe_branding
    return get_app_root() / "assets" / "branding"


def get_i18n_dir() -> Path:
    exe_i18n = get_executable_dir() / "assets" / "i18n"
    if exe_i18n.exists():
        return exe_i18n
    return get_app_root() / "assets" / "i18n"


def get_logo_png_path() -> Optional[Path]:
    p = get_branding_dir() / "logo.png"
    return p if p.exists() else None


def get_logo_mark_path() -> Optional[Path]:
    p = get_branding_dir() / "logo_mark.png"
    return p if p.exists() else get_logo_png_path()


def get_logo_svg_path() -> Optional[Path]:
    p = get_branding_dir() / "logo.svg"
    return p if p.exists() else None


def get_icon_path() -> Optional[Path]:
    p = get_branding_dir() / "app_icon.ico"
    return p if p.exists() else None


def _scale_pixmap(pix: QPixmap, max_width: int, max_height: int, dpr: float = 1.0) -> QPixmap:
    if pix.isNull():
        return pix
    tw = max(1, int(round(max_width * dpr)))
    th = max(1, int(round(max_height * dpr)))
    scaled = pix.scaled(
        tw,
        th,
        Qt.AspectRatioMode.KeepAspectRatio,
        Qt.TransformationMode.SmoothTransformation,
    )
    scaled.setDevicePixelRatio(dpr)
    return scaled


def load_logo_pixmap(size: int = 128, max_width: Optional[int] = None, dpr: float = 1.0) -> QPixmap:
    target_w = max_width if max_width is not None else int(size * 1.4)
    target_h = size

    png_path = get_logo_png_path()
    if png_path is not None:
        pix = QPixmap(str(png_path))
        if not pix.isNull():
            return _scale_pixmap(pix, target_w, target_h, dpr=dpr)

    svg_path = get_logo_svg_path()
    if svg_path is not None:
        renderer = QSvgRenderer(str(svg_path))
        if renderer.isValid():
            pix = QPixmap(target_w, target_h)
            pix.fill(Qt.GlobalColor.transparent)
            painter = QPainter(pix)
            renderer.render(painter)
            painter.end()
            return pix

    pix = QPixmap(target_w, target_h)
    pix.fill(Qt.GlobalColor.transparent)
    return pix


def load_mark_pixmap(size: int = 32, dpr: float = 1.0) -> QPixmap:
    mark_path = get_logo_mark_path()
    if mark_path is not None:
        pix = QPixmap(str(mark_path))
        if not pix.isNull():
            return _scale_pixmap(pix, size, size, dpr=dpr)
    return load_logo_pixmap(size=size, max_width=size, dpr=dpr)


def load_app_icon() -> QIcon:
    ico_path = get_icon_path()
    if ico_path is not None:
        icon = QIcon(str(ico_path))
        if not icon.isNull():
            return icon

    mark_path = get_logo_mark_path()
    if mark_path is not None:
        icon = QIcon(str(mark_path))
        if not icon.isNull():
            return icon

    return QIcon(load_logo_pixmap(256))
