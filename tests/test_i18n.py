from __future__ import annotations

import unittest

from timetable.i18n import init_i18n, set_language, tr
from timetable.i18n.catalog import PROJECT_LOCALE_CODES


class I18nTests(unittest.TestCase):
    def setUp(self) -> None:
        init_i18n("tr")

    def test_all_locales_load(self) -> None:
        for code in PROJECT_LOCALE_CODES:
            set_language(code)
            self.assertEqual(tr("action.generate"), tr("action.generate"))
            self.assertNotEqual(tr("action.generate"), "action.generate")

    def test_english_switch(self) -> None:
        set_language("en")
        self.assertIn("Generate", tr("action.generate"))

    def test_fallback_for_missing_key(self) -> None:
        set_language("de")
        self.assertTrue(tr("action.new"))


if __name__ == "__main__":
    unittest.main()
