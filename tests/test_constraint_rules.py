from __future__ import annotations

import unittest

from timetable.domain.models import (
    Branch,
    Constraint,
    Lesson,
    LessonHour,
    Project,
    Room,
    Teacher,
)
from timetable.domain.rules import (
    RULE_BY_KEY,
    RULE_CATALOG,
    constraint_summary,
    normalize_coordinates,
)


class ConstraintRuleSchemaTests(unittest.TestCase):
    def test_every_rule_has_a_form_schema(self) -> None:
        allowed_inputs = {
            "teacher_list",
            "class_list",
            "lesson_list",
            "room_list",
            "coordinates",
            "hour",
            "hour_list",
            "time_range",
            "number",
        }
        for rule in RULE_CATALOG:
            self.assertTrue(rule.label)
            self.assertTrue(rule.category)
            self.assertTrue(rule.description)
            self.assertTrue(set(rule.inputs).issubset(allowed_inputs), rule.key)

    def test_web_rule_forms_are_represented(self) -> None:
        expected = {
            "global_forbidden_times": ("coordinates",),
            "teacher_unavailable": ("teacher_list", "coordinates"),
            "teacher_max_days": ("teacher_list", "number"),
            "teacher_max_days_in_range": ("teacher_list", "time_range", "number"),
            "class_unavailable": ("class_list", "coordinates"),
            "room_required": ("lesson_list", "room_list"),
            "lesson_fixed_slots": ("lesson_list", "coordinates"),
            "spread_lessons": ("lesson_list",),
            "no_consecutive_hard_lessons": ("lesson_list",),
        }
        for key, inputs in expected.items():
            self.assertEqual(inputs, RULE_BY_KEY[key].inputs)

    def test_string_coordinates_are_normalized(self) -> None:
        coordinates = normalize_coordinates(
            '[{"d":"monday","h":"hour-1"},{"d":"tuesday","h":"hour-2"}]'
        )
        self.assertEqual(
            [
                {"d": "monday", "h": "hour-1"},
                {"d": "tuesday", "h": "hour-2"},
            ],
            coordinates,
        )

    def test_summary_resolves_entity_names_and_time_slots(self) -> None:
        project = Project()
        teacher = Teacher(name="Ayşe Yılmaz", code="MAT")
        branch = Branch(name="5-A", grade_level="05")
        room = Room(name="Fen Laboratuvarı")
        hour = LessonHour(number=1, start_time="08:30", end_time="09:10")
        lesson = Lesson(
            name="Matematik",
            branch_id=branch.id,
            teacher_ids=[teacher.id],
        )
        project.teachers = [teacher]
        project.branches = [branch]
        project.rooms = [room]
        project.lesson_hours = [hour]
        project.lessons = [lesson]
        constraint = Constraint(
            constraint_type="teacher_unavailable",
            parameters={
                "teacher_list": [teacher.id],
                "coordinates": [{"d": "monday", "h": hour.id}],
            },
        )

        summary = constraint_summary(constraint, project)

        self.assertIn("Ayşe Yılmaz", summary)
        self.assertIn("Pazartesi", summary)
        self.assertIn("1. ders", summary)


if __name__ == "__main__":
    unittest.main()
