from __future__ import annotations

import copy

from PySide6.QtCore import QObject, Signal, Slot

from timetable.solver.engine import SolverSettings, TimetableSolver


class SolverWorker(QObject):
    progress = Signal(str)
    completed = Signal(object)
    failed = Signal(str)
    finished = Signal()

    def __init__(self, project, settings: SolverSettings | None = None) -> None:
        super().__init__()
        self.solver = TimetableSolver(
            copy.deepcopy(project),
            settings,
            progress=self.progress.emit,
        )

    def stop(self) -> None:
        """Arayüz iş parçacığından doğrudan çağrılır; o anki en iyi program döner."""
        self.solver.stop()

    @Slot()
    def run(self) -> None:
        try:
            self.completed.emit(self.solver.solve())
        except Exception as exc:
            self.failed.emit(str(exc))
        finally:
            self.finished.emit()
