from __future__ import annotations

import csv
import re
from dataclasses import dataclass
from datetime import datetime
from io import StringIO
from typing import Any

from timetable.domain.models import Branch, Lesson, LessonHour, Project, Room, Teacher


BULK_HEADERS = {
    "teacher": ("Kod", "Ad Soyad"),
    "branch": ("Şube", "Sınıf Seviyesi"),
    "room": ("Oda Adı", "Oda Türü", "Kapasite"),
    "hour": ("Ders No", "Başlangıç", "Bitiş"),
    "lesson": (
        "Kod",
        "Ders Adı",
        "Şube",
        "Öğretmen Kodları",
        "Haftalık Saat",
        "Blok Deseni",
        "Oda Türü",
    ),
}

BULK_EXAMPLES = {
    "teacher": ("MAT01", "Ayşe Yılmaz"),
    "branch": ("9-A", "9"),
    "room": ("Fen Laboratuvarı", "Fen Laboratuvarı", "24"),
    "hour": ("1", "08:30", "09:10"),
    "lesson": ("MAT", "Matematik", "9-A", "MAT01|MAT02", "5", "2+2+1", "Standart"),
}

BULK_FIELD_HINTS = {
    "teacher": ("Örn. MAT01", "Ad soyad"),
    "branch": ("Örn. 9-A", "Örn. 9"),
    "room": ("Oda adı", "Standart", "24"),
    "hour": ("1", "08:30", "09:10"),
    "lesson": (
        "MAT",
        "Matematik",
        "9-A",
        "MAT01|MAT02",
        "5",
        "2+2+1",
        "Standart",
    ),
}

BULK_INITIAL_ROWS = {
    "teacher": 5,
    "branch": 5,
    "room": 4,
    "hour": 4,
    "lesson": 3,
}


class BulkImportError(ValueError):
    pass


@dataclass(frozen=True, slots=True)
class BulkMergeResult:
    added: int = 0
    updated: int = 0
    skipped: int = 0


ROOM_TYPE_ALIASES = {
    "": "",
    "belirtilmemis": "",
    "standart": "standard",
    "standard": "standard",
    "derslik": "classroom",
    "classroom": "classroom",
    "fenlaboratuvari": "science_lab",
    "sciencelab": "science_lab",
    "bilgisayarlaboratuvari": "computer_lab",
    "computerlab": "computer_lab",
    "sporsalonu": "gym",
    "gym": "gym",
    "muzikodasi": "music_room",
    "musicroom": "music_room",
}


def _normalized(value: Any) -> str:
    text = str(value or "").strip().casefold()
    text = text.translate(str.maketrans("çğıöşü", "cgiosu"))
    return re.sub(r"[^a-z0-9]+", "", text)


def _detect_delimiter(text: str) -> str:
    first_line = next((line for line in text.splitlines() if line.strip()), "")
    scores = {delimiter: first_line.count(delimiter) for delimiter in ("\t", ";", ",")}
    delimiter, count = max(scores.items(), key=lambda item: item[1])
    return delimiter if count else "\t"


def _read_rows(text: str, entity_type: str) -> list[tuple[int, list[str]]]:
    expected = BULK_HEADERS[entity_type]
    reader = csv.reader(StringIO(text.lstrip("\ufeff")), delimiter=_detect_delimiter(text))
    rows = [
        (line_number, [cell.strip() for cell in row])
        for line_number, row in enumerate(reader, start=1)
        if any(cell.strip() for cell in row)
    ]
    if not rows:
        raise BulkImportError("İçe aktarılacak en az bir veri satırı girin.")

    first_values = rows[0][1]
    header_matches = sum(
        _normalized(value) == _normalized(header)
        for value, header in zip(first_values, expected)
    )
    if header_matches >= max(1, len(expected) // 2):
        rows = rows[1:]
    if not rows:
        raise BulkImportError("Başlık satırının altında veri bulunamadı.")

    normalized_rows: list[tuple[int, list[str]]] = []
    for line_number, row in rows:
        if len(row) > len(expected):
            raise BulkImportError(
                f"{line_number}. satırda beklenenden fazla sütun var "
                f"({len(row)} yerine {len(expected)})."
            )
        normalized_rows.append(
            (line_number, row + [""] * (len(expected) - len(row)))
        )
    return normalized_rows


def filter_empty_rows(rows: list[list[str]]) -> list[list[str]]:
    return [list(row) for row in rows if any(str(cell).strip() for cell in row)]


def table_rows_to_text(entity_type: str, rows: list[list[str]]) -> str:
    expected = BULK_HEADERS[entity_type]
    lines = ["\t".join(expected)]
    for row in filter_empty_rows(rows):
        normalized = list(row[: len(expected)]) + [""] * max(0, len(expected) - len(row))
        lines.append("\t".join(normalized[: len(expected)]))
    return "\n".join(lines)


def parse_bulk_table_rows(
    entity_type: str,
    rows: list[list[str]],
    project: Project,
) -> list[Teacher | Branch | Room | LessonHour | Lesson]:
    filtered = filter_empty_rows(rows)
    if not filtered:
        raise BulkImportError("En az bir veri satırı girin.")
    return parse_bulk_entities(entity_type, table_rows_to_text(entity_type, filtered), project)


def suggest_bulk_row(entity_type: str, project: Project, *, index: int = 0) -> list[str]:
    hints = list(BULK_FIELD_HINTS[entity_type])
    if entity_type == "hour":
        existing = sorted(project.lesson_hours, key=lambda item: item.number)
        number = (existing[-1].number + 1) if existing else index + 1
        hints[0] = str(number)
        if existing:
            hints[1] = existing[-1].start_time
            hints[2] = existing[-1].end_time
    elif entity_type == "lesson" and project.branches:
        hints[2] = project.branches[0].name
    return hints


def bulk_row_count_label(entity_type: str, row_count: int) -> str:
    label = {
        "teacher": "öğretmen",
        "branch": "şube",
        "room": "oda",
        "hour": "ders saati",
        "lesson": "ders",
    }[entity_type]
    return f"{row_count} {label} satırı"


def _integer(value: str, line_number: int, label: str, minimum: int = 0) -> int:
    try:
        number = int(value)
    except (TypeError, ValueError) as exc:
        raise BulkImportError(
            f"{line_number}. satır: {label} tam sayı olmalıdır."
        ) from exc
    if number < minimum:
        raise BulkImportError(
            f"{line_number}. satır: {label} en az {minimum} olmalıdır."
        )
    return number


def _time(value: str, line_number: int, label: str) -> str:
    try:
        return datetime.strptime(value.strip(), "%H:%M").strftime("%H:%M")
    except ValueError as exc:
        raise BulkImportError(
            f"{line_number}. satır: {label} SS:DD biçiminde olmalıdır."
        ) from exc


def normalize_room_type(value: str) -> str:
    normalized = _normalized(value)
    if normalized in ROOM_TYPE_ALIASES:
        return ROOM_TYPE_ALIASES[normalized]
    return re.sub(r"[^a-z0-9]+", "_", value.strip().casefold()).strip("_")


def parse_bulk_entities(
    entity_type: str,
    text: str,
    project: Project,
) -> list[Teacher | Branch | Room | LessonHour | Lesson]:
    if entity_type not in BULK_HEADERS:
        raise BulkImportError("Desteklenmeyen toplu veri türü.")
    rows = _read_rows(text, entity_type)
    result: list[Teacher | Branch | Room | LessonHour | Lesson] = []

    branch_by_name = {_normalized(item.name): item for item in project.branches}
    teacher_by_code = {
        _normalized(item.code): item for item in project.teachers if item.code
    }
    teacher_by_name = {_normalized(item.name): item for item in project.teachers}

    for line_number, row in rows:
        if entity_type == "teacher":
            code, name = row
            if not name:
                raise BulkImportError(
                    f"{line_number}. satır: Öğretmen adı zorunludur."
                )
            result.append(Teacher(code=code, name=name))
            continue

        if entity_type == "branch":
            name, grade_level = row
            if not name:
                raise BulkImportError(f"{line_number}. satır: Şube adı zorunludur.")
            result.append(Branch(name=name, grade_level=grade_level))
            continue

        if entity_type == "room":
            name, room_type, capacity = row
            if not name:
                raise BulkImportError(f"{line_number}. satır: Oda adı zorunludur.")
            result.append(
                Room(
                    name=name,
                    room_type=normalize_room_type(room_type) or "standard",
                    capacity=_integer(capacity or "0", line_number, "Kapasite"),
                )
            )
            continue

        if entity_type == "hour":
            number, start_time, end_time = row
            start = _time(start_time, line_number, "Başlangıç")
            end = _time(end_time, line_number, "Bitiş")
            if end <= start:
                raise BulkImportError(
                    f"{line_number}. satır: Bitiş saati başlangıçtan sonra olmalıdır."
                )
            result.append(
                LessonHour(
                    number=_integer(number, line_number, "Ders no", 1),
                    start_time=start,
                    end_time=end,
                )
            )
            continue

        code, name, branch_name, teacher_codes, weekly_hours, block_pattern, room_type = row
        if not name:
            raise BulkImportError(f"{line_number}. satır: Ders adı zorunludur.")
        branch = branch_by_name.get(_normalized(branch_name))
        if branch is None:
            raise BulkImportError(
                f"{line_number}. satır: “{branch_name}” adlı şube bulunamadı."
            )
        teacher_ids: list[str] = []
        missing_teachers: list[str] = []
        for token in re.split(r"[|/]", teacher_codes):
            token = token.strip()
            if not token:
                continue
            teacher = teacher_by_code.get(_normalized(token)) or teacher_by_name.get(
                _normalized(token)
            )
            if teacher is None:
                missing_teachers.append(token)
            elif teacher.id not in teacher_ids:
                teacher_ids.append(teacher.id)
        if missing_teachers:
            raise BulkImportError(
                f"{line_number}. satır: Öğretmen bulunamadı: "
                f"{', '.join(missing_teachers)}."
            )
        if not teacher_ids:
            raise BulkImportError(
                f"{line_number}. satır: En az bir öğretmen kodu yazılmalıdır."
            )
        weekly = _integer(weekly_hours, line_number, "Haftalık saat", 1)
        try:
            blocks = [
                int(part.strip())
                for part in block_pattern.split("+")
                if part.strip()
            ]
        except ValueError as exc:
            raise BulkImportError(
                f"{line_number}. satır: Blok deseni 2+2+1 biçiminde olmalıdır."
            ) from exc
        if not blocks or any(item < 1 for item in blocks) or sum(blocks) != weekly:
            raise BulkImportError(
                f"{line_number}. satır: Blok deseni toplamı haftalık saate eşit olmalıdır."
            )
        result.append(
            Lesson(
                code=code,
                name=name,
                branch_id=branch.id,
                teacher_ids=teacher_ids,
                weekly_hours=weekly,
                block_pattern="+".join(str(item) for item in blocks),
                room_type=normalize_room_type(room_type),
            )
        )
    return result


def bulk_entity_rows(
    entity_type: str,
    items: list[Teacher | Branch | Room | LessonHour | Lesson],
    project: Project,
) -> list[list[str]]:
    branch_names = {item.id: item.name for item in project.branches}
    teacher_codes = {
        item.id: item.code or item.name for item in project.teachers
    }
    rows: list[list[str]] = []
    for item in items:
        if isinstance(item, Teacher):
            rows.append([item.code, item.name])
        elif isinstance(item, Branch):
            rows.append([item.name, item.grade_level])
        elif isinstance(item, Room):
            rows.append([item.name, item.room_type, str(item.capacity)])
        elif isinstance(item, LessonHour):
            rows.append([str(item.number), item.start_time, item.end_time])
        elif isinstance(item, Lesson):
            rows.append(
                [
                    item.code,
                    item.name,
                    branch_names.get(item.branch_id, "—"),
                    "|".join(teacher_codes.get(value, "?") for value in item.teacher_ids),
                    str(item.weekly_hours),
                    item.block_pattern,
                    item.room_type,
                ]
            )
    return rows


def _entity_key(entity_type: str, item: Any) -> tuple[Any, ...]:
    if entity_type == "teacher":
        return (
            "code",
            _normalized(item.code),
        ) if item.code else ("name", _normalized(item.name))
    if entity_type == "branch":
        return (_normalized(item.name),)
    if entity_type == "room":
        return (_normalized(item.name),)
    if entity_type == "hour":
        return (int(item.number),)
    if item.code:
        return ("code", _normalized(item.code))
    return ("lesson", _normalized(item.name), item.branch_id)


def merge_bulk_entities(
    project: Project,
    entity_type: str,
    items: list[Teacher | Branch | Room | LessonHour | Lesson],
    *,
    update_existing: bool,
) -> BulkMergeResult:
    collection = {
        "teacher": project.teachers,
        "branch": project.branches,
        "room": project.rooms,
        "hour": project.lesson_hours,
        "lesson": project.lessons,
    }[entity_type]
    added = updated = skipped = 0
    for incoming in items:
        key = _entity_key(entity_type, incoming)
        index = next(
            (
                position
                for position, existing in enumerate(collection)
                if _entity_key(entity_type, existing) == key
            ),
            -1,
        )
        if index < 0:
            collection.append(incoming)
            added += 1
        elif update_existing:
            incoming.id = collection[index].id
            collection[index] = incoming
            updated += 1
        else:
            skipped += 1
    return BulkMergeResult(added=added, updated=updated, skipped=skipped)
