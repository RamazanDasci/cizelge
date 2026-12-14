from __future__ import annotations

from timetable.i18n import tr

DAY_KEYS = (
    "monday",
    "tuesday",
    "wednesday",
    "thursday",
    "friday",
    "saturday",
    "sunday",
)

ROOM_TYPE_CODES = (
    "",
    "standard",
    "classroom",
    "science_lab",
    "computer_lab",
    "gym",
    "music_room",
)


def room_type_choices() -> list[tuple[str, str]]:
    return [(room_type_label(code), code) for code in ROOM_TYPE_CODES]


def day_label(day_key: str) -> str:
    key = (day_key or "").strip().lower()
    text = tr(f"day.{key}")
    return text if not text.startswith("day.") else key


def room_type_label(value: str) -> str:
    normalized = (value or "").strip()
    if not normalized:
        return tr("room_type.unset")
    text = tr(f"room_type.{normalized}")
    if text.startswith("room_type."):
        return normalized.replace("_", " ").title()
    return text


def schedule_status_label(value: str) -> str:
    normalized = (value or "unknown").strip().lower()
    text = tr(f"schedule_status.{normalized}")
    if text.startswith("schedule_status."):
        return normalized.replace("_", " ").title()
    return text


ROOM_TYPE_LABELS = {code: "" for code in ROOM_TYPE_CODES}


def refresh_room_type_labels() -> None:
    global ROOM_TYPE_LABELS
    ROOM_TYPE_LABELS = {code: room_type_label(code) for code in ROOM_TYPE_CODES}


refresh_room_type_labels()
