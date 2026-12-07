"""Logging and diagnostics service for SK Player."""

from __future__ import annotations

import logging
import platform
import sys
import zipfile
from datetime import datetime
from logging.handlers import RotatingFileHandler
from pathlib import Path
from typing import Optional

from sk_player.core.branding import get_data_dir, is_portable_mode
from sk_player.version import APP_NAME, APP_VERSION


_LOG_FORMAT = "%(asctime)s | %(levelname)-8s | %(name)s | %(message)s"
_INITIALIZED = False


def get_logs_dir() -> Path:
    logs_dir = get_data_dir() / "logs"
    logs_dir.mkdir(parents=True, exist_ok=True)
    return logs_dir


def get_main_log_path() -> Path:
    return get_logs_dir() / "sk_player.log"


def setup_logging(level: str = "INFO") -> logging.Logger:
    global _INITIALIZED
    root = logging.getLogger("sk_player")
    numeric_level = getattr(logging, level.upper(), logging.INFO)
    root.setLevel(numeric_level)

    if _INITIALIZED:
        for handler in root.handlers:
            handler.setLevel(numeric_level)
        return root

    formatter = logging.Formatter(_LOG_FORMAT)
    log_file = get_main_log_path()
    file_handler = RotatingFileHandler(
        log_file,
        maxBytes=5 * 1024 * 1024,
        backupCount=4,
        encoding="utf-8",
    )
    file_handler.setFormatter(formatter)
    file_handler.setLevel(numeric_level)
    root.addHandler(file_handler)

    stream_handler = logging.StreamHandler(sys.stderr)
    stream_handler.setFormatter(formatter)
    stream_handler.setLevel(numeric_level)
    root.addHandler(stream_handler)

    _INITIALIZED = True
    root.info(
        "%s v%s starting (Python %s, %s, portable=%s)",
        APP_NAME,
        APP_VERSION,
        platform.python_version(),
        platform.platform(),
        is_portable_mode(),
    )
    return root


def get_logger(name: str) -> logging.Logger:
    if not _INITIALIZED:
        setup_logging()
    return logging.getLogger(f"sk_player.{name}")


def install_exception_hook(on_fatal: Optional[callable] = None) -> None:
    logger = get_logger("crash")

    def _hook(exc_type, exc_value, exc_tb):
        if issubclass(exc_type, KeyboardInterrupt):
            sys.__excepthook__(exc_type, exc_value, exc_tb)
            return
        logger.critical("Unhandled exception", exc_info=(exc_type, exc_value, exc_tb))
        if on_fatal is not None:
            try:
                on_fatal(exc_type, exc_value, exc_tb)
            except Exception:
                pass

    sys.excepthook = _hook


def export_diagnostics(target_zip: Path, extra_info: Optional[dict] = None) -> Path:
    target_zip.parent.mkdir(parents=True, exist_ok=True)
    data_dir = get_data_dir()
    logs_dir = get_logs_dir()

    summary_lines = [
        f"Application: {APP_NAME} {APP_VERSION}",
        f"Exported: {datetime.now().isoformat()}",
        f"OS: {platform.platform()}",
        f"Python: {platform.python_version()}",
        f"Architecture: {platform.machine()}",
        f"Portable Mode: {is_portable_mode()}",
        f"Data Directory: {data_dir}",
    ]
    if extra_info:
        summary_lines.append("")
        summary_lines.append("=== Runtime Diagnostics ===")
        for k, v in extra_info.items():
            summary_lines.append(f"{k}: {v}")

    with zipfile.ZipFile(target_zip, "w", compression=zipfile.ZIP_DEFLATED) as zf:
        zf.writestr("system_info.txt", "\n".join(summary_lines))
        for log_file in logs_dir.glob("*.log*"):
            zf.write(log_file, arcname=f"logs/{log_file.name}")
        settings_file = data_dir / "settings.json"
        if settings_file.exists():
            zf.write(settings_file, arcname="settings.json")

    return target_zip
