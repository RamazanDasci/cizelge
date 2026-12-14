from __future__ import annotations

import unittest

from timetable.i18n import init_i18n
from timetable.ui.formatters import (
    room_type_label,
    schedule_status_label,
)


class UiFormatterTests(unittest.TestCase):
    def setUp(self) -> None:
        init_i18n("tr")

    def test_technical_room_types_are_shown_in_turkish(self) -> None:
        self.assertEqual(room_type_label("science_lab"), "Fen Laboratuvarı")
        self.assertEqual(room_type_label("computer_lab"), "Bilgisayar Laboratuvarı")

    def test_solver_statuses_are_shown_in_turkish(self) -> None:
        self.assertEqual(schedule_status_label("optimal"), "En iyi çözüm bulundu")
        self.assertEqual(schedule_status_label("not_run"), "Henüz çalıştırılmadı")


if __name__ == "__main__":
    unittest.main()
