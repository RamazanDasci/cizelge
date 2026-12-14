from __future__ import annotations

import re


ACADEMIC_YEAR_PATTERN = re.compile(r"^(\d{4})-(\d{4})$")
MIN_ACADEMIC_START_YEAR = 1900
MAX_ACADEMIC_START_YEAR = 2100


def normalize_academic_year(value: str) -> str:
    text = str(value or "").strip()
    for dash in ("–", "—", "−"):
        text = text.replace(dash, "-")
    return re.sub(r"\s*-\s*", "-", text)


def validate_academic_year(value: str) -> str | None:
    normalized = normalize_academic_year(value)
    if not normalized:
        return "Akademik yıl zorunludur."

    match = ACADEMIC_YEAR_PATTERN.fullmatch(normalized)
    if not match:
        return "Akademik yıl YYYY-YYYY biçiminde olmalıdır. Örnek: 2026-2027"

    start_year = int(match.group(1))
    end_year = int(match.group(2))
    if start_year < MIN_ACADEMIC_START_YEAR or start_year > MAX_ACADEMIC_START_YEAR:
        return (
            f"Akademik yıl {MIN_ACADEMIC_START_YEAR} ile "
            f"{MAX_ACADEMIC_START_YEAR} arasında olmalıdır."
        )
    if end_year != start_year + 1:
        return f"Yıllar ardışık olmalıdır. Örnek: {start_year}-{start_year + 1}"
    return None


def format_academic_year(value: str, *, fallback: str = "2026-2027") -> str:
    normalized = normalize_academic_year(value)
    if validate_academic_year(normalized):
        return fallback
    return normalized
