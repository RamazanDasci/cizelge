from __future__ import annotations

import importlib.util
import unittest
from pathlib import Path

from timetable.domain.models import (
    Branch,
    Constraint,
    Lesson,
    LessonHour,
    Project,
    Room,
    Teacher,
)
from timetable.solver import SolverSettings, TimetableSolver
from timetable.storage.project_repository import ProjectRepository


@unittest.skipUnless(importlib.util.find_spec("ortools"), "OR-Tools kurulu değil")
class TimetableSolverTests(unittest.TestCase):
    @staticmethod
    def _small_project(*, weekly_hours: int = 2) -> tuple[Project, Teacher, Lesson, Room]:
        project = Project(days=["monday", "tuesday"])
        teacher = Teacher(name="Ayşe Yılmaz")
        branch = Branch(name="5-A")
        standard = Room(name="Derslik", room_type="standard")
        lab = Room(name="Fen Laboratuvarı", room_type="science_lab")
        project.teachers = [teacher]
        project.branches = [branch]
        project.rooms = [standard, lab]
        project.lesson_hours = [
            LessonHour(number=1, start_time="08:30", end_time="09:10"),
            LessonHour(number=2, start_time="09:20", end_time="10:00"),
            LessonHour(number=3, start_time="10:10", end_time="10:50"),
        ]
        lesson = Lesson(
            name="Fen Bilimleri",
            branch_id=branch.id,
            teacher_ids=[teacher.id],
            weekly_hours=weekly_hours,
        )
        project.lessons = [lesson]
        return project, teacher, lesson, lab

    def test_sample_project_is_solved_without_core_collisions(self) -> None:
        project = ProjectRepository.load(
            Path(__file__).resolve().parents[1] / "examples" / "ornek_okul.timetable.json"
        )
        result = TimetableSolver(
            project,
            SolverSettings(max_time_seconds=15, workers=4),
        ).solve()

        self.assertIn(result.status, {"optimal", "feasible"})
        self.assertEqual(sum(lesson.weekly_hours for lesson in project.lessons), len(result.items))

        lessons = {lesson.id: lesson for lesson in project.lessons}
        teacher_slots: set[tuple[str, str, str]] = set()
        branch_slots: set[tuple[str, str, str]] = set()
        room_slots: set[tuple[str, str, str]] = set()
        lesson_day_hours: dict[tuple[str, str], list[int]] = {}
        hour_indexes = {
            hour.id: index
            for index, hour in enumerate(
                sorted(project.lesson_hours, key=lambda item: item.number)
            )
        }

        for item in result.items:
            lesson = lessons[item.lesson_id]
            lesson_day_hours.setdefault((lesson.id, item.day), []).append(
                hour_indexes[item.lesson_hour_id]
            )
            for teacher_id in lesson.teacher_ids:
                key = (teacher_id, item.day, item.lesson_hour_id)
                self.assertNotIn(key, teacher_slots)
                teacher_slots.add(key)
            branch_key = (lesson.branch_id, item.day, item.lesson_hour_id)
            self.assertNotIn(branch_key, branch_slots)
            branch_slots.add(branch_key)
            if item.room_id:
                room_key = (item.room_id, item.day, item.lesson_hour_id)
                self.assertNotIn(room_key, room_slots)
                room_slots.add(room_key)

        for lesson in project.lessons:
            expected_blocks = sorted(
                int(part) for part in lesson.block_pattern.split("+") if part
            )
            actual_blocks = []
            for (lesson_id, _day), indexes in lesson_day_hours.items():
                if lesson_id != lesson.id:
                    continue
                ordered = sorted(indexes)
                run_length = 1
                for previous, current in zip(ordered, ordered[1:]):
                    if current == previous + 1:
                        run_length += 1
                    else:
                        actual_blocks.append(run_length)
                        run_length = 1
                actual_blocks.append(run_length)
            self.assertEqual(expected_blocks, sorted(actual_blocks), lesson.name)

    def test_minimum_teacher_days_and_required_room_are_applied(self) -> None:
        project, teacher, lesson, lab = self._small_project(weekly_hours=2)
        project.constraints = [
            Constraint(
                name="En az iki gün",
                constraint_type="teacher_min_days",
                parameters={"teacher_list": [teacher.id], "number": 2},
            ),
            Constraint(
                name="Laboratuvar zorunlu",
                constraint_type="room_required",
                parameters={"lesson_list": [lesson.id], "room_list": [lab.id]},
            ),
        ]

        result = TimetableSolver(
            project,
            SolverSettings(max_time_seconds=10, workers=2),
        ).solve()

        self.assertIn(result.status, {"optimal", "feasible"})
        self.assertEqual({"monday", "tuesday"}, {item.day for item in result.items})
        self.assertEqual({lab.id}, {item.room_id for item in result.items})

    def test_teacher_max_consecutive_limits_runs(self) -> None:
        project, teacher, _lesson, _lab = self._small_project(weekly_hours=3)
        project.constraints = [
            Constraint(
                name="En fazla iki ardışık",
                constraint_type="teacher_max_consecutive",
                parameters={"teacher_list": [teacher.id], "number": 2},
            )
        ]

        result = TimetableSolver(
            project,
            SolverSettings(max_time_seconds=10, workers=2),
        ).solve()

        self.assertIn(result.status, {"optimal", "feasible"})
        hour_indexes = {
            hour.id: index
            for index, hour in enumerate(
                sorted(project.lesson_hours, key=lambda item: item.number)
            )
        }
        for day in project.days:
            indexes = sorted(
                hour_indexes[item.lesson_hour_id]
                for item in result.items
                if item.day == day
            )
            longest = 0
            current = 0
            previous = None
            for index in indexes:
                current = current + 1 if previous is not None and index == previous + 1 else 1
                longest = max(longest, current)
                previous = index
            self.assertLessEqual(longest, 2)


if __name__ == "__main__":
    unittest.main()
