from __future__ import annotations

import unittest

from timetable.domain.rules import RULE_BY_KEY, RULE_CATALOG


class RuleCatalogTests(unittest.TestCase):
    def test_rule_keys_are_unique(self) -> None:
        self.assertEqual(len(RULE_CATALOG), len(RULE_BY_KEY))
        self.assertGreaterEqual(len(RULE_CATALOG), 30)

    def test_core_rules_exist(self) -> None:
        for key in (
            "global_forbidden_times",
            "teacher_unavailable",
            "class_unavailable",
            "room_required",
            "lesson_fixed_slots",
            "lesson_mutually_exclusive",
        ):
            self.assertIn(key, RULE_BY_KEY)


if __name__ == "__main__":
    unittest.main()
