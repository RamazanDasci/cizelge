from __future__ import annotations

import os
import unittest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PySide6.QtWidgets import QApplication

from timetable.ui.branding import app_icon, app_logo_path, logo_pixmap


class BrandingTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.application = QApplication.instance() or QApplication([])

    def test_logo_asset_exists(self) -> None:
        self.assertTrue(app_logo_path().is_file(), "logo.ico assets içinde olmalı")

    def test_logo_loads_into_icon_and_pixmap(self) -> None:
        self.assertFalse(app_icon().isNull())
        self.assertFalse(logo_pixmap(48).isNull())


if __name__ == "__main__":
    unittest.main()
