from __future__ import annotations

from datetime import datetime, timedelta

from timetable.domain.models import LessonHour, Project
from timetable.domain.academic_year import normalize_academic_year


def create_local_project(
    *,
    name: str,
    academic_year: str,
    days: list[str],
    hour_count: int,
    start_time: str,
    lesson_minutes: int,
    break_minutes: int,
) -> Project:
    project = Project(
        name=name.strip() or "Yeni Ders Programı",
        academic_year=normalize_academic_year(academic_year) or "2026-2027",
        days=list(days),
    )
    current = datetime.strptime(start_time, "%H:%M")
    for number in range(1, hour_count + 1):
        end = current + timedelta(minutes=lesson_minutes)
        project.lesson_hours.append(
            LessonHour(
                number=number,
                start_time=current.strftime("%H:%M"),
                end_time=end.strftime("%H:%M"),
            )
        )
        current = end + timedelta(minutes=break_minutes)
    return project
