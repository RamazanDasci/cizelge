from __future__ import annotations

import unittest

from timetable.domain.models import Branch, Constraint, Lesson, LessonHour, Project, Room, Teacher
from timetable.domain.rules import RULE_CATALOG
from timetable.solver import SolverSettings, TimetableSolver

SETTINGS = SolverSettings(max_time_seconds=10, workers=2, stall_seconds=3)


def school(*hours_per_lesson: int, days: int = 3, hours: int = 4, blocks=()) -> Project:
    """Tek şube, her derse ayrı öğretmen."""
    project = Project(days=["monday", "tuesday", "wednesday", "thursday", "friday"][:days])
    branch = Branch(id="b", name="5-A")
    project.branches = [branch]
    project.lesson_hours = [LessonHour(id=f"h{n}", number=n + 1) for n in range(hours)]
    for index, weekly in enumerate(hours_per_lesson):
        project.teachers.append(Teacher(id=f"t{index}", name=f"T{index}"))
        project.lessons.append(
            Lesson(
                id=f"l{index}",
                name=f"Ders {index}",
                branch_id="b",
                teacher_ids=[f"t{index}"],
                weekly_hours=weekly,
                block_pattern=blocks[index] if index < len(blocks) else "",
            )
        )
    return project


def rule(kind: str, level: str = "hard", **params) -> Constraint:
    return Constraint(name=kind, constraint_type=kind, level=level, parameters=params)


class RuleTests(unittest.TestCase):
    def solve(self, project: Project, *rules: Constraint, **kwargs):
        project.constraints = list(rules)
        settings = SolverSettings(max_time_seconds=10, workers=2, stall_seconds=3, **kwargs)
        return TimetableSolver(project, settings).solve()

    @staticmethod
    def slots(project: Project, result, lesson_id: str) -> set[tuple[int, int]]:
        hours = {hour.id: hour.number - 1 for hour in project.lesson_hours}
        return {
            (project.days.index(item.day), hours[item.lesson_hour_id])
            for item in result.items
            if item.lesson_id == lesson_id
        }

    def assert_complete(self, project: Project, result) -> None:
        self.assertIn(result.status, {"optimal", "feasible"}, result.diagnostics)
        self.assertEqual(result.unscheduled, [])
        self.assertEqual(len(result.items), sum(x.weekly_hours for x in project.lessons))

    def test_every_catalog_rule_is_understood_by_the_engine(self) -> None:
        for definition in RULE_CATALOG:
            with self.subTest(definition.key):
                project = school(2, 2)
                params = {
                    "teacher_list": ["t0"],
                    "class_list": ["b"],
                    "lesson_list": ["l0"] if definition.maximum_lessons == 1 else ["l0", "l1"],
                    "coordinates": [{"d": "monday", "h": "h0"}],
                    "hour_list": ["h0", "h1", "h2", "h3"],
                    "number": 3 if "max" in definition.key else 1,
                }
                used = {key: value for key, value in params.items() if key in definition.inputs}
                if {"hour", "time_range"} & set(definition.inputs):
                    used["hour_list"] = params["hour_list"]
                if definition.key == "room_required":
                    project.rooms = [Room(id="r", name="R")]
                    used["room_list"] = ["r"]
                result = self.solve(project, rule(definition.key, **used), allow_partial=False)
                self.assertFalse(
                    [note for note in result.diagnostics if "Tanınmayan" in note], definition.key
                )
                self.assertNotIn(result.status, {"model_invalid", "unknown"}, result.diagnostics)

    def test_no_daily_gaps_for_class(self) -> None:
        project = school(2, 2, 1, days=2)
        result = self.solve(project, rule("class_max_gaps_daily", class_list=["b"], number=0))
        self.assert_complete(project, result)
        used = self.slots(project, result, "l0") | self.slots(project, result, "l1") | self.slots(project, result, "l2")
        for day in range(2):
            hours = sorted(h for d, h in used if d == day)
            if hours:
                self.assertEqual(hours, list(range(hours[0], hours[-1] + 1)))

    def test_sequential_and_consecutive(self) -> None:
        project = school(2, 2)
        result = self.solve(project, rule("lesson_sequential", lesson_list=["l1", "l0"]))
        self.assert_complete(project, result)
        self.assertLess(max(self.slots(project, result, "l1")), min(self.slots(project, result, "l0")))

        project = school(2, 2)
        result = self.solve(project, rule("lesson_consecutive", lesson_list=["l0", "l1"]))
        self.assert_complete(project, result)
        for day, hour in self.slots(project, result, "l0"):
            neighbours = {h for d, h in self.slots(project, result, "l1") if d == day}
            self.assertTrue(neighbours, "diğer ders aynı günde olmalı")

    def test_blocks_stay_whole_and_apart(self) -> None:
        project = school(4, days=2, hours=5, blocks=("2+2",))
        result = self.solve(project)
        self.assert_complete(project, result)
        used = self.slots(project, result, "l0")
        for day in range(2):
            hours = sorted(h for d, h in used if d == day)
            if len(hours) == 4:
                self.assertNotEqual(hours, list(range(hours[0], hours[0] + 4)))
            elif hours:
                self.assertEqual(hours, [hours[0], hours[0] + 1])

    def test_interchangeable_rooms_are_assigned_without_clashes(self) -> None:
        project = school(3, 3, days=2, hours=3, blocks=("2+1", "2+1"))
        project.branches.append(Branch(id="c", name="5-B"))
        project.lessons[1].branch_id = "c"
        project.rooms = [Room(id="r1", name="1"), Room(id="r2", name="2")]
        result = self.solve(project)
        self.assert_complete(project, result)
        taken = [(item.room_id, item.day, item.lesson_hour_id) for item in result.items]
        self.assertEqual(len(taken), len(set(taken)))
        self.assertNotIn(None, {item.room_id for item in result.items})

    def test_ordinary_lesson_leaves_special_room_free(self) -> None:
        project = school(2)
        project.rooms = [Room(id="lab", name="Lab", room_type="science_lab"), Room(id="r", name="Derslik")]
        result = self.solve(project)
        self.assertEqual({item.room_id for item in result.items}, {"r"})

    def test_overfull_week_returns_partial_program(self) -> None:
        project = school(3, 3, days=1, hours=4)
        result = self.solve(project)
        self.assertEqual(result.status, "feasible")
        self.assertEqual(len(result.items), 4)
        self.assertEqual(sum(entry["missing_hours"] for entry in result.unscheduled), 2)
        self.assertTrue(result.diagnostics)

    def test_soft_preference_beats_early_hour_habit(self) -> None:
        project = school(1, days=1, hours=4)
        wish = rule("lesson_preferred_start_set", "soft", lesson_list=["l0"], hour_list=["h3"])
        result = self.solve(project, wish)
        self.assertEqual(self.slots(project, result, "l0"), {(0, 3)})
        self.assertEqual(result.score, 0)

    def test_rule_for_deleted_entity_does_not_spread_to_everyone(self) -> None:
        project = school(2)
        closed = [{"d": d, "h": h.id} for d in project.days for h in project.lesson_hours]
        result = self.solve(project, rule("teacher_unavailable", teacher_list=["silinmiş"], coordinates=closed))
        self.assert_complete(project, result)

    def test_stop_before_solving_still_returns(self) -> None:
        solver = TimetableSolver(school(2, 2), SETTINGS)
        solver.stop()
        self.assertIn(solver.solve().status, {"optimal", "feasible", "unknown"})


if __name__ == "__main__":
    unittest.main()
