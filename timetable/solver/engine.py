"""CP-SAT tabanlı ders programı üreticisi.

Düşük donanımda da çalışabilmesi için model küçük tutulur:

* Birbirinin yerine geçebilen odalar tek bir "oda grubu" olarak modellenir;
  hangi dersin hangi odaya gireceği çözümden sonra dağıtılır.
* Aynı uzunluktaki bloklar ayrı ayrı numaralanmaz (simetri oluşmaz).
* Kurallar, tüm değişkenleri taramak yerine (ders, gün, saat) dizinini kullanır.

Amaç fonksiyonunda sıralama: önce yerleşmeyen saat, sonra tercih ihlali,
en son dersleri günün erken saatlerine çekmek.
"""

from __future__ import annotations

import os
import threading
from collections import Counter
from dataclasses import dataclass
from time import perf_counter
from typing import Callable

from timetable.domain.models import Constraint, Lesson, Project, ScheduleItem, ScheduleResult

UNPLACED_COST = 10_000_000
SOFT_COST = 1_000
BIG = 100_000


@dataclass(slots=True)
class SolverSettings:
    max_time_seconds: float = 60.0
    workers: int = 0  # 0: işlemciye göre otomatik
    random_seed: int = 42
    stall_seconds: float = 10.0  # bu kadar süre iyileşme olmazsa dur (0: kapalı)
    allow_partial: bool = True


def auto_workers() -> int:
    return max(2, min(8, os.cpu_count() or 2))


@dataclass(slots=True)
class _RoomGroup:
    room_type: str
    room_ids: list[str | None]
    unlimited: bool = False


class TimetableSolver:
    def __init__(
        self,
        project: Project,
        settings: SolverSettings | None = None,
        progress: Callable[[str], None] | None = None,
    ) -> None:
        self.project = project
        self.settings = settings or SolverSettings()
        self.progress = progress or (lambda _message: None)
        self._stop = threading.Event()

    def stop(self) -> None:
        """Aramayı bitir; o ana kadarki en iyi program döner. Her iş parçacığından çağrılabilir."""
        self._stop.set()

    # ------------------------------------------------------------------ çözüm

    def solve(self) -> ScheduleResult:
        started = perf_counter()
        self._validate()
        cp_model = self._import_cp_model()
        deadline = started + self.settings.max_time_seconds

        problems = self._capacity_problems()
        result = None
        if not problems:
            result = self._solve_once(cp_model, relax=False, deadline=deadline)

        if self.settings.allow_partial and not self._stop.is_set() and (
            problems or result.status == "infeasible"
        ):
            self.progress("Tüm dersler sığmıyor; yerleşebilenler hesaplanıyor…")
            deadline = max(deadline, perf_counter() + 5.0)
            partial = self._solve_once(cp_model, relax=True, deadline=deadline)
            partial.diagnostics = problems + partial.diagnostics
            result = partial
        elif result is None:
            result = ScheduleResult(status="infeasible", diagnostics=problems)

        if result.status == "infeasible":
            result.diagnostics.append(
                "Çözüm bulunamadı: zorunlu kurallar birbiriyle çelişiyor. "
                "Kuralları tek tek pasifleştirip hangisinin engel olduğunu bulabilirsiniz."
            )
        elif result.status == "unknown":
            result.diagnostics.append(
                "Süre içinde bir program bulunamadı. Süre sınırını artırıp yeniden deneyin."
            )
        result.wall_time_seconds = perf_counter() - started
        self.progress(f"Çözüm tamamlandı: {result.status}")
        return result

    @staticmethod
    def _import_cp_model():
        try:
            from ortools.sat.python import cp_model
        except ImportError as exc:
            raise RuntimeError(
                "OR-Tools yüklenemedi. Proje klasöründe şunu çalıştırın:\n"
                "python -m pip install -r requirements.txt\n\n"
                f"Ayrıntı: {exc}"
            ) from exc
        return cp_model

    def _solve_once(self, cp_model, *, relax: bool, deadline: float) -> ScheduleResult:
        self.progress("Model hazırlanıyor…")
        builder = _ModelBuilder(cp_model, self.project, relax)
        builder.build(self.progress)

        solver = cp_model.CpSolver()
        solver.parameters.max_time_in_seconds = max(1.0, deadline - perf_counter())
        solver.parameters.num_workers = self.settings.workers or auto_workers()
        solver.parameters.random_seed = self.settings.random_seed

        status_box = {"last": 0.0, "key": None, "early": 0.0}
        progress = self.progress
        stop = self._stop

        class Watcher(cp_model.CpSolverSolutionCallback):
            def on_solution_callback(self) -> None:
                missing = self.value(builder.unplaced) if relax else 0
                key = (missing, self.value(builder.penalty))
                early = self.value(builder.early)
                # Yalnız kayda değer iyileşme bekleme süresini sıfırlar: daha az eksik ya da
                # ihlal, veya dersler en az %1 daha erkene çekildi.
                if key != status_box["key"] or early <= status_box["early"] * 0.99:
                    status_box.update(last=perf_counter(), key=key, early=early)
                text = f"Program bulundu, iyileştiriliyor… (tercih ihlali: {key[1]}"
                progress(text + (f", yerleşmeyen: {missing} saat)" if missing else ")"))

        done = threading.Event()
        stall = self.settings.stall_seconds

        def watchdog() -> None:
            while not done.wait(0.2):
                last = status_box["last"]
                if stop.is_set() or (stall and last and perf_counter() - last > stall):
                    solver.stop_search()

        guard = threading.Thread(target=watchdog, daemon=True)
        guard.start()
        self.progress("Program aranıyor…")
        try:
            status = solver.solve(builder.model, Watcher())
        finally:
            done.set()
            guard.join()

        result = ScheduleResult(status=solver.status_name(status).lower())
        if status == cp_model.MODEL_INVALID:
            result.diagnostics.append(builder.model.validate())
        if status not in (cp_model.OPTIMAL, cp_model.FEASIBLE):
            return result

        result.score = int(solver.value(builder.penalty))
        result.items = builder.extract(solver)
        result.diagnostics.extend(builder.notes)
        if relax:
            self._report_unplaced(result)
        return result

    def _report_unplaced(self, result: ScheduleResult) -> None:
        placed = Counter(item.lesson_id for item in result.items)
        for lesson in self.project.lessons:
            missing = lesson.weekly_hours - placed[lesson.id]
            if missing > 0:
                result.unscheduled.append(
                    {
                        "lesson_id": lesson.id,
                        "missing_hours": missing,
                        "reason_code": "NO_SLOT",
                        "reason_description": "Kurallara uyan boş saat kalmadı.",
                        "parking_info": [],
                    }
                )
        if result.unscheduled:
            total = sum(entry["missing_hours"] for entry in result.unscheduled)
            result.status = "feasible"
            result.diagnostics.append(f"{total} ders saati yerleştirilemedi.")

    # ------------------------------------------------------------ denetimler

    def _validate(self) -> None:
        project = self.project
        if not project.days:
            raise ValueError("En az bir çalışma günü tanımlanmalıdır.")
        if not project.lesson_hours:
            raise ValueError("En az bir ders saati tanımlanmalıdır.")
        if not project.lessons:
            raise ValueError("Program üretmek için en az bir ders tanımlanmalıdır.")
        branch_ids = {item.id for item in project.branches}
        teacher_ids = {item.id for item in project.teachers}
        room_types = {room.room_type for room in project.rooms}
        for lesson in project.lessons:
            if lesson.branch_id not in branch_ids:
                raise ValueError(f"{lesson.name}: geçerli bir şube seçilmemiş.")
            if set(lesson.teacher_ids) - teacher_ids:
                raise ValueError(f"{lesson.name}: bulunamayan öğretmen kimliği var.")
            if lesson.weekly_hours < 1:
                raise ValueError(f"{lesson.name}: haftalık saat en az 1 olmalıdır.")
            if lesson.room_type and lesson.room_type not in room_types:
                raise ValueError(
                    f"{lesson.name}: uygun oda bulunamadı. Odalar sekmesinden "
                    "bu türde bir oda ekleyin ya da dersin oda türünü kaldırın."
                )
            blocks = _block_lengths(lesson)
            if blocks and max(blocks) > len(project.lesson_hours):
                raise ValueError(f"{lesson.name}: blok deseni günlük ders saati kapasitesini aşıyor.")

    def _capacity_problems(self) -> list[str]:
        """Aramaya gerek kalmadan görülebilen, kesin sığmama durumları."""
        project = self.project
        slots = len(project.days) * len(project.lesson_hours)
        valid = {(day, hour.id) for day in project.days for hour in project.lesson_hours}
        problems: list[str] = []

        def closed(kind: str, key: str, owner: str) -> int:
            cells: set[tuple[str, str]] = set()
            for rule in project.constraints:
                if not rule.enabled or rule.level != "hard":
                    continue
                if rule.constraint_type not in {"global_forbidden_times", kind}:
                    continue
                selected = {str(v) for v in rule.parameters.get(key, [])}
                if rule.constraint_type == kind and selected and owner not in selected:
                    continue
                cells |= _coordinates(rule.parameters)
            return len(cells & valid)

        for teacher in project.teachers:
            load = sum(x.weekly_hours for x in project.lessons if teacher.id in x.teacher_ids)
            free = slots - closed("teacher_unavailable", "teacher_list", teacher.id)
            if load > free:
                problems.append(f"{teacher.name}: {load} saat dersi var, açık saat sayısı {free}.")
        for branch in project.branches:
            load = sum(x.weekly_hours for x in project.lessons if x.branch_id == branch.id)
            free = slots - closed("class_unavailable", "class_list", branch.id)
            if load > free:
                problems.append(f"{branch.name}: {load} saat dersi var, açık saat sayısı {free}.")
        if project.rooms:
            total = sum(x.weekly_hours for x in project.lessons)
            if total > slots * len(project.rooms):
                problems.append(
                    f"Odalar yetmiyor: {total} ders saati için {slots * len(project.rooms)} oda saati var."
                )
        return problems


def _block_lengths(lesson: Lesson) -> list[int]:
    pattern = str(lesson.block_pattern or "").strip()
    if not pattern:
        return []
    try:
        blocks = [int(part.strip()) for part in pattern.split("+") if part.strip()]
    except ValueError as exc:
        raise ValueError(f"{lesson.name}: blok deseni geçersiz ({pattern}).") from exc
    if not blocks or any(block <= 0 for block in blocks):
        raise ValueError(f"{lesson.name}: blok deseni pozitif sayılardan oluşmalıdır.")
    if sum(blocks) != lesson.weekly_hours:
        raise ValueError(
            f"{lesson.name}: blok deseni toplamı ({sum(blocks)}) "
            f"haftalık saate ({lesson.weekly_hours}) eşit olmalıdır."
        )
    return blocks


def _coordinates(parameters: dict) -> set[tuple[str, str]]:
    return {
        (str(item.get("d")), str(item.get("h")))
        for item in parameters.get("coordinates", [])
        if item.get("d") and item.get("h")
    }


class _ModelBuilder:
    """Tek bir CP-SAT modelini kurar ve çözümü programa çevirir.

    Gün ve saatler model içinde sıra numarasıyla (d, h) anılır.
    """

    def __init__(self, cp_model, project: Project, relax: bool) -> None:
        self.model = cp_model.CpModel()
        self.project = project
        self.relax = relax
        self.lessons = {lesson.id: lesson for lesson in project.lessons}
        self.hours = sorted(project.lesson_hours, key=lambda item: item.number)
        self.D = range(len(project.days))
        self.H = range(len(self.hours))
        self.hour_index = {str(hour.id): index for index, hour in enumerate(self.hours)}
        self.groups = self._room_groups()
        self.x: dict[tuple[str, int, int, int], object] = {}
        self.cells: dict[tuple[str, int, int], list] = {}
        self.penalties: list = []
        self.penalty = 0
        self.unplaced = 0
        self.early = 0
        self.notes: list[str] = []
        self._serial = 0

    # --------------------------------------------------------------- odalar

    def _room_groups(self) -> list[_RoomGroup]:
        if not self.project.rooms:
            return [_RoomGroup("", [None], unlimited=True)]
        rules = [
            {str(v) for v in c.parameters.get("room_list", [])}
            for c in self.project.constraints
            if c.enabled and c.constraint_type == "room_required"
        ]
        groups: dict[tuple, _RoomGroup] = {}
        for room in self.project.rooms:
            signature = (room.room_type, tuple(room.id in allowed for allowed in rules))
            groups.setdefault(signature, _RoomGroup(room.room_type, [])).room_ids.append(room.id)
        return list(groups.values())

    def _eligible_groups(self, lesson: Lesson) -> list[int]:
        return [
            index
            for index, group in enumerate(self.groups)
            if group.unlimited or not lesson.room_type or group.room_type == lesson.room_type
        ]

    # ------------------------------------------------------------- yardımcı

    def _name(self, prefix: str) -> str:
        self._serial += 1
        return f"{prefix}{self._serial}"

    def _bool(self, prefix: str = "b"):
        return self.model.new_bool_var(self._name(prefix))

    def occ(self, lesson_ids, d: int, h: int) -> list:
        return [v for lid in lesson_ids for v in self.cells.get((lid, d, h), ())]

    def day(self, lesson_ids, d: int) -> list:
        return [v for h in self.H for v in self.occ(lesson_ids, d, h)]

    def any_of(self, variables: list):
        flag = self._bool("any")
        if variables:
            self.model.add_max_equality(flag, variables)
        else:
            self.model.add(flag == 0)
        return flag

    def _slack(self, weight: int, expression):
        """Tercih ihlali: max(0, expression) kadar ceza."""
        slack = self.model.new_int_var(0, BIG, self._name("s"))
        self.model.add(slack >= expression)
        self.penalties.append(weight * slack)

    def at_most(self, rule: Constraint, expression, bound) -> None:
        if rule.level == "hard":
            self.model.add(expression <= bound)
        else:
            self._slack(max(1, int(rule.weight)), expression - bound)

    def at_least(self, rule: Constraint, expression, bound: int, when=None) -> None:
        if rule.level == "hard":
            added = self.model.add(expression >= bound)
            if when is not None:
                added.only_enforce_if(when)
        else:
            target = bound if when is None else bound * when
            self._slack(max(1, int(rule.weight)), target - expression)

    def equal(self, rule: Constraint, left, right) -> None:
        if rule.level == "hard":
            self.model.add(left == right)
        else:
            weight = max(1, int(rule.weight))
            self._slack(weight, left - right)
            self._slack(weight, right - left)

    def forbid(self, rule: Constraint, variable) -> None:
        if rule.level == "hard":
            self.model.add(variable == 0)
        else:
            self.penalties.append(max(1, int(rule.weight)) * variable)

    # ---------------------------------------------------------------- kurma

    def build(self, progress: Callable[[str], None]) -> None:
        total = len(self.lessons)
        missing = []
        for index, lesson in enumerate(self.project.lessons, start=1):
            if index == 1 or index % 25 == 0 or index == total:
                progress(f"Ders modelleniyor ({index}/{total})…")
            missing.append(self._add_lesson(lesson))
        self._add_conflicts()

        progress("Kurallar ekleniyor…")
        for rule in self.project.constraints:
            if rule.enabled:
                self._add_rule(rule)

        self.penalty = sum(self.penalties) if self.penalties else 0
        self.unplaced = sum(missing) if self.relax else 0
        # Eşitlik bozucu: erken saat, sonra laboratuvar gibi özel odaları ihtiyacı olmayana vermemek.
        special = {
            index
            for index, group in enumerate(self.groups)
            if group.room_type not in {"", "standard", "classroom"}
        }
        self.early = sum(
            (4 * h + (1 if g in special and not self.lessons[lid].room_type else 0)) * var
            for (lid, _d, h, g), var in self.x.items()
        )
        self.model.minimize(UNPLACED_COST * self.unplaced + SOFT_COST * self.penalty + self.early)

    def _add_lesson(self, lesson: Lesson):
        model = self.model
        groups = self._eligible_groups(lesson)
        for d in self.D:
            for h in self.H:
                cell = []
                for g in groups:
                    var = model.new_bool_var(f"x{len(self.x)}")
                    self.x[(lesson.id, d, h, g)] = var
                    cell.append(var)
                self.cells[(lesson.id, d, h)] = cell
        everything = self.day_all(lesson.id)

        blocks = _block_lengths(lesson)
        if blocks:
            self._add_blocks(lesson, blocks, groups)
        missing = 0
        if self.relax:
            missing = model.new_int_var(0, lesson.weekly_hours, self._name("missing"))
            model.add(sum(everything) + missing == lesson.weekly_hours)
        else:
            model.add(sum(everything) == lesson.weekly_hours)
        return missing

    def day_all(self, lesson_id: str) -> list:
        return [v for d in self.D for h in self.H for v in self.cells[(lesson_id, d, h)]]

    def _add_blocks(self, lesson: Lesson, blocks: list[int], groups: list[int]) -> None:
        model = self.model
        coverage: dict[tuple[int, int, int], list] = {}
        starting: dict[tuple[int, int], list] = {}
        ending: dict[tuple[int, int], list] = {}
        for length, count in Counter(blocks).items():
            chosen = []
            for d in self.D:
                for start in range(len(self.hours) - length + 1):
                    for g in groups:
                        var = self._bool("block")
                        chosen.append(var)
                        starting.setdefault((d, start), []).append(var)
                        ending.setdefault((d, start + length), []).append(var)
                        for h in range(start, start + length):
                            coverage.setdefault((d, h, g), []).append(var)
            if self.relax:
                model.add(sum(chosen) <= count)
            else:
                model.add(sum(chosen) == count)
        for d in self.D:
            for h in self.H:
                for g in groups:
                    model.add(self.x[(lesson.id, d, h, g)] == sum(coverage.get((d, h, g), [])))
            # İki blok bitişip daha uzun bir blok oluşturamaz.
            for boundary in range(1, len(self.hours)):
                joined = ending.get((d, boundary), []) + starting.get((d, boundary), [])
                if joined:
                    model.add(sum(joined) <= 1)

    def _add_conflicts(self) -> None:
        by_branch: dict[str, list[str]] = {}
        by_teacher: dict[str, list[str]] = {}
        for lesson in self.project.lessons:
            by_branch.setdefault(lesson.branch_id, []).append(lesson.id)
            for teacher_id in set(lesson.teacher_ids):
                by_teacher.setdefault(teacher_id, []).append(lesson.id)

        by_room: dict[tuple[int, int, int], list] = {}
        for (_lesson, d, h, g), var in self.x.items():
            by_room.setdefault((d, h, g), []).append(var)

        for d in self.D:
            for h in self.H:
                for owned in (*by_branch.values(), *by_teacher.values()):
                    selected = self.occ(owned, d, h)
                    if len(selected) > 1:
                        self.model.add(sum(selected) <= 1)
        for (_d, _h, g), selected in by_room.items():
            group = self.groups[g]
            if not group.unlimited and len(selected) > len(group.room_ids):
                self.model.add(sum(selected) <= len(group.room_ids))

    # --------------------------------------------------------------- kurallar

    def _targets(self, params: dict) -> list[str]:
        """Kuralın uygulanacağı dersler. Hiç seçim yoksa bütün dersler."""
        chosen = [str(v) for v in params.get("lesson_list", [])]
        if params.get("lesson"):
            chosen.append(str(params["lesson"]))
        teachers = {str(v) for v in params.get("teacher_list", [])}
        branches = {str(v) for v in params.get("class_list", [])}
        if not (chosen or teachers or branches):
            return list(self.lessons)
        for lesson in self.project.lessons:
            if teachers.intersection(lesson.teacher_ids) or lesson.branch_id in branches:
                chosen.append(lesson.id)
        return [lid for lid in dict.fromkeys(chosen) if lid in self.lessons]

    def _teacher_groups(self, params: dict, everyone: bool) -> list[list[str]]:
        ids = [] if everyone else [str(v) for v in params.get("teacher_list", [])]
        ids = ids or [t.id for t in self.project.teachers]
        return [[x.id for x in self.project.lessons if tid in x.teacher_ids] for tid in ids]

    def _class_groups(self, params: dict) -> list[list[str]]:
        ids = [str(v) for v in params.get("class_list", [])]
        ids = ids or [b.id for b in self.project.branches]
        return [[x.id for x in self.project.lessons if x.branch_id == bid] for bid in ids]

    def _gaps(self, lesson_ids: list[str], d: int) -> list:
        """Günün ilk ve son dersi arasında kalan boş saatleri gösteren değişkenler."""
        taken = [sum(self.occ(lesson_ids, d, h)) for h in self.H]
        seen_before = [self._bool("pre") for _ in self.H]
        seen_after = [self._bool("post") for _ in self.H]
        gaps = []
        for h in self.H:
            self.model.add(seen_before[h] >= taken[h])
            self.model.add(seen_after[h] >= taken[h])
            if h:
                self.model.add(seen_before[h] >= seen_before[h - 1])
                self.model.add(seen_after[h - 1] >= seen_after[h])
        for h in self.H:
            gap = self._bool("gap")
            self.model.add(gap >= seen_before[h] + seen_after[h] - 1 - taken[h])
            gaps.append(gap)
        return gaps

    def _add_rule(self, rule: Constraint) -> None:
        params = rule.parameters or {}
        kind = rule.constraint_type
        base = kind.removeprefix("all_")
        if kind.startswith("all_teachers_"):
            base = "teacher_" + kind.removeprefix("all_teachers_")
        everyone = kind.startswith("all_teachers_")
        number = int(params.get("number", 1) or 0)
        targets = self._targets(params)
        model = self.model

        if kind in {"global_forbidden_times", "teacher_unavailable", "class_unavailable"}:
            cells = _coordinates(params)
            for lid in targets:
                for d, day in enumerate(self.project.days):
                    for h, hour in enumerate(self.hours):
                        if (day, str(hour.id)) in cells:
                            for var in self.cells[(lid, d, h)]:
                                self.forbid(rule, var)

        elif kind == "lesson_fixed_slots":
            cells = _coordinates(params)
            for lid in targets:
                for d, day in enumerate(self.project.days):
                    for h, hour in enumerate(self.hours):
                        if (day, str(hour.id)) in cells:
                            self.at_least(rule, sum(self.cells[(lid, d, h)]), 1)

        elif kind == "room_required":
            allowed = {str(v) for v in params.get("room_list", [])}
            wanted = set(targets)
            for (lid, _d, _h, g), var in self.x.items():
                if lid in wanted and self.groups[g].room_ids[0] not in allowed:
                    self.forbid(rule, var)

        elif base in {"teacher_max_hours_daily", "teacher_min_hours_daily", "class_max_hours_daily"}:
            groups = (
                self._class_groups(params)
                if base == "class_max_hours_daily"
                else self._teacher_groups(params, everyone)
            )
            for lessons in groups:
                for d in self.D:
                    selected = self.day(lessons, d)
                    if not selected:
                        continue
                    if base == "teacher_min_hours_daily":
                        self.at_least(rule, sum(selected), number, when=self.any_of(selected))
                    else:
                        self.at_most(rule, sum(selected), number)

        elif base in {"teacher_max_days", "teacher_min_days"}:
            for lessons in self._teacher_groups(params, everyone):
                active = sum(self.any_of(self.day(lessons, d)) for d in self.D)
                if base == "teacher_min_days":
                    self.at_least(rule, active, number)
                else:
                    self.at_most(rule, active, number)

        elif base in {"teacher_max_consecutive", "class_max_consecutive"}:
            limit = max(1, number)
            groups = (
                self._class_groups(params)
                if base == "class_max_consecutive"
                else self._teacher_groups(params, everyone)
            )
            for lessons in groups:
                for d in self.D:
                    for start in range(len(self.hours) - limit):
                        window = [v for h in range(start, start + limit + 1) for v in self.occ(lessons, d, h)]
                        self.at_most(rule, sum(window), limit)

        elif base in {"teacher_max_gaps_daily", "teacher_max_gaps_weekly", "class_max_gaps_daily"}:
            groups = (
                self._class_groups(params)
                if base == "class_max_gaps_daily"
                else self._teacher_groups(params, everyone)
            )
            for lessons in groups:
                if base == "teacher_max_gaps_weekly":
                    self.at_most(rule, sum(g for d in self.D for g in self._gaps(lessons, d)), number)
                else:
                    for d in self.D:
                        self.at_most(rule, sum(self._gaps(lessons, d)), number)

        elif base == "teacher_max_days_in_range":
            chosen = [self.hour_index[str(v)] for v in params.get("hour_list", []) if str(v) in self.hour_index]
            for lessons in self._teacher_groups(params, everyone):
                active = [
                    self.any_of([v for h in chosen for v in self.occ(lessons, d, h)]) for d in self.D
                ]
                self.at_most(rule, sum(active), number)

        elif kind == "lesson_mutually_exclusive":
            for d in self.D:
                for h in self.H:
                    selected = self.occ(targets, d, h)
                    if len(selected) > 1:
                        self.at_most(rule, sum(selected), 1)

        elif kind == "lesson_preferred_start_set":
            preferred = {self.hour_index.get(str(v)) for v in params.get("hour_list", [])}
            wanted = set(targets)
            for (lid, _d, h, _g), var in self.x.items():
                if lid in wanted and h not in preferred:
                    self.forbid(rule, var)

        elif kind == "lesson_preferred_start":
            values = params.get("hour_list") or [params.get("hour_id")]
            latest = self.hour_index.get(str(values[0]))
            if latest is None:
                return
            for lid in targets:
                for d in self.D:
                    early = [v for h in range(latest + 1) for v in self.cells[(lid, d, h)]]
                    self.at_least(rule, sum(early), 1, when=self.any_of(self.day([lid], d)))

        elif kind == "lesson_same_start_datetime":
            for other in targets[1:]:
                for d in self.D:
                    for h in self.H:
                        self.equal(rule, sum(self.cells[(targets[0], d, h)]), sum(self.cells[(other, d, h)]))

        elif kind in {"lesson_min_days_between", "lesson_max_days_between"}:
            gap = max(1, number)
            for lid in targets:
                active = [self.any_of(self.day([lid], d)) for d in self.D]
                for left in self.D:
                    for right in range(left + 1, len(active)):
                        if kind == "lesson_min_days_between":
                            if right - left <= gap:
                                self.at_most(rule, active[left] + active[right], 1)
                        elif right - left > gap + 1:
                            between = sum(active[left + 1 : right])
                            self.at_most(rule, active[left] + active[right] - between, 1)

        elif kind == "spread_lessons":
            for lid in targets:
                upper = self.lessons[lid].weekly_hours
                counts = [sum(self.day([lid], d)) for d in self.D]
                high = model.new_int_var(0, upper, self._name("high"))
                low = model.new_int_var(0, upper, self._name("low"))
                for count in counts:
                    model.add(high >= count)
                    model.add(low <= count)
                self.at_most(rule, high - low, 1)

        elif kind == "no_consecutive_hard_lessons":
            # Aynı dersin kendi bloğu serbesttir; yasak olan iki farklı zor dersin art arda gelmesi.
            branches: dict[str, list[str]] = {}
            for lid in targets:
                branches.setdefault(self.lessons[lid].branch_id, []).append(lid)
            for lessons in branches.values():
                for lid in lessons:
                    others = [o for o in lessons if o != lid]
                    for d in self.D:
                        for h in range(len(self.hours) - 1):
                            pair = self.occ([lid], d, h) + self.occ(others, d, h + 1)
                            if others:
                                self.at_most(rule, sum(pair), 1)

        elif kind in {"lesson_same_day", "lesson_grouped", "lesson_same_hour"}:
            if len(targets) < 2:
                return
            anchor = max(targets, key=lambda lid: self.lessons[lid].weekly_hours)
            others = [lid for lid in targets if lid != anchor]
            if kind == "lesson_same_hour":
                for h in self.H:
                    used = self.any_of([v for d in self.D for v in self.cells[(anchor, d, h)]])
                    for lid in others:
                        mine = self.any_of([v for d in self.D for v in self.cells[(lid, d, h)]])
                        self.at_most(rule, mine - used, 0)
                return
            for d in self.D:
                used = self.any_of(self.day([anchor], d))
                for lid in others:
                    mine = self.any_of(self.day([lid], d))
                    if kind == "lesson_same_day":
                        self.equal(rule, mine, used)
                    else:
                        self.at_most(rule, mine - used, 0)

        elif kind in {"lesson_sequential", "lesson_consecutive"}:
            if len(targets) != 2:
                return
            first, second = targets
            if kind == "lesson_sequential":
                started = None
                for d in self.D:
                    for h in self.H:
                        now = self._bool("after")
                        model.add(now >= sum(self.cells[(second, d, h)]))
                        if started is not None:
                            model.add(now >= started)
                        started = now
                        self.at_most(rule, sum(self.cells[(first, d, h)]) + now, 1)
                return
            fewer = min(targets, key=lambda lid: self.lessons[lid].weekly_hours)
            for d in self.D:
                pairs = []
                for h in range(len(self.hours) - 1):
                    for a, b in ((first, second), (second, first)):
                        pair = self._bool("pair")
                        model.add(pair <= sum(self.cells[(a, d, h)]))
                        model.add(pair <= sum(self.cells[(b, d, h + 1)]))
                        pairs.append(pair)
                self.at_least(rule, sum(pairs), 1, when=self.any_of(self.day([fewer], d)))

        else:
            self.notes.append(f"Tanınmayan kural atlandı: {rule.name or kind}")

    # ----------------------------------------------------------------- sonuç

    def extract(self, solver) -> list[ScheduleItem]:
        placed: dict[tuple[int, int], dict[str, list[int]]] = {}
        for (lid, d, h, g), var in self.x.items():
            if solver.boolean_value(var):
                placed.setdefault((d, g), {}).setdefault(lid, []).append(h)

        items: list[tuple[int, int, str, ScheduleItem]] = []
        favourite: dict[str, str] = {}
        for (d, g), lessons in sorted(placed.items()):
            runs = []
            for lid, hours in lessons.items():
                hours.sort()
                run = [hours[0]]
                for h in hours[1:]:
                    if h != run[-1] + 1:
                        runs.append((run, lid))
                        run = []
                    run.append(h)
                runs.append((run, lid))
            # Başlangıca göre açgözlü dağıtım: aralık boyayarak her bloğa tek oda düşer.
            group = self.groups[g]
            free_from: dict[str | None, int] = {room: 0 for room in group.room_ids}
            for run, lid in sorted(runs, key=lambda entry: (entry[0][0], entry[1])):
                if group.unlimited:
                    room = None
                else:
                    free = [r for r, at in free_from.items() if at <= run[0]]
                    branch = self.lessons[lid].branch_id
                    room = favourite.get(branch) if favourite.get(branch) in free else free[0]
                    favourite.setdefault(branch, room)
                    free_from[room] = run[-1] + 1
                for h in run:
                    item = ScheduleItem(
                        lesson_id=lid,
                        day=self.project.days[d],
                        lesson_hour_id=self.hours[h].id,
                        room_id=room,
                    )
                    items.append((d, h, self.lessons[lid].name, item))
        items.sort(key=lambda entry: entry[:3])
        return [entry[3] for entry in items]
