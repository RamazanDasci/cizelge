from __future__ import annotations

import json
from dataclasses import dataclass
from typing import TYPE_CHECKING, Any

if TYPE_CHECKING:
    from timetable.domain.models import Constraint, Project


@dataclass(frozen=True, slots=True)
class RuleDefinition:
    key: str
    label: str
    category: str
    description: str
    inputs: tuple[str, ...]
    number_label: str = "Değer"
    number_min: int = 0
    number_max: int = 50
    minimum_lessons: int = 1
    maximum_lessons: int | None = None
    recommended_level: str = "hard"


RULE_CATALOG: tuple[RuleDefinition, ...] = (
    RuleDefinition(
        "global_forbidden_times",
        "Tüm okul için kapalı zamanlar",
        "Okul Geneli",
        "Tatil, tören, ortak etkinlik veya okulun ders yapılamayacağı zamanları işaretleyin.",
        ("coordinates",),
    ),
    RuleDefinition(
        "teacher_unavailable",
        "Öğretmenin kapalı olduğu saatler",
        "Öğretmen",
        "Seçili öğretmenlerin ders veremeyeceği gün ve saatleri işaretleyin.",
        ("teacher_list", "coordinates"),
    ),
    RuleDefinition(
        "teacher_max_days",
        "Öğretmen haftada en fazla kaç gün gelsin?",
        "Öğretmen",
        "Seçili öğretmenlerin haftalık çalışma gününü sınırlar.",
        ("teacher_list", "number"),
        number_label="Maksimum gün",
        number_min=1,
        number_max=7,
    ),
    RuleDefinition(
        "teacher_min_days",
        "Öğretmen haftada en az kaç gün gelsin?",
        "Öğretmen",
        "Ders yükünü seçili öğretmenler için en az belirtilen güne yayar.",
        ("teacher_list", "number"),
        number_label="Minimum gün",
        number_min=1,
        number_max=7,
    ),
    RuleDefinition(
        "teacher_max_gaps_daily",
        "Öğretmenin günlük maksimum boşluğu",
        "Öğretmen",
        "İlk ve son ders arasında kalabilecek boş ders sayısını sınırlar.",
        ("teacher_list", "number"),
        number_label="Maksimum boş ders",
        number_min=0,
        number_max=12,
    ),
    RuleDefinition(
        "teacher_max_gaps_weekly",
        "Öğretmenin haftalık maksimum boşluğu",
        "Öğretmen",
        "Hafta boyunca oluşabilecek toplam boş ders sayısını sınırlar.",
        ("teacher_list", "number"),
        number_label="Maksimum haftalık boşluk",
        number_min=0,
        number_max=50,
    ),
    RuleDefinition(
        "teacher_max_hours_daily",
        "Öğretmenin günlük maksimum ders saati",
        "Öğretmen",
        "Seçili öğretmenlerin bir günde girebileceği ders sayısını sınırlar.",
        ("teacher_list", "number"),
        number_label="Maksimum ders",
        number_min=1,
        number_max=20,
    ),
    RuleDefinition(
        "teacher_min_hours_daily",
        "Öğretmenin geldiği gün minimum ders saati",
        "Öğretmen",
        "Öğretmen okula geldiği bir günde en az belirtilen kadar ders yapar.",
        ("teacher_list", "number"),
        number_label="Minimum ders",
        number_min=1,
        number_max=20,
    ),
    RuleDefinition(
        "teacher_max_consecutive",
        "Öğretmenin peş peşe maksimum dersi",
        "Öğretmen",
        "Seçili öğretmenlerin aralıksız işleyebileceği ders sayısını sınırlar.",
        ("teacher_list", "number"),
        number_label="Maksimum ardışık ders",
        number_min=1,
        number_max=12,
    ),
    RuleDefinition(
        "teacher_max_days_in_range",
        "Öğretmenin saat aralığında maksimum günü",
        "Öğretmen",
        "Örneğin ilk iki derse haftada en fazla üç gün gelmesi gibi kurallar tanımlar.",
        ("teacher_list", "time_range", "number"),
        number_label="Maksimum gün",
        number_min=1,
        number_max=7,
    ),
    RuleDefinition(
        "all_teachers_max_days",
        "Tüm öğretmenler için maksimum iş günü",
        "Tüm Öğretmenler",
        "Kadrodaki her öğretmen için aynı haftalık maksimum gün sınırını uygular.",
        ("number",),
        number_label="Maksimum gün",
        number_min=1,
        number_max=7,
    ),
    RuleDefinition(
        "all_teachers_min_days",
        "Tüm öğretmenler için minimum iş günü",
        "Tüm Öğretmenler",
        "Kadrodaki her öğretmenin derslerini en az belirtilen güne yayar.",
        ("number",),
        number_label="Minimum gün",
        number_min=1,
        number_max=7,
    ),
    RuleDefinition(
        "all_teachers_max_gaps_daily",
        "Tüm öğretmenler için günlük maksimum boşluk",
        "Tüm Öğretmenler",
        "Her öğretmenin günlük boş ders sayısına ortak sınır koyar.",
        ("number",),
        number_label="Maksimum boş ders",
        number_min=0,
        number_max=12,
    ),
    RuleDefinition(
        "all_teachers_max_gaps_weekly",
        "Tüm öğretmenler için haftalık maksimum boşluk",
        "Tüm Öğretmenler",
        "Her öğretmenin haftalık toplam boş ders sayısına ortak sınır koyar.",
        ("number",),
        number_label="Maksimum haftalık boşluk",
        number_min=0,
        number_max=50,
    ),
    RuleDefinition(
        "all_teachers_max_hours_daily",
        "Tüm öğretmenler için günlük maksimum ders",
        "Tüm Öğretmenler",
        "Kadrodaki her öğretmenin günlük ders yükünü sınırlar.",
        ("number",),
        number_label="Maksimum ders",
        number_min=1,
        number_max=20,
    ),
    RuleDefinition(
        "all_teachers_min_hours_daily",
        "Tüm öğretmenler için günlük minimum ders",
        "Tüm Öğretmenler",
        "Öğretmen okula geldiğinde en az belirtilen kadar ders yapmasını sağlar.",
        ("number",),
        number_label="Minimum ders",
        number_min=1,
        number_max=20,
    ),
    RuleDefinition(
        "all_teachers_max_consecutive",
        "Tüm öğretmenler için peş peşe maksimum ders",
        "Tüm Öğretmenler",
        "Kadrodaki her öğretmenin aralıksız ders sayısını sınırlar.",
        ("number",),
        number_label="Maksimum ardışık ders",
        number_min=1,
        number_max=12,
    ),
    RuleDefinition(
        "all_teachers_max_days_in_range",
        "Tüm öğretmenler için saat aralığında maksimum gün",
        "Tüm Öğretmenler",
        "Belirli ders saatlerine geliş gününü tüm kadro için sınırlar.",
        ("time_range", "number"),
        number_label="Maksimum gün",
        number_min=1,
        number_max=7,
    ),
    RuleDefinition(
        "class_unavailable",
        "Şubenin ders yapamayacağı saatler",
        "Sınıf / Şube",
        "Seçili şubelerin ders yapılamayacağı gün ve saatleri işaretleyin.",
        ("class_list", "coordinates"),
    ),
    RuleDefinition(
        "class_max_hours_daily",
        "Şubenin günlük maksimum ders saati",
        "Sınıf / Şube",
        "Seçili şubelerin bir günde görebileceği ders sayısını sınırlar.",
        ("class_list", "number"),
        number_label="Maksimum ders",
        number_min=1,
        number_max=20,
    ),
    RuleDefinition(
        "class_max_gaps_daily",
        "Şubenin günlük maksimum boş dersi",
        "Sınıf / Şube",
        "Şubenin ilk ve son dersi arasında oluşabilecek boşluğu sınırlar.",
        ("class_list", "number"),
        number_label="Maksimum boş ders",
        number_min=0,
        number_max=12,
    ),
    RuleDefinition(
        "class_max_consecutive",
        "Şubenin peş peşe maksimum dersi",
        "Sınıf / Şube",
        "Öğrencilerin aralıksız görebileceği ders sayısını sınırlar.",
        ("class_list", "number"),
        number_label="Maksimum ardışık ders",
        number_min=1,
        number_max=12,
    ),
    RuleDefinition(
        "room_required",
        "Ders için zorunlu oda / mekân",
        "Oda",
        "Seçili dersleri laboratuvar, spor salonu veya belirli dersliklere sınırlar.",
        ("lesson_list", "room_list"),
    ),
    RuleDefinition(
        "spread_lessons",
        "Dersleri haftaya dengeli dağıt",
        "Ders Zamanı",
        "Seçili derslerin aynı güne yığılmasını azaltarak haftaya dengeli yayılmasını sağlar.",
        ("lesson_list",),
        recommended_level="soft",
    ),
    RuleDefinition(
        "no_consecutive_hard_lessons",
        "Zor dersler peş peşe gelmesin",
        "Ders Zamanı",
        "Seçili yoğun derslerin aynı şubede art arda gelmesini engeller.",
        ("lesson_list",),
        minimum_lessons=2,
    ),
    RuleDefinition(
        "lesson_fixed_slots",
        "Dersi belirli gün ve saate sabitle",
        "Ders Zamanı",
        "Bir dersi seçili hücrelere zorunlu olarak yerleştirir.",
        ("lesson_list", "coordinates"),
        minimum_lessons=1,
        maximum_lessons=1,
    ),
    RuleDefinition(
        "lesson_preferred_start",
        "Ders için tercih edilen başlangıç saati",
        "Ders Zamanı",
        "Seçili derslerin belirtilen saate kadar başlamasını tercih eder.",
        ("lesson_list", "hour"),
        recommended_level="soft",
    ),
    RuleDefinition(
        "lesson_preferred_start_set",
        "Ders için tercih edilen saatler",
        "Ders Zamanı",
        "Seçili dersleri işaretlenen ders saatlerine yerleştirmeyi ödüllendirir.",
        ("lesson_list", "hour_list"),
        recommended_level="soft",
    ),
    RuleDefinition(
        "lesson_min_days_between",
        "Ders oturumları arasında minimum gün",
        "Ders Zamanı",
        "Aynı dersin farklı oturumları arasında en az belirtilen gün kadar ara bırakır.",
        ("lesson_list", "number"),
        number_label="Minimum gün aralığı",
        number_min=1,
        number_max=6,
    ),
    RuleDefinition(
        "lesson_max_days_between",
        "Ders oturumları arasında maksimum gün",
        "Ders Zamanı",
        "Aynı dersin oturumlarının birbirinden fazla uzaklaşmasını engeller.",
        ("lesson_list", "number"),
        number_label="Maksimum gün aralığı",
        number_min=1,
        number_max=6,
    ),
    RuleDefinition(
        "lesson_same_start_datetime",
        "Dersleri aynı gün ve saatte başlat",
        "Ders İlişkileri",
        "Seçili derslerin tüm oturumlarını eş zamanlı hale getirir.",
        ("lesson_list",),
        minimum_lessons=2,
    ),
    RuleDefinition(
        "lesson_same_day",
        "Dersleri aynı güne yerleştir",
        "Ders İlişkileri",
        "Seçili ders oturumlarının aynı gün içinde yer almasını sağlar.",
        ("lesson_list",),
        minimum_lessons=2,
    ),
    RuleDefinition(
        "lesson_same_hour",
        "Dersleri farklı günlerde aynı saate yerleştir",
        "Ders İlişkileri",
        "Seçili derslerin saat tutarlılığını sağlar.",
        ("lesson_list",),
        minimum_lessons=2,
    ),
    RuleDefinition(
        "lesson_sequential",
        "Dersleri sıralı yerleştir",
        "Ders İlişkileri",
        "Listede ilk seçilen dersin ikinci dersten önce olmasını sağlar.",
        ("lesson_list",),
        minimum_lessons=2,
        maximum_lessons=2,
    ),
    RuleDefinition(
        "lesson_consecutive",
        "Dersleri ardışık yerleştir",
        "Ders İlişkileri",
        "Seçili iki dersi aynı gün peş peşe getirir.",
        ("lesson_list",),
        minimum_lessons=2,
        maximum_lessons=2,
    ),
    RuleDefinition(
        "lesson_grouped",
        "Ders oturumlarını aynı gün grupla",
        "Ders İlişkileri",
        "Seçili dersleri aynı gün içinde toplar.",
        ("lesson_list",),
        minimum_lessons=2,
    ),
    RuleDefinition(
        "lesson_mutually_exclusive",
        "Dersler aynı saate gelmesin",
        "Ders İlişkileri",
        "Seçili derslerin hiçbir zaman aynı slota yerleşmemesini sağlar.",
        ("lesson_list",),
        minimum_lessons=2,
    ),
)

RULE_BY_KEY = {rule.key: rule for rule in RULE_CATALOG}
RULE_CATEGORIES = tuple(dict.fromkeys(rule.category for rule in RULE_CATALOG))


def _as_list(value: Any) -> list[str]:
    if value in (None, ""):
        return []
    if isinstance(value, (list, tuple, set)):
        return [str(item) for item in value]
    return [str(value)]


def normalize_coordinates(value: Any) -> list[dict[str, str]]:
    if isinstance(value, str):
        try:
            value = json.loads(value)
        except json.JSONDecodeError:
            return []
    if not isinstance(value, list):
        return []
    return [
        {"d": str(item.get("d")), "h": str(item.get("h"))}
        for item in value
        if isinstance(item, dict) and item.get("d") and item.get("h")
    ]


def constraint_summary(constraint: "Constraint", project: "Project") -> str:
    params = constraint.parameters or {}
    teachers = {item.id: item.name for item in project.teachers}
    branches = {item.id: item.name for item in project.branches}
    rooms = {item.id: item.name for item in project.rooms}
    lessons = {
        item.id: f"{branches.get(item.branch_id, '—')} · {item.name}"
        for item in project.lessons
    }
    hours = {
        item.id: f"{item.number}. ders ({item.start_time}-{item.end_time})"
        for item in project.lesson_hours
    }
    days = {
        "monday": "Pazartesi",
        "tuesday": "Salı",
        "wednesday": "Çarşamba",
        "thursday": "Perşembe",
        "friday": "Cuma",
        "saturday": "Cumartesi",
        "sunday": "Pazar",
    }

    parts: list[str] = []
    mappings = (
        ("teacher_list", "Öğretmen", teachers),
        ("class_list", "Şube", branches),
        ("lesson_list", "Ders", lessons),
        ("room_list", "Oda", rooms),
    )
    for key, label, lookup in mappings:
        values = _as_list(params.get(key))
        if values:
            parts.append(f"{label}: {', '.join(lookup.get(item, item) for item in values)}")

    coordinates = normalize_coordinates(params.get("coordinates"))
    if coordinates:
        labels = [
            f"{days.get(item['d'], item['d'])} {hours.get(item['h'], item['h'])}"
            for item in coordinates[:4]
        ]
        if len(coordinates) > 4:
            labels.append(f"+{len(coordinates) - 4} slot")
        parts.append("Zaman: " + ", ".join(labels))

    hour_values = _as_list(params.get("hour_list"))
    if hour_values and not coordinates:
        parts.append("Saat: " + ", ".join(hours.get(item, item) for item in hour_values))
    if params.get("hour") and not coordinates:
        hour_value = str(params["hour"])
        hour_label = hours.get(hour_value)
        if not hour_label and hour_value.isdigit():
            hour_label = f"{hour_value}. ders"
        parts.append(f"Saat: {hour_label or hour_value}")
    if params.get("start_hour") or params.get("end_hour"):
        start = hours.get(str(params.get("start_hour")), str(params.get("start_hour") or "—"))
        end = hours.get(str(params.get("end_hour")), str(params.get("end_hour") or "—"))
        parts.append(f"Aralık: {start} → {end}")
    if params.get("number") not in (None, ""):
        definition = RULE_BY_KEY.get(constraint.constraint_type)
        label = definition.number_label if definition else "Değer"
        parts.append(f"{label}: {params['number']}")

    return " · ".join(parts) if parts else "Ek parametre gerektirmeyen kural"
