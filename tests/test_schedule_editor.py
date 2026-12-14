from __future__ import annotations

import unittest

from timetable.domain.models import (
    Branch,
    Lesson,
    LessonHour,
    Project,
    ScheduleItem,
    ScheduleResult,
    Teacher,
)
from timetable.i18n import init_i18n
from timetable.domain.schedule_editor import (
    move_schedule_item,
    placed_hours,
    remove_schedule_item,
    sync_all_unscheduled,
    validate_move,
)


class ScheduleEditorTests(unittest.TestCase):
    def setUp(self) -> None:
        init_i18n("tr")

    def _project(self) -> Project:
        project = Project(days=["monday", "tuesday"])
        teacher_a = Teacher(name="Ayşe")
        teacher_b = Teacher(name="Mehmet")
        branch = Branch(name="5-A")
        project.teachers = [teacher_a, teacher_b]
        project.branches = [branch]
        project.lesson_hours = [
            LessonHour(number=1, start_time="08:30", end_time="09:10"),
            LessonHour(number=2, start_time="09:20", end_time="10:00"),
        ]
        math = Lesson(
            name="Matematik",
            branch_id=branch.id,
            teacher_ids=[teacher_a.id],
            weekly_hours=2,
        )
        fen = Lesson(
            name="Fen",
            branch_id=branch.id,
            teacher_ids=[teacher_b.id],
            weekly_hours=1,
        )
        project.lessons = [math, fen]
        hour_one = project.lesson_hours[0].id
        hour_two = project.lesson_hours[1].id
        project.result = ScheduleResult(
            status="feasible",
            items=[
                ScheduleItem(lesson_id=math.id, day="monday", lesson_hour_id=hour_one),
                ScheduleItem(lesson_id=math.id, day="monday", lesson_hour_id=hour_two),
                ScheduleItem(lesson_id=fen.id, day="tuesday", lesson_hour_id=hour_one),
            ],
        )
        return project

    def test_validate_move_blocks_branch_collision(self) -> None:
        project = self._project()
        math_item = project.result.items[0]
        check = validate_move(
            project,
            project.result,
            math_item,
            target_day="tuesday",
            target_hour_id=project.lesson_hours[0].id,
            view_mode="branch",
            entity_id=project.branches[0].id,
        )
        self.assertFalse(check.valid)
        self.assertTrue(any("Şube dolu" in reason for reason in check.reasons))

    def test_move_schedule_item_updates_slot(self) -> None:
        project = self._project()
        math_item = project.result.items[0]
        move_schedule_item(
            project,
            project.result,
            math_item,
            target_day="tuesday",
            target_hour_id=project.lesson_hours[1].id,
        )
        self.assertEqual(math_item.day, "tuesday")
        self.assertEqual(math_item.lesson_hour_id, project.lesson_hours[1].id)

    def test_remove_schedule_item_updates_unscheduled(self) -> None:
        project = self._project()
        math = project.lessons[0]
        remove_schedule_item(project, project.result, project.result.items[0])
        self.assertEqual(placed_hours(project.result, math.id), 1)
        entry = next(
            item for item in project.result.unscheduled if item["lesson_id"] == math.id
        )
        self.assertEqual(entry["missing_hours"], 1)

    def test_sync_all_unscheduled_clears_fully_placed_lesson(self) -> None:
        project = self._project()
        sync_all_unscheduled(project, project.result)
        self.assertEqual(project.result.unscheduled, [])


if __name__ == "__main__":
    unittest.main()
