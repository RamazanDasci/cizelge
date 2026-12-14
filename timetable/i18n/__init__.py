from timetable.i18n.catalog import (
    DEFAULT_LOCALE,
    NATIVE_LABELS,
    PROJECT_LOCALE_CODES,
    normalize_locale_code,
)
from timetable.i18n.translator import (
    add_language_listener,
    current_language,
    init_i18n,
    locale_candidates,
    remove_language_listener,
    set_language,
    tr,
)

__all__ = [
    "DEFAULT_LOCALE",
    "NATIVE_LABELS",
    "PROJECT_LOCALE_CODES",
    "add_language_listener",
    "current_language",
    "init_i18n",
    "locale_candidates",
    "normalize_locale_code",
    "remove_language_listener",
    "set_language",
    "tr",
]
