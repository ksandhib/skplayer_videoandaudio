"""Local-first update management module for SK Player."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Optional

from sk_player.core.logging_service import get_logger
from sk_player.version import APP_NAME, APP_VERSION

logger = get_logger("updater")


@dataclass
class UpdateCheckResult:
    current_version: str
    latest_version: Optional[str]
    update_available: bool
    message: str
    release_url: str = ""


class UpdateManager:
    """Provides local version inspection and optional user-initiated release checks."""

    def __init__(self, manifest_url: str = "") -> None:
        self.manifest_url = manifest_url.strip()

    @staticmethod
    def _parse_version(ver: str) -> tuple[int, ...]:
        parts = []
        for token in ver.lstrip("vV").split("."):
            digits = "".join(ch for ch in token if ch.isdigit())
            parts.append(int(digits) if digits else 0)
        return tuple(parts)

    def check_for_updates(self) -> UpdateCheckResult:
        if not self.manifest_url:
            return UpdateCheckResult(
                current_version=APP_VERSION,
                latest_version=APP_VERSION,
                update_available=False,
                message=f"{APP_NAME} v{APP_VERSION} is running locally. No remote update feed configured.",
            )
        try:
            import requests

            resp = requests.get(self.manifest_url, timeout=8)
            resp.raise_for_status()
            payload = resp.json()
            latest = str(payload.get("version", APP_VERSION))
            release_url = str(payload.get("url", ""))
            is_newer = self._parse_version(latest) > self._parse_version(APP_VERSION)
            msg = (
                f"Update available: v{latest} (current v{APP_VERSION})."
                if is_newer
                else f"You are running the latest version (v{APP_VERSION})."
            )
            return UpdateCheckResult(
                current_version=APP_VERSION,
                latest_version=latest,
                update_available=is_newer,
                message=msg,
                release_url=release_url,
            )
        except Exception as exc:
            logger.warning("Update check failed: %s", exc)
            return UpdateCheckResult(
                current_version=APP_VERSION,
                latest_version=None,
                update_available=False,
                message=f"Could not check for updates: {exc}",
            )
