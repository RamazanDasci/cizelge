from __future__ import annotations

import json
import sys
from pathlib import Path
from typing import Any, Callable

from PySide6.QtCore import QCoreApplication, QSettings, Qt

from timetable.i18n.catalog import (
    DEFAULT_LOCALE,
    FALLBACK_LOCALES,
    NATIVE_LABELS,
    PROJECT_LOCALE_CODES,
    RTL_LOCALES,
    normalize_locale_code,
)

_SETTINGS_GROUP = "i18n"
_SETTINGS_KEY = "ui_language"

_current_locale = DEFAULT_LOCALE
_catalogs: dict[str, dict[str, str]] = {}
_listeners: list[Callable[[], None]] = []


def _locales_dir() -> Path:
    if getattr(sys, "_MEIPASS", None):
        return Path(sys._MEIPASS) / "timetable" / "i18n" / "locales"
    return Path(__file__).resolve().parent / "locales"


def _load_catalog(locale: str) -> dict[str, str]:
    if locale in _catalogs:
        return _catalogs[locale]
    path = _locales_dir() / f"{locale}.json"
    if not path.is_file():
        _catalogs[locale] = {}
        return _catalogs[locale]
    with path.open(encoding="utf-8") as handle:
        data = json.load(handle)
    if not isinstance(data, dict):
        _catalogs[locale] = {}
        return _catalogs[locale]
    catalog = {str(key): str(value) for key, value in data.items()}
    _catalogs[locale] = catalog
    return catalog


def preload_catalogs() -> None:
    for locale in PROJECT_LOCALE_CODES:
        _load_catalog(locale)


def current_language() -> str:
    return _current_locale


def locale_candidates() -> list[tuple[str, str]]:
    return [(code, NATIVE_LABELS[code]) for code in PROJECT_LOCALE_CODES]


def add_language_listener(callback: Callable[[], None]) -> None:
    if callback not in _listeners:
        _listeners.append(callback)


def remove_language_listener(callback: Callable[[], None]) -> None:
    if callback in _listeners:
        _listeners.remove(callback)


def _notify_listeners() -> None:
    for callback in list(_listeners):
        callback()


def apply_layout_direction() -> None:
    application = QCoreApplication.instance()
    if application is None:
        return
    if _current_locale in RTL_LOCALES:
        application.setLayoutDirection(Qt.LayoutDirection.RightToLeft)
    else:
        application.setLayoutDirection(Qt.LayoutDirection.LeftToRight)


def tr(key: str, /, **kwargs: Any) -> str:
    chains = (_current_locale, *FALLBACK_LOCALES)
    text = key
    for locale in chains:
        catalog = _load_catalog(locale)
        if key in catalog:
            text = catalog[key]
            break
    if kwargs:
        try:
            return text.format(**kwargs)
        except KeyError:
            return text
    return text


def init_i18n(locale: str | None = None) -> str:
    global _current_locale
    preload_catalogs()
    if locale is not None:
        _current_locale = normalize_locale_code(locale)
    else:
        settings = QSettings()
        settings.beginGroup(_SETTINGS_GROUP)
        stored = settings.value(_SETTINGS_KEY, DEFAULT_LOCALE)
        settings.endGroup()
        _current_locale = normalize_locale_code(str(stored))
    apply_layout_direction()
    return _current_locale


def set_language(locale: str) -> str:
    global _current_locale
    normalized = normalize_locale_code(locale)
    if normalized == _current_locale:
        return _current_locale
    _current_locale = normalized
    settings = QSettings()
    settings.beginGroup(_SETTINGS_GROUP)
    settings.setValue(_SETTINGS_KEY, normalized)
    settings.endGroup()
    apply_layout_direction()
    _notify_listeners()
    return _current_locale
