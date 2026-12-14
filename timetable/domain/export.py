"""Üretilen programı yazdırılabilir HTML ya da tablo programlarında açılan CSV olarak verir."""

from __future__ import annotations

import csv
import html
import io
from pathlib import Path

from timetable.domain.models import Project
from timetable.i18n import current_language, tr
from timetable.i18n.catalog import RTL_LOCALES

_STYLE = """
body { font-family: "Segoe UI", Arial, sans-serif; color: #1f2933; margin: 24px; }
h1 { font-size: 20px; margin: 0 0 4px; }
h2 { font-size: 16px; margin: 0 0 8px; }
section { margin-top: 28px; break-inside: avoid; page-break-inside: avoid; }
table { border-collapse: collapse; width: 100%; table-layout: fixed; font-size: 12px; }
th, td { border: 1px solid #9aa5b1; padding: 6px; vertical-align: top; text-align: center; }
th { background: #eef2f4; }
th.hour { width: 90px; font-weight: 600; }
small { display: block; color: #52606d; }
@media print { body { margin: 0; } section { page-break-after: always; margin-top: 0; } }
"""


def _records(project: Project) -> list[dict]:
    """Programdaki her ders saati için adları çözülmüş bir kayıt."""
    lessons = {x.id: x for x in project.lessons}
    branches = {x.id: x.name for x in project.branches}
    teachers = {x.id: x.name for x in project.teachers}
    rooms = {x.id: x.name for x in project.rooms}
    hours = {x.id: x for x in project.lesson_hours}
    records = []
    for item in project.result.items:
        lesson = lessons.get(item.lesson_id)
        hour = hours.get(item.lesson_hour_id)
        if lesson is None or hour is None or item.day not in project.days:
            continue
        records.append(
            {
                "day": item.day,
                "hour": hour,
                "branch_id": lesson.branch_id,
                "teacher_ids": lesson.teacher_ids,
                "branch": branches.get(lesson.branch_id, ""),
                "lesson": lesson.name,
                "teachers": ", ".join(teachers.get(t, "") for t in lesson.teacher_ids),
                "room": rooms.get(item.room_id, "") if item.room_id else "",
            }
        )
    records.sort(key=lambda r: (project.days.index(r["day"]), r["hour"].number, r["branch"]))
    return records


def _grid(project: Project, records: list[dict], detail) -> str:
    cells: dict[tuple[str, str], list[str]] = {}
    for record in records:
        lines = [html.escape(part) for part in detail(record) if part]
        text = f"<b>{html.escape(record['lesson'])}</b>" + "".join(f"<small>{x}</small>" for x in lines)
        cells.setdefault((record["day"], record["hour"].id), []).append(text)
    head = "".join(f"<th>{html.escape(tr(f'day.{day}'))}</th>" for day in project.days)
    rows = []
    for hour in sorted(project.lesson_hours, key=lambda x: x.number):
        columns = "".join(f"<td>{''.join(cells.get((day, hour.id), []))}</td>" for day in project.days)
        label = f"{hour.number}<small>{html.escape(hour.start_time)}-{html.escape(hour.end_time)}</small>"
        rows.append(f"<tr><th class='hour'>{label}</th>{columns}</tr>")
    return f"<table><tr><th class='hour'></th>{head}</tr>{''.join(rows)}</table>"


def to_html(project: Project) -> str:
    records = _records(project)
    sections = []
    for branch in project.branches:
        own = [r for r in records if r["branch_id"] == branch.id]
        grid = _grid(project, own, lambda r: (r["teachers"], r["room"]))
        sections.append(f"<section><h2>{html.escape(branch.name)}</h2>{grid}</section>")
    for teacher in project.teachers:
        own = [r for r in records if teacher.id in r["teacher_ids"]]
        grid = _grid(project, own, lambda r: (r["branch"], r["room"]))
        sections.append(f"<section><h2>{html.escape(teacher.name)}</h2>{grid}</section>")
    title = html.escape(f"{project.name} · {project.academic_year}")
    language = current_language()
    direction = "rtl" if language in RTL_LOCALES else "ltr"
    return (
        f"<!DOCTYPE html>\n<html lang='{language}' dir='{direction}'>\n<head><meta charset='utf-8'>"
        f"<title>{title}</title><style>{_STYLE}</style></head>\n"
        f"<body><h1>{title}</h1>{''.join(sections)}</body></html>\n"
    )


def _cell(value: object) -> str:
    """Tablo programlarının hücreyi formül diye çalıştırmasını önler."""
    text = str(value)
    return f"'{text}" if text.startswith(("=", "+", "-", "@", "\t", "\r")) else text


def to_csv(project: Project) -> str:
    output = io.StringIO()
    writer = csv.writer(output, lineterminator="\n")
    writer.writerow(
        [tr("table.day"), tr("table.hour_no"), tr("table.start"), tr("table.end"),
         tr("table.branch"), tr("table.lesson"), tr("table.teacher"), tr("table.room")]
    )
    for r in _records(project):
        row = [tr(f"day.{r['day']}"), r["hour"].number, r["hour"].start_time, r["hour"].end_time,
               r["branch"], r["lesson"], r["teachers"], r["room"]]
        writer.writerow([_cell(value) for value in row])
    return output.getvalue()


def export_program(project: Project, path: str | Path) -> Path:
    target = Path(path)
    if target.suffix.lower() == ".csv":
        # BOM: Excel'in Türkçe karakterleri doğru okuması için.
        target.write_text(to_csv(project), encoding="utf-8-sig", newline="")
    else:
        target.write_text(to_html(project), encoding="utf-8")
    return target
