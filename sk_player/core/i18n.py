"""Multilingual translation manager for SK Player."""

from __future__ import annotations

import json
from dataclasses import dataclass
from typing import Dict, List, Optional

from PySide6.QtCore import QObject, Signal

from sk_player.core.branding import get_i18n_dir
from sk_player.core.logging_service import get_logger

logger = get_logger("i18n")


@dataclass(frozen=True)
class LanguageInfo:
    code: str
    name: str
    native_name: str
    partial: bool
    coverage: float


class TranslationManager(QObject):
    """Loads JSON translation catalogs and notifies UI components on language switch."""

    language_changed = Signal(str)

    def __init__(self, initial_language: str = "en", parent: Optional[QObject] = None) -> None:
        super().__init__(parent)
        self._catalogs: Dict[str, Dict[str, str]] = {}
        self._meta: Dict[str, LanguageInfo] = {}
        self._language = "en"
        self.reload_catalogs()
        self.set_language(initial_language)

    def reload_catalogs(self) -> None:
        i18n_dir = get_i18n_dir()
        self._catalogs.clear()
        self._meta.clear()
        if not i18n_dir.exists():
            logger.warning("i18n directory not found: %s", i18n_dir)
            return

        en_keys_count = 0
        raw_catalogs: Dict[str, dict] = {}
        for path in sorted(i18n_dir.glob("*.json")):
            try:
                data = json.loads(path.read_text(encoding="utf-8"))
                code = path.stem
                raw_catalogs[code] = data
                if code == "en":
                    en_keys_count = len([k for k in data.keys() if not k.startswith("_")])
            except Exception as exc:
                logger.error("Failed to load i18n file %s: %s", path, exc)

        for code, data in raw_catalogs.items():
            meta = data.get("_meta", {}) if isinstance(data.get("_meta"), dict) else {}
            strings = {k: str(v) for k, v in data.items() if not k.startswith("_")}
            self._catalogs[code] = strings
            total = max(en_keys_count, len(strings), 1)
            coverage = min(1.0, len(strings) / total)
            self._meta[code] = LanguageInfo(
                code=code,
                name=str(meta.get("name", code)),
                native_name=str(meta.get("native_name", code)),
                partial=bool(meta.get("partial", code != "en")),
                coverage=coverage,
            )

    @property
    def current_language(self) -> str:
        return self._language

    def available_languages(self) -> List[LanguageInfo]:
        order = ["en", "ta", "lt", "de", "fr", "es"]
        items = list(self._meta.values())
        items.sort(key=lambda info: (order.index(info.code) if info.code in order else 999, info.name))
        return items

    def current_info(self) -> Optional[LanguageInfo]:
        return self._meta.get(self._language)

    def set_language(self, code: str) -> None:
        if code not in self._catalogs:
            logger.warning("Requested language '%s' not available; falling back to 'en'", code)
            code = "en"
        if code != self._language:
            self._language = code
            self.language_changed.emit(code)

    def tr(self, key: str, default: Optional[str] = None, **kwargs) -> str:
        cat = self._catalogs.get(self._language, {})
        en_cat = self._catalogs.get("en", {})
        text = cat.get(key) or en_cat.get(key) or (default if default is not None else key)
        if kwargs:
            try:
                text = text.format(**kwargs)
            except Exception:
                pass
        return text
