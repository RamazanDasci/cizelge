from __future__ import annotations

import sys
from pathlib import Path


def _bundle_root() -> Path:
    return Path(getattr(sys, "_MEIPASS", Path(__file__).resolve().parents[1]))


def _run_smoke_test() -> int:
    from cizelge.solver import TimetableSolver
    from cizelge.storage.project_repository import ProjectRepository

    sample = _bundle_root() / "examples" / "ornek_okul.cizelge.json"
    result = TimetableSolver(ProjectRepository.load(sample)).solve()
    print(f"{result.status}|{len(result.items)}|{result.score}")
    return 0 if result.status in {"optimal", "feasible"} and result.items else 1


def main() -> int:
    if "--smoke-test" in sys.argv:
        return _run_smoke_test()

    try:
        from PySide6.QtCore import QCoreApplication
        from PySide6.QtWidgets import QApplication
    except ImportError:
        print(
            "PySide6 kurulu değil. Önce `python -m pip install -r requirements.txt` çalıştırın.",
            file=sys.stderr,
        )
        return 2

    from cizelge.i18n import init_i18n
    from cizelge.ui.branding import app_icon
    from cizelge.ui.main_window import MainWindow
    from cizelge.ui.theme import apply_application_theme

    # Kayıtlı dil tercihinin okunabilmesi için adlar dil yüklenmeden önce verilmeli.
    QCoreApplication.setOrganizationName("Cizelge")
    QCoreApplication.setApplicationName("Cizelge")
    application = QApplication(sys.argv)
    init_i18n()
    application.setWindowIcon(app_icon())
    apply_application_theme(application)

    window = MainWindow()
    window.show()
    return application.exec()


if __name__ == "__main__":
    raise SystemExit(main())
