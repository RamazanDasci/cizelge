from __future__ import annotations

from dataclasses import asdict, dataclass, field
from typing import Any
from uuid import uuid4


def new_id() -> str:
    return str(uuid4())


@dataclass(slots=True)
class Teacher:
    id: str = field(default_factory=new_id)
    name: str = ""
    code: str = ""


@dataclass(slots=True)
class Branch:
    id: str = field(default_factory=new_id)
    name: str = ""
    grade_level: str = ""


@dataclass(slots=True)
class Room:
    id: str = field(default_factory=new_id)
    name: str = ""
    capacity: int = 0
    room_type: str = "standard"


@dataclass(slots=True)
class LessonHour:
    id: str = field(default_factory=new_id)
    number: int = 1
    start_time: str = "08:30"
    end_time: str = "09:10"


@dataclass(slots=True)
class Lesson:
    id: str = field(default_factory=new_id)
    name: str = ""
    code: str = ""
    branch_id: str = ""
    teacher_ids: list[str] = field(default_factory=list)
    weekly_hours: int = 1
    block_pattern: str = ""
    room_type: str = ""


@dataclass(slots=True)
class Constraint:
    id: str = field(default_factory=new_id)
    name: str = ""
    constraint_type: str = "global_forbidden_times"
    level: str = "hard"
    weight: int = 10
    enabled: bool = True
    parameters: dict[str, Any] = field(default_factory=dict)


@dataclass(slots=True)
class ScheduleItem:
    lesson_id: str
    day: str
    lesson_hour_id: str
    room_id: str | None = None


@dataclass(slots=True)
class ScheduleResult:
    status: str = "not_run"
    score: int = 0
    items: list[ScheduleItem] = field(default_factory=list)
    unscheduled: list[dict[str, Any]] = field(default_factory=list)
    diagnostics: list[str] = field(default_factory=list)
    wall_time_seconds: float = 0.0


@dataclass(slots=True)
class Project:
    schema_version: int = 2
    id: str = field(default_factory=new_id)
    name: str = "Yeni Ders Programı"
    academic_year: str = "2026-2027"
    days: list[str] = field(
        default_factory=lambda: ["monday", "tuesday", "wednesday", "thursday", "friday"]
    )
    teachers: list[Teacher] = field(default_factory=list)
    branches: list[Branch] = field(default_factory=list)
    rooms: list[Room] = field(default_factory=list)
    lesson_hours: list[LessonHour] = field(default_factory=list)
    lessons: list[Lesson] = field(default_factory=list)
    constraints: list[Constraint] = field(default_factory=list)
    result: ScheduleResult = field(default_factory=ScheduleResult)

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> "Project":
        project = cls(
            schema_version=int(data.get("schema_version", 1)),
            id=data.get("id") or new_id(),
            name=data.get("name", "Yeni Ders Programı"),
            academic_year=data.get("academic_year", "2026-2027"),
            days=list(data.get("days") or cls().days),
            teachers=[Teacher(**item) for item in data.get("teachers", [])],
            branches=[Branch(**item) for item in data.get("branches", [])],
            rooms=[Room(**item) for item in data.get("rooms", [])],
            lesson_hours=[LessonHour(**item) for item in data.get("lesson_hours", [])],
            lessons=[Lesson(**item) for item in data.get("lessons", [])],
            constraints=[Constraint(**item) for item in data.get("constraints", [])],
        )
        result = data.get("result") or {}
        project.result = ScheduleResult(
            status=result.get("status", "not_run"),
            score=int(result.get("score", 0)),
            items=[ScheduleItem(**item) for item in result.get("items", [])],
            unscheduled=list(result.get("unscheduled", [])),
            diagnostics=list(result.get("diagnostics", [])),
            wall_time_seconds=float(result.get("wall_time_seconds", 0.0)),
        )
        return project
