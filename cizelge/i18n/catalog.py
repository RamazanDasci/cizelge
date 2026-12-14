from __future__ import annotations

# Arayüz dilleri. Yeni dil: locales/<kod>.json ekleyip buraya yazın.
PROJECT_LOCALE_CODES: tuple[str, ...] = (
    "tr",
    "en",
    "ar",
    "de",
    "es",
    "fr",
    "hi",
    "it",
    "pt",
    "ru",
    "zh",
)

LOCALE_ALIASES: dict[str, str] = {
    "tr-tr": "tr",
    "tr_TR": "tr",
    "en-us": "en",
    "en_US": "en",
    "ar-AE": "ar",
    "ar-ae": "ar",
    "zh-cn": "zh",
    "zh_CN": "zh",
    "pt-br": "pt",
    "pt_BR": "pt",
}

NATIVE_LABELS: dict[str, str] = {
    "tr": "Türkçe",
    "en": "English",
    "ar": "العربية",
    "de": "Deutsch",
    "es": "Español",
    "fr": "Français",
    "hi": "हिन्दी",
    "it": "Italiano",
    "pt": "Português",
    "ru": "Русский",
    "zh": "中文",
}

RTL_LOCALES: frozenset[str] = frozenset({"ar"})

DEFAULT_LOCALE = "tr"
FALLBACK_LOCALES: tuple[str, ...] = ("en", "tr")


def normalize_locale_code(raw: str | None) -> str:
    value = str(raw or "").strip()
    if not value:
        return DEFAULT_LOCALE
    lowered = value.lower().replace("_", "-")
    if lowered in LOCALE_ALIASES:
        return LOCALE_ALIASES[lowered]
    if value in NATIVE_LABELS:
        return value
    if lowered in NATIVE_LABELS:
        return lowered
    base = lowered.split("-", 1)[0]
    if base in NATIVE_LABELS:
        return base
    return DEFAULT_LOCALE
