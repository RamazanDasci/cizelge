from __future__ import annotations

import html
import json
from typing import Any

from PySide6.QtCore import QEvent, QSize, Qt
from PySide6.QtGui import QColor, QKeySequence, QShortcut
from PySide6.QtWidgets import (
    QApplication,
    QAbstractItemView,
    QCheckBox,
    QComboBox,
    QDialog,
    QDialogButtonBox,
    QFormLayout,
    QFrame,
    QGridLayout,
    QGroupBox,
    QHBoxLayout,
    QHeaderView,
    QLabel,
    QLineEdit,
    QListWidget,
    QListWidgetItem,
    QMessageBox,
    QPushButton,
    QScrollArea,
    QSizePolicy,
    QSpinBox,
    QTabWidget,
    QTableWidget,
    QTableWidgetItem,
    QTextEdit,
    QVBoxLayout,
    QWidget,
)

from timetable.domain.models import Constraint, Project
from timetable.domain.rules import (
    RULE_BY_KEY,
    RULE_CATALOG,
    RULE_CATEGORIES,
    RuleDefinition,
    normalize_coordinates,
)
from timetable.ui.formatters import room_type_label
from timetable.ui.theme import COLORS
from timetable.ui.widgets import FullscreenToggleButton, StandardComboBox


DAY_LABELS = {
    "monday": "Pazartesi",
    "tuesday": "Salı",
    "wednesday": "Çarşamba",
    "thursday": "Perşembe",
    "friday": "Cuma",
    "saturday": "Cumartesi",
    "sunday": "Pazar",
}


class EntityChecklist(QWidget):
    def __init__(
        self,
        items: list[tuple[str, str]],
        *,
        placeholder: str,
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(parent)
        self._selection_order: list[str] = []
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(7)

        top = QHBoxLayout()
        self.search = QLineEdit()
        self.search.setPlaceholderText(placeholder)
        self.search.textChanged.connect(self._apply_filter)
        select_all = QPushButton("Tümünü seç")
        select_all.setObjectName("compactSecondary")
        select_all.clicked.connect(self.select_all)
        clear = QPushButton("Temizle")
        clear.setObjectName("compactSecondary")
        clear.clicked.connect(self.clear_selection)
        top.addWidget(self.search, 1)
        top.addWidget(select_all)
        top.addWidget(clear)
        layout.addLayout(top)

        self.list = QListWidget()
        self.list.setSelectionMode(QAbstractItemView.SelectionMode.NoSelection)
        self.list.setMinimumHeight(120)
        self.list.itemChanged.connect(self._item_changed)
        for value, label in items:
            item = QListWidgetItem(label)
            item.setData(Qt.ItemDataRole.UserRole, value)
            item.setFlags(
                Qt.ItemFlag.ItemIsEnabled | Qt.ItemFlag.ItemIsUserCheckable
            )
            item.setCheckState(Qt.CheckState.Unchecked)
            self.list.addItem(item)
        layout.addWidget(self.list)

    def _item_changed(self, item: QListWidgetItem) -> None:
        value = str(item.data(Qt.ItemDataRole.UserRole))
        if item.checkState() == Qt.CheckState.Checked:
            if value not in self._selection_order:
                self._selection_order.append(value)
        elif value in self._selection_order:
            self._selection_order.remove(value)

    def _apply_filter(self, text: str) -> None:
        query = text.strip().casefold()
        for index in range(self.list.count()):
            item = self.list.item(index)
            item.setHidden(bool(query) and query not in item.text().casefold())

    def selected_values(self) -> list[str]:
        checked = {
            str(self.list.item(index).data(Qt.ItemDataRole.UserRole))
            for index in range(self.list.count())
            if self.list.item(index).checkState() == Qt.CheckState.Checked
        }
        ordered = [value for value in self._selection_order if value in checked]
        ordered.extend(sorted(checked - set(ordered)))
        return ordered

    def selected_labels(self) -> list[str]:
        selected = set(self.selected_values())
        return [
            self.list.item(index).text()
            for index in range(self.list.count())
            if str(self.list.item(index).data(Qt.ItemDataRole.UserRole)) in selected
        ]

    def set_values(self, values: list[str]) -> None:
        normalized = [str(value) for value in values]
        self._selection_order = list(normalized)
        value_set = set(normalized)
        self.list.blockSignals(True)
        try:
            for index in range(self.list.count()):
                item = self.list.item(index)
                value = str(item.data(Qt.ItemDataRole.UserRole))
                item.setCheckState(
                    Qt.CheckState.Checked
                    if value in value_set
                    else Qt.CheckState.Unchecked
                )
        finally:
            self.list.blockSignals(False)

    def select_all(self) -> None:
        values = []
        self.list.blockSignals(True)
        try:
            for index in range(self.list.count()):
                item = self.list.item(index)
                if item.isHidden():
                    continue
                item.setCheckState(Qt.CheckState.Checked)
                values.append(str(item.data(Qt.ItemDataRole.UserRole)))
        finally:
            self.list.blockSignals(False)
        for value in values:
            if value not in self._selection_order:
                self._selection_order.append(value)

    def clear_selection(self) -> None:
        self.set_values([])


class TimeGridSelector(QWidget):
    def __init__(self, project: Project, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.project = project
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)

        helper = QLabel(
            "Ders yapılamayacak veya sabitlenecek hücreleri işaretleyin. "
            "Satır ders saatini, sütun günü gösterir."
        )
        helper.setWordWrap(True)
        helper.setObjectName("fieldHelp")
        layout.addWidget(helper)

        buttons = QHBoxLayout()
        select_all = QPushButton("Tüm çalışma zamanını seç")
        select_all.setObjectName("compactSecondary")
        select_all.clicked.connect(self.select_all)
        clear = QPushButton("Seçimi temizle")
        clear.setObjectName("compactSecondary")
        clear.clicked.connect(self.clear_selection)
        buttons.addWidget(select_all)
        buttons.addWidget(clear)
        buttons.addStretch()
        self.count_label = QLabel("0 hücre seçildi")
        buttons.addWidget(self.count_label)
        layout.addLayout(buttons)

        hours = sorted(project.lesson_hours, key=lambda item: item.number)
        self.table = QTableWidget(len(hours), len(project.days))
        self.table.setHorizontalHeaderLabels(
            [DAY_LABELS.get(day, day) for day in project.days]
        )
        self.table.setVerticalHeaderLabels(
            [
                f"{hour.number}. ders\n{hour.start_time}-{hour.end_time}"
                for hour in hours
            ]
        )
        self.table.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.Stretch)
        self.table.verticalHeader().setDefaultSectionSize(30)
        self.table.setSelectionMode(QAbstractItemView.SelectionMode.NoSelection)
        self.table.setMinimumHeight(min(330, 70 + len(hours) * 31))
        for row, hour in enumerate(hours):
            for column, day in enumerate(project.days):
                item = QTableWidgetItem("")
                item.setData(
                    Qt.ItemDataRole.UserRole,
                    {"d": day, "h": hour.id},
                )
                item.setFlags(
                    Qt.ItemFlag.ItemIsEnabled
                )
                item.setCheckState(Qt.CheckState.Unchecked)
                item.setTextAlignment(Qt.AlignmentFlag.AlignCenter)
                self.table.setItem(row, column, item)
        self.table.itemChanged.connect(self._item_changed)
        self.table.cellClicked.connect(self._toggle_cell)
        layout.addWidget(self.table)

    def _toggle_cell(self, row: int, column: int) -> None:
        item = self.table.item(row, column)
        if item is None:
            return
        item.setCheckState(
            Qt.CheckState.Unchecked
            if item.checkState() == Qt.CheckState.Checked
            else Qt.CheckState.Checked
        )

    def _item_changed(self, item: QTableWidgetItem) -> None:
        checked = item.checkState() == Qt.CheckState.Checked
        item.setText("✓" if checked else "")
        item.setBackground(
            QColor(COLORS["blue_soft"]) if checked else QColor(COLORS["surface"])
        )
        item.setForeground(
            QColor(COLORS["blue"]) if checked else QColor(COLORS["text"])
        )
        self.count_label.setText(f"{len(self.coordinates())} hücre seçildi")

    def coordinates(self) -> list[dict[str, str]]:
        result = []
        for row in range(self.table.rowCount()):
            for column in range(self.table.columnCount()):
                item = self.table.item(row, column)
                if item.checkState() == Qt.CheckState.Checked:
                    result.append(dict(item.data(Qt.ItemDataRole.UserRole)))
        return result

    def set_coordinates(self, coordinates: Any) -> None:
        selected = {
            (item["d"], item["h"]) for item in normalize_coordinates(coordinates)
        }
        self.table.blockSignals(True)
        try:
            for row in range(self.table.rowCount()):
                for column in range(self.table.columnCount()):
                    item = self.table.item(row, column)
                    data = item.data(Qt.ItemDataRole.UserRole)
                    checked = (str(data["d"]), str(data["h"])) in selected
                    item.setCheckState(
                        Qt.CheckState.Checked
                        if checked
                        else Qt.CheckState.Unchecked
                    )
                    item.setText("✓" if checked else "")
                    item.setBackground(
                        QColor(COLORS["blue_soft"])
                        if checked
                        else QColor(COLORS["surface"])
                    )
                    item.setForeground(
                        QColor(COLORS["blue"])
                        if checked
                        else QColor(COLORS["text"])
                    )
        finally:
            self.table.blockSignals(False)
        self.count_label.setText(f"{len(self.coordinates())} hücre seçildi")

    def select_all(self) -> None:
        coordinates = []
        for hour in self.project.lesson_hours:
            for day in self.project.days:
                coordinates.append({"d": day, "h": hour.id})
        self.set_coordinates(coordinates)

    def clear_selection(self) -> None:
        self.set_coordinates([])


class TimeRangeSelector(QWidget):
    def __init__(self, project: Project, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        layout = QHBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        self.start = StandardComboBox()
        self.end = StandardComboBox()
        for item in sorted(project.lesson_hours, key=lambda value: value.number):
            label = f"{item.number}. ders · {item.start_time}-{item.end_time}"
            self.start.addItem(label, item.id)
            self.end.addItem(label, item.id)
        if self.end.count():
            self.end.setCurrentIndex(self.end.count() - 1)
        layout.addWidget(QLabel("Başlangıç"))
        layout.addWidget(self.start, 1)
        layout.addWidget(QLabel("Bitiş"))
        layout.addWidget(self.end, 1)


class ConstraintEditorDialog(QDialog):
    def __init__(
        self,
        project: Project,
        value: Constraint | None = None,
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(parent)
        self.project = project
        self.original = value
        self._field_widgets: dict[str, QWidget | tuple[QComboBox, QComboBox]] = {}
        self._current_definition: RuleDefinition | None = None
        self._parameter_extras: dict[str, Any] = {}
        self._loading = True

        self.setWindowTitle("Kural Stüdyosu")
        self.setMinimumSize(900, 560)
        screen = QApplication.primaryScreen()
        available = screen.availableGeometry().size() if screen else QSize(1366, 768)
        # Başlık çubuğu için pay bırakılır; küçük ekranda form alanı kayar.
        self.resize(QSize(1180, 860).boundedTo(available - QSize(0, 40)))
        self.setWindowFlag(Qt.WindowType.WindowMaximizeButtonHint, True)
        self.setWindowFlag(Qt.WindowType.WindowMinimizeButtonHint, True)
        root = QVBoxLayout(self)
        root.setContentsMargins(22, 18, 22, 18)
        root.setSpacing(9)

        title_row = QHBoxLayout()
        title_text = QVBoxLayout()
        title_text.setSpacing(2)
        heading = QLabel("Kural Stüdyosu")
        heading.setObjectName("dialogTitle")
        title_text.addWidget(heading)
        subtitle = QLabel(
            "Kuralı seçin; gerekli alanlar otomatik olarak hazırlanır."
        )
        subtitle.setObjectName("dialogSubtitle")
        title_text.addWidget(subtitle)
        title_row.addLayout(title_text, 1)
        self.fullscreen_button = FullscreenToggleButton(self)
        title_row.addWidget(self.fullscreen_button, alignment=Qt.AlignmentFlag.AlignTop)
        root.addLayout(title_row)

        QShortcut(QKeySequence("F11"), self, self.fullscreen_button._toggle)

        settings_row = QHBoxLayout()
        settings_row.setSpacing(10)

        chooser = QGroupBox("1 · Kural türü")
        chooser_layout = QFormLayout(chooser)
        chooser_layout.setVerticalSpacing(8)
        self.category = StandardComboBox()
        self.category.addItems(RULE_CATEGORIES)
        self.category.currentTextChanged.connect(self._populate_rules)
        self.rule_type = StandardComboBox()
        self.rule_type.currentIndexChanged.connect(self._rule_changed)
        chooser_layout.addRow("Kategori", self.category)
        chooser_layout.addRow("Kural", self.rule_type)
        settings_row.addWidget(chooser, 1)

        general = QGroupBox("2 · Kural davranışı")
        general_form = QFormLayout(general)
        general_form.setVerticalSpacing(10)
        general_form.setHorizontalSpacing(12)
        self.name = QLineEdit()
        self.name.setPlaceholderText("Boş bırakırsanız kural adı otomatik kullanılır")
        self.level = StandardComboBox()
        self.level.setMinimumWidth(280)
        self.level.addItem("Zorunlu — ihlal edilemez", "hard")
        self.level.addItem("Tercih — puanla optimize edilir", "soft")
        self.level.currentIndexChanged.connect(self._level_changed)
        self.weight = QSpinBox()
        self.weight.setRange(1, 100)
        self.weight.setValue(10)
        self.enabled = QCheckBox("Kural etkin")
        self.enabled.setChecked(True)

        behavior_row = QHBoxLayout()
        behavior_row.setSpacing(10)
        behavior_row.addWidget(self.level, 2)
        behavior_row.addWidget(QLabel("Ağırlık"))
        behavior_row.addWidget(self.weight, 1)
        behavior_host = QWidget()
        behavior_host.setLayout(behavior_row)

        general_form.addRow("Kural adı", self.name)
        general_form.addRow("Davranış", behavior_host)
        general_form.addRow("", self.enabled)
        settings_row.addWidget(general, 1)
        root.addLayout(settings_row)

        self.rule_info = QLabel()
        self.rule_info.setWordWrap(True)
        self.rule_info.setObjectName("ruleInfo")
        root.addWidget(self.rule_info)

        self.tabs = QTabWidget()
        form_tab = QWidget()
        form_tab_layout = QVBoxLayout(form_tab)
        form_tab_layout.setContentsMargins(0, 0, 0, 0)
        self.scroll = QScrollArea()
        self.scroll.setFrameShape(QFrame.Shape.NoFrame)
        self.scroll.setWidgetResizable(True)
        self.scroll.setHorizontalScrollBarPolicy(
            Qt.ScrollBarPolicy.ScrollBarAlwaysOff
        )
        self.parameter_host = QWidget()
        self.parameter_host.setMinimumWidth(0)
        self.parameter_layout = QGridLayout(self.parameter_host)
        self.parameter_layout.setHorizontalSpacing(10)
        self.parameter_layout.setVerticalSpacing(8)
        self.parameter_layout.setAlignment(Qt.AlignmentFlag.AlignTop)
        self.scroll.setWidget(self.parameter_host)
        form_tab_layout.addWidget(self.scroll)
        self.tabs.addTab(form_tab, "3 · Kural ayarları")

        advanced_tab = QWidget()
        advanced_layout = QVBoxLayout(advanced_tab)
        advanced_help = QLabel(
            "Bu alan teknik kullanım içindir. Normal kullanımda üstteki form yeterlidir."
        )
        advanced_help.setWordWrap(True)
        advanced_help.setObjectName("fieldHelp")
        advanced_layout.addWidget(advanced_help)
        self.advanced_json = QTextEdit()
        self.advanced_json.setPlaceholderText('{"teacher_list": [], "coordinates": []}')
        advanced_layout.addWidget(self.advanced_json)
        advanced_buttons = QHBoxLayout()
        form_to_json = QPushButton("Formdan JSON üret")
        form_to_json.setObjectName("secondaryButton")
        form_to_json.clicked.connect(self._sync_json_from_form)
        json_to_form = QPushButton("JSON'u forma uygula")
        json_to_form.setObjectName("secondaryButton")
        json_to_form.clicked.connect(self._apply_json_to_form)
        advanced_buttons.addWidget(form_to_json)
        advanced_buttons.addWidget(json_to_form)
        advanced_buttons.addStretch()
        advanced_layout.addLayout(advanced_buttons)
        self.tabs.addTab(advanced_tab, "Gelişmiş JSON")
        root.addWidget(self.tabs, 1)

        buttons = QDialogButtonBox(
            QDialogButtonBox.StandardButton.Save
            | QDialogButtonBox.StandardButton.Cancel
        )
        buttons.button(QDialogButtonBox.StandardButton.Save).setText("Kuralı Kaydet")
        buttons.button(QDialogButtonBox.StandardButton.Cancel).setText("İptal")
        buttons.button(QDialogButtonBox.StandardButton.Cancel).setObjectName(
            "secondaryButton"
        )
        buttons.accepted.connect(self.accept)
        buttons.rejected.connect(self.reject)
        root.addWidget(buttons)

        initial_definition = RULE_BY_KEY.get(
            value.constraint_type if value else "global_forbidden_times"
        ) or RULE_CATALOG[0]
        self.category.setCurrentText(initial_definition.category)
        self._populate_rules(initial_definition.category)
        rule_index = self.rule_type.findData(initial_definition.key)
        self.rule_type.setCurrentIndex(max(0, rule_index))
        self._rule_changed()

        if value:
            self.name.setText(value.name)
            self.level.setCurrentIndex(1 if value.level == "soft" else 0)
            self.weight.setValue(value.weight)
            self.enabled.setChecked(value.enabled)
            self._populate_parameters(value.parameters or {})
        self._sync_json_from_form()
        self._level_changed()
        self._loading = False
        self.fullscreen_button.sync_state()

    def changeEvent(self, event) -> None:
        super().changeEvent(event)
        if (
            hasattr(self, "fullscreen_button")
            and event.type() == QEvent.Type.WindowStateChange
        ):
            self.fullscreen_button.sync_state()

    def _populate_rules(self, category: str) -> None:
        current_key = self.rule_type.currentData()
        self.rule_type.blockSignals(True)
        self.rule_type.clear()
        for definition in RULE_CATALOG:
            if definition.category == category:
                self.rule_type.addItem(definition.label, definition.key)
        index = self.rule_type.findData(current_key)
        self.rule_type.setCurrentIndex(index if index >= 0 else 0)
        self.rule_type.blockSignals(False)
        self._rule_changed()

    def _rule_changed(self) -> None:
        key = self.rule_type.currentData()
        definition = RULE_BY_KEY.get(str(key))
        if definition is None:
            return
        previous_key = self._current_definition.key if self._current_definition else None
        self._current_definition = definition
        self.rule_info.setText(
            f"<b>{html.escape(definition.label)}</b> — "
            f"{html.escape(definition.description)}"
        )
        self._render_fields()
        if not self._loading and previous_key != definition.key:
            self.name.clear()
            self._parameter_extras = {}
            self.advanced_json.setPlainText("{}")
            self.level.setCurrentIndex(
                1 if definition.recommended_level == "soft" else 0
            )
            self._level_changed()

    def _render_fields(self) -> None:
        while self.parameter_layout.count():
            item = self.parameter_layout.takeAt(0)
            widget = item.widget()
            if widget is not None:
                widget.setParent(None)
                widget.deleteLater()
        for row in range(20):
            self.parameter_layout.setRowStretch(row, 0)
        self._field_widgets = {}
        definition = self._current_definition
        if definition is None:
            return

        if not definition.inputs:
            empty = QLabel("Bu kural için ek parametre gerekmiyor.")
            empty.setObjectName("emptyRuleState")
            self.parameter_layout.addWidget(empty, 0, 0, 1, 2)
            return

        compact_inputs = [
            input_key for input_key in definition.inputs if input_key != "coordinates"
        ]
        coordinate_pair = (
            "coordinates" in definition.inputs and len(definition.inputs) == 2
        )
        row = 0
        column = 0
        for input_key in definition.inputs:
            card = QGroupBox(self._field_title(input_key, definition))
            card.setMinimumWidth(0)
            card.setSizePolicy(
                QSizePolicy.Policy.Ignored,
                QSizePolicy.Policy.Preferred,
            )
            card_layout = QVBoxLayout(card)
            card_layout.setContentsMargins(10, 12, 10, 10)
            widget = self._create_field(input_key, definition)
            widget.setMinimumWidth(0)
            widget.setSizePolicy(
                QSizePolicy.Policy.Ignored,
                QSizePolicy.Policy.Preferred,
            )
            card_layout.addWidget(widget)
            if coordinate_pair:
                card.setMaximumHeight(365)
                target_column = 1 if input_key == "coordinates" else 0
                self.parameter_layout.addWidget(card, 0, target_column)
                self._field_widgets[input_key] = widget
                continue
            full_width = input_key == "coordinates" or len(compact_inputs) == 1
            if full_width:
                if column:
                    row += 1
                    column = 0
                self.parameter_layout.addWidget(card, row, 0, 1, 2)
                row += 1
            else:
                self.parameter_layout.addWidget(card, row, column)
                column += 1
                if column == 2:
                    row += 1
                    column = 0
            self._field_widgets[input_key] = widget
        if coordinate_pair:
            self.parameter_layout.setColumnStretch(0, 1)
            self.parameter_layout.setColumnStretch(1, 2)
            self.parameter_layout.setRowStretch(1, 1)
            return
        if column:
            row += 1
        self.parameter_layout.setColumnStretch(0, 1)
        self.parameter_layout.setColumnStretch(1, 1)
        self.parameter_layout.setRowStretch(row, 1)

    def _create_field(self, key: str, definition: RuleDefinition) -> QWidget:
        if key == "teacher_list":
            return EntityChecklist(
                [(item.id, f"{item.code + ' · ' if item.code else ''}{item.name}") for item in self.project.teachers],
                placeholder="Öğretmen ara…",
            )
        if key == "class_list":
            return EntityChecklist(
                [(item.id, f"{item.name} · {item.grade_level}") for item in self.project.branches],
                placeholder="Şube ara…",
            )
        if key == "lesson_list":
            branches = {item.id: item.name for item in self.project.branches}
            return EntityChecklist(
                [
                    (
                        item.id,
                        f"{branches.get(item.branch_id, '—')} · "
                        f"{item.code + ' · ' if item.code else ''}{item.name}",
                    )
                    for item in self.project.lessons
                ],
                placeholder="Ders veya şube ara…",
            )
        if key == "room_list":
            return EntityChecklist(
                [
                    (
                        item.id,
                        f"{item.name} · {room_type_label(item.room_type)} · "
                        f"kapasite {item.capacity or '—'}",
                    )
                    for item in self.project.rooms
                ],
                placeholder="Oda ara…",
            )
        if key == "coordinates":
            return TimeGridSelector(self.project)
        if key == "hour_list":
            return EntityChecklist(
                [
                    (
                        item.id,
                        f"{item.number}. ders · {item.start_time}-{item.end_time}",
                    )
                    for item in sorted(self.project.lesson_hours, key=lambda value: value.number)
                ],
                placeholder="Ders saati ara…",
            )
        if key == "hour":
            combo = StandardComboBox()
            for item in sorted(self.project.lesson_hours, key=lambda value: value.number):
                combo.addItem(
                    f"{item.number}. ders · {item.start_time}-{item.end_time}",
                    item.id,
                )
            return combo
        if key == "time_range":
            return TimeRangeSelector(self.project)
        if key == "number":
            spin = QSpinBox()
            spin.setRange(definition.number_min, definition.number_max)
            spin.setValue(max(definition.number_min, min(1, definition.number_max)))
            return spin
        return QLabel(f"Desteklenmeyen alan: {key}")

    @staticmethod
    def _field_title(key: str, definition: RuleDefinition) -> str:
        return {
            "teacher_list": "Öğretmenler",
            "class_list": "Sınıflar / Şubeler",
            "lesson_list": "Dersler / Oturumlar",
            "room_list": "İzin verilen odalar",
            "coordinates": "Gün ve ders saati seçimi",
            "hour_list": "Tercih edilen ders saatleri",
            "hour": "Başlangıç saati",
            "time_range": "Ders saati aralığı",
            "number": definition.number_label,
        }.get(key, key)

    def _level_changed(self) -> None:
        is_soft = self.level.currentData() == "soft"
        self.weight.setEnabled(is_soft)
        self.weight.setToolTip(
            "Tercih kurallarında yüksek değer, motorun bu kurala daha fazla önem vermesini sağlar."
            if is_soft
            else "Zorunlu kurallarda ağırlık kullanılmaz."
        )

    def _collect_parameters(self) -> dict[str, Any]:
        definition = self._current_definition
        if definition is None:
            return {}
        params: dict[str, Any] = dict(self._parameter_extras)
        hours = sorted(self.project.lesson_hours, key=lambda item: item.number)
        hour_by_id = {item.id: item for item in hours}

        for key, widget in self._field_widgets.items():
            if isinstance(widget, EntityChecklist):
                values = widget.selected_values()
                params[key] = values
                params[f"{key}_display"] = ", ".join(widget.selected_labels())
            elif isinstance(widget, TimeGridSelector):
                coordinates = widget.coordinates()
                params["coordinates"] = coordinates
                params["day_list"] = list(dict.fromkeys(item["d"] for item in coordinates))
                params["hour_list"] = list(dict.fromkeys(item["h"] for item in coordinates))
                params["day_list_display"] = ", ".join(
                    DAY_LABELS.get(day, day) for day in params["day_list"]
                )
                params["hour_list_display"] = ", ".join(
                    f"{hour_by_id[hour_id].number}. ders"
                    for hour_id in params["hour_list"]
                    if hour_id in hour_by_id
                )
            elif key == "hour" and isinstance(widget, QComboBox):
                hour_id = str(widget.currentData() or "")
                hour = hour_by_id.get(hour_id)
                if hour:
                    params["hour"] = hour.number
                    params["hour_id"] = hour.id
                    params["hour_list"] = [hour.id]
                    params["hour_display"] = widget.currentText()
            elif key == "time_range" and isinstance(widget, TimeRangeSelector):
                start_id = str(widget.start.currentData() or "")
                end_id = str(widget.end.currentData() or "")
                params["start_hour"] = start_id
                params["end_hour"] = end_id
                params["start_hour_display"] = widget.start.currentText()
                params["end_hour_display"] = widget.end.currentText()
                indexes = {item.id: index for index, item in enumerate(hours)}
                if start_id in indexes and end_id in indexes:
                    left, right = sorted((indexes[start_id], indexes[end_id]))
                    params["hour_list"] = [item.id for item in hours[left : right + 1]]
                    params["hour_list_display"] = ", ".join(
                        f"{item.number}. ders" for item in hours[left : right + 1]
                    )
            elif key == "number" and isinstance(widget, QSpinBox):
                params["number"] = widget.value()

        return params

    def _populate_parameters(self, params: dict[str, Any]) -> None:
        self._parameter_extras = dict(params)
        for key, widget in self._field_widgets.items():
            if isinstance(widget, EntityChecklist):
                values = params.get(key) or []
                if key == "hour_list" and not values and params.get("hour_id"):
                    values = [params["hour_id"]]
                widget.set_values([str(value) for value in values])
            elif isinstance(widget, TimeGridSelector):
                coordinates = params.get("coordinates")
                if not coordinates:
                    days = params.get("day_list") or ([params["day"]] if params.get("day") else [])
                    hours = params.get("hour_list") or []
                    coordinates = [
                        {"d": day, "h": hour}
                        for day in days
                        for hour in hours
                    ]
                widget.set_coordinates(coordinates)
            elif key == "hour" and isinstance(widget, QComboBox):
                hour_id = str(params.get("hour_id") or "")
                if not hour_id and params.get("hour") is not None:
                    number = str(params["hour"])
                    hour = next(
                        (
                            item
                            for item in self.project.lesson_hours
                            if str(item.number) == number or item.id == number
                        ),
                        None,
                    )
                    hour_id = hour.id if hour else ""
                index = widget.findData(hour_id)
                if index >= 0:
                    widget.setCurrentIndex(index)
            elif key == "time_range" and isinstance(widget, TimeRangeSelector):
                start_index = widget.start.findData(str(params.get("start_hour") or ""))
                end_index = widget.end.findData(str(params.get("end_hour") or ""))
                if start_index >= 0:
                    widget.start.setCurrentIndex(start_index)
                if end_index >= 0:
                    widget.end.setCurrentIndex(end_index)
            elif key == "number" and isinstance(widget, QSpinBox):
                try:
                    widget.setValue(int(params.get("number", widget.value())))
                except (TypeError, ValueError):
                    pass

    def _validate_form(self, params: dict[str, Any]) -> str | None:
        definition = self._current_definition
        if definition is None:
            return "Kural türü seçilmelidir."
        for key in definition.inputs:
            if key in {"teacher_list", "class_list", "lesson_list", "room_list", "hour_list"}:
                if not params.get(key):
                    return f"{self._field_title(key, definition)} alanında en az bir seçim yapın."
            elif key == "coordinates" and not params.get("coordinates"):
                return "Gün ve ders saati matrisinden en az bir hücre seçin."
            elif key == "hour" and not params.get("hour_list"):
                return "Bir ders saati seçin."
            elif key == "time_range":
                hour_ids = params.get("hour_list") or []
                if not hour_ids:
                    return "Geçerli bir ders saati aralığı seçin."
            elif key == "number" and params.get("number") is None:
                return f"{definition.number_label} alanını doldurun."

        lessons = params.get("lesson_list") or []
        if len(lessons) < definition.minimum_lessons:
            return f"Bu kural için en az {definition.minimum_lessons} ders seçilmelidir."
        if definition.maximum_lessons is not None and len(lessons) > definition.maximum_lessons:
            return f"Bu kural için en fazla {definition.maximum_lessons} ders seçilebilir."
        return None

    def _sync_json_from_form(self) -> None:
        self.advanced_json.setPlainText(
            json.dumps(self._collect_parameters(), ensure_ascii=False, indent=2)
        )

    def _apply_json_to_form(self) -> None:
        try:
            params = json.loads(self.advanced_json.toPlainText() or "{}")
        except json.JSONDecodeError as exc:
            QMessageBox.warning(self, "JSON hatası", str(exc))
            return
        if not isinstance(params, dict):
            QMessageBox.warning(self, "JSON hatası", "Parametreler bir JSON nesnesi olmalıdır.")
            return
        self._parameter_extras = dict(params)
        self._populate_parameters(params)
        QMessageBox.information(self, "Uygulandı", "JSON değerleri forma uygulandı.")

    def accept(self) -> None:
        params = self._collect_parameters()
        error = self._validate_form(params)
        if error:
            QMessageBox.warning(self, "Eksik veya geçersiz kural", error)
            self.tabs.setCurrentIndex(0)
            return
        self._final_parameters = params
        super().accept()

    def value(self) -> Constraint:
        definition = self._current_definition or RULE_CATALOG[0]
        return Constraint(
            id=self.original.id if self.original else Constraint().id,
            name=self.name.text().strip() or definition.label,
            constraint_type=definition.key,
            level=str(self.level.currentData()),
            weight=self.weight.value(),
            enabled=self.enabled.isChecked(),
            parameters=getattr(self, "_final_parameters", self._collect_parameters()),
        )
