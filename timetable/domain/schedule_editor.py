from __future__ import annotations

from dataclasses import dataclass, field

from timetable.domain.models import Lesson, Project, ScheduleItem, ScheduleResult
from timetable.i18n import tr


@dataclass(slots=True)
class MoveCheck:
    valid: bool
    reasons: list[str] = field(default_factory=list)

    @property
    def tooltip(self) -> str:
        if self.valid:
            return tr("move.valid")
        return "\n".join(self.reasons)


def lesson_map(project: Project) -> dict[str, Lesson]:
    return {lesson.id: lesson for lesson in project.lessons}


def placed_hours(result: ScheduleResult, lesson_id: str) -> int:
    return sum(1 for item in result.items if item.lesson_id == lesson_id)


def find_unscheduled_entry(result: ScheduleResult, lesson_id: str) -> dict | None:
    for entry in result.unscheduled:
        if str(entry.get("lesson_id") or "") == lesson_id:
            return entry
    return None


def sync_unscheduled_for_lesson(project: Project, result: ScheduleResult, lesson_id: str) -> None:
    lessons = lesson_map(project)
    lesson = lessons.get(lesson_id)
    if lesson is None:
        return
    missing = max(0, int(lesson.weekly_hours) - placed_hours(result, lesson_id))
    entry = find_unscheduled_entry(result, lesson_id)
    if missing <= 0:
        if entry is not None:
            result.unscheduled.remove(entry)
        return
    if entry is None:
        entry = {
            "lesson_id": lesson_id,
            "missing_hours": missing,
            "reason_code": "MANUAL_REMOVE",
            "reason_description": tr("msg.manual_removed"),
            "parking_info": [],
        }
        result.unscheduled.append(entry)
    else:
        entry["missing_hours"] = missing


def sync_all_unscheduled(project: Project, result: ScheduleResult) -> None:
    for lesson in project.lessons:
        sync_unscheduled_for_lesson(project, result, lesson.id)


def item_visible_in_view(
    lesson: Lesson,
    *,
    view_mode: str,
    entity_id: str,
) -> bool:
    if view_mode == "teacher":
        return entity_id in lesson.teacher_ids
    return lesson.branch_id == entity_id


def item_at_slot(
    project: Project,
    result: ScheduleResult,
    *,
    day: str,
    hour_id: str,
    view_mode: str,
    entity_id: str,
) -> ScheduleItem | None:
    lessons = lesson_map(project)
    for item in result.items:
        if item.day != day or item.lesson_hour_id != hour_id:
            continue
        lesson = lessons.get(item.lesson_id)
        if lesson is None:
            continue
        if not item_visible_in_view(lesson, view_mode=view_mode, entity_id=entity_id):
            continue
        return item
    return None


def _occupancy(
    project: Project,
    items: list[ScheduleItem],
    *,
    exclude: ScheduleItem | None = None,
) -> tuple[
    dict[tuple[str, str, str], ScheduleItem],
    dict[tuple[str, str, str], ScheduleItem],
    dict[tuple[str, str, str], ScheduleItem],
    set[tuple[str, str, str]],
]:
    lessons = lesson_map(project)
    branch_slots: dict[tuple[str, str, str], ScheduleItem] = {}
    teacher_slots: dict[tuple[str, str, str], ScheduleItem] = {}
    room_slots: dict[tuple[str, str, str], ScheduleItem] = {}
    lesson_slots: set[tuple[str, str, str]] = set()

    for item in items:
        if exclude is not None and item is exclude:
            continue
        lesson = lessons.get(item.lesson_id)
        if lesson is None:
            continue
        slot = (item.day, item.lesson_hour_id)
        branch_key = (lesson.branch_id, *slot)
        if branch_key in branch_slots:
            pass
        branch_slots[branch_key] = item
        for teacher_id in lesson.teacher_ids:
            teacher_slots[(teacher_id, *slot)] = item
        if item.room_id:
            room_slots[(item.room_id, *slot)] = item
        lesson_slots.add((item.lesson_id, *slot))
    return branch_slots, teacher_slots, room_slots, lesson_slots


def _teacher_name(project: Project, teacher_id: str) -> str:
    for teacher in project.teachers:
        if teacher.id == teacher_id:
            return teacher.name or tr("entity.teacher")
    return tr("entity.teacher")


def _room_name(project: Project, room_id: str) -> str:
    for room in project.rooms:
        if room.id == room_id:
            return room.name or tr("entity.room")
    return tr("entity.room")


def _branch_name(project: Project, branch_id: str) -> str:
    for branch in project.branches:
        if branch.id == branch_id:
            return branch.name or tr("entity.branch")
    return tr("entity.branch")


def _constraint_blocks_slot(
    project: Project,
    lesson: Lesson,
    day: str,
    hour_id: str,
) -> list[str]:
    reasons: list[str] = []
    for constraint in project.constraints:
        if not constraint.enabled or constraint.level != "hard":
            continue
        ctype = constraint.constraint_type
        if ctype not in {
            "global_forbidden_times",
            "teacher_unavailable",
            "class_unavailable",
        }:
            continue
        params = constraint.parameters or {}
        coordinates = {
            (str(item.get("d")), str(item.get("h")))
            for item in params.get("coordinates", [])
            if item.get("d") and item.get("h")
        }
        if (day, hour_id) not in coordinates:
            continue

        if ctype == "global_forbidden_times":
            reasons.append(
                tr(
                    "conflict.rule_global",
                    name=constraint.name or tr("constraint.rule.global_forbidden"),
                )
            )
            continue

        if ctype == "class_unavailable":
            class_list = {str(item) for item in params.get("class_list", [])}
            if not class_list or lesson.branch_id in class_list:
                reasons.append(
                    tr(
                        "conflict.rule_class",
                        name=constraint.name or tr("constraint.rule.class_unavailable"),
                        branch=_branch_name(project, lesson.branch_id),
                    )
                )
            continue

        teacher_list = {str(item) for item in params.get("teacher_list", [])}
        blocked_teachers = [
            teacher_id
            for teacher_id in lesson.teacher_ids
            if not teacher_list or teacher_id in teacher_list
        ]
        if blocked_teachers:
            names = ", ".join(_teacher_name(project, tid) for tid in blocked_teachers)
            reasons.append(
                tr(
                    "conflict.rule_teacher",
                    name=constraint.name or tr("constraint.rule.teacher_unavailable"),
                    teachers=names,
                )
            )
    return reasons


def validate_move(
    project: Project,
    result: ScheduleResult,
    item: ScheduleItem,
    *,
    target_day: str,
    target_hour_id: str,
    view_mode: str,
    entity_id: str,
) -> MoveCheck:
    lessons = lesson_map(project)
    lesson = lessons.get(item.lesson_id)
    if lesson is None:
        return MoveCheck(False, [tr("conflict.lesson_not_found")])

    if item.day == target_day and item.lesson_hour_id == target_hour_id:
        return MoveCheck(True)

    reasons: list[str] = []
    if item_at_slot(
        project,
        result,
        day=target_day,
        hour_id=target_hour_id,
        view_mode=view_mode,
        entity_id=entity_id,
    ) not in (None, item):
        reasons.append(tr("conflict.cell_occupied"))

    branch_slots, teacher_slots, room_slots, lesson_slots = _occupancy(
        project, result.items, exclude=item
    )
    slot = (target_day, target_hour_id)
    branch_key = (lesson.branch_id, *slot)
    if branch_key in branch_slots:
        reasons.append(
            tr(
                "conflict.branch_busy",
                name=_branch_name(project, lesson.branch_id),
            )
        )

    for teacher_id in lesson.teacher_ids:
        if (teacher_id, *slot) in teacher_slots:
            reasons.append(
                tr(
                    "conflict.teacher_busy",
                    name=_teacher_name(project, teacher_id),
                )
            )

    if item.room_id and (item.room_id, *slot) in room_slots:
        reasons.append(
            tr("conflict.room_busy", name=_room_name(project, item.room_id))
        )

    if (lesson.id, *slot) in lesson_slots:
        reasons.append(tr("conflict.duplicate_lesson"))

    reasons.extend(_constraint_blocks_slot(project, lesson, target_day, target_hour_id))
    return MoveCheck(not reasons, reasons)


def move_schedule_item(
    project: Project,
    result: ScheduleResult,
    item: ScheduleItem,
    *,
    target_day: str,
    target_hour_id: str,
) -> None:
    check = validate_move(
        project,
        result,
        item,
        target_day=target_day,
        target_hour_id=target_hour_id,
        view_mode="branch",
        entity_id=lesson_map(project)[item.lesson_id].branch_id,
    )
    if not check.valid:
        raise ValueError(check.tooltip)
    item.day = target_day
    item.lesson_hour_id = target_hour_id
    result.items.sort(
        key=lambda entry: (
            project.days.index(entry.day),
            next(hour.number for hour in project.lesson_hours if hour.id == entry.lesson_hour_id),
            lesson_map(project).get(entry.lesson_id, Lesson()).name,
        )
    )
    sync_unscheduled_for_lesson(project, result, item.lesson_id)


def remove_schedule_item(
    project: Project,
    result: ScheduleResult,
    item: ScheduleItem,
    *,
    reason_description: str = "",
) -> None:
    if not reason_description:
        reason_description = tr("msg.user_removed")
    if item not in result.items:
        return
    entry = find_unscheduled_entry(result, item.lesson_id)
    if entry is None:
        entry = {
            "lesson_id": item.lesson_id,
            "missing_hours": 0,
            "reason_code": "MANUAL_REMOVE",
            "reason_description": reason_description,
            "parking_info": [],
        }
        result.unscheduled.append(entry)
    parking_info = entry.setdefault("parking_info", [])
    if not isinstance(parking_info, list):
        parking_info = []
        entry["parking_info"] = parking_info
    parking_info.append(
        {
            "dropped_from": {
                "day": item.day,
                "hour_id": item.lesson_hour_id,
                "room_id": item.room_id,
            },
            "by_user": True,
        }
    )
    entry["reason_description"] = reason_description
    entry["reason_code"] = "MANUAL_REMOVE"
    result.items.remove(item)
    sync_unscheduled_for_lesson(project, result, item.lesson_id)
