from __future__ import annotations

from pathlib import Path

from PySide6.QtCore import Qt
from PySide6.QtGui import QColor, QKeySequence, QShortcut
from PySide6.QtWidgets import (
    QApplication,
    QAbstractItemView,
    QDialog,
    QDialogButtonBox,
    QFileDialog,
    QHBoxLayout,
    QHeaderView,
    QLabel,
    QMessageBox,
    QPushButton,
    QStyledItemDelegate,
    QTableWidget,
    QTableWidgetItem,
    QVBoxLayout,
    QWidget,
)

from timetable.domain.bulk_import import (
    BULK_EXAMPLES,
    BULK_FIELD_HINTS,
    BULK_HEADERS,
    BULK_INITIAL_ROWS,
    BulkImportError,
    bulk_row_count_label,
    filter_empty_rows,
    parse_bulk_table_rows,
    suggest_bulk_row,
)
from timetable.domain.models import Project
from timetable.i18n import tr
from timetable.ui.formatters import ROOM_TYPE_LABELS
from timetable.ui.theme import COLORS
from timetable.ui.widgets import StandardComboBox


ENTITY_KEYS = {
    "teacher": "entity.teacher",
    "branch": "entity.branch",
    "room": "entity.room",
    "hour": "entity.hour",
    "lesson": "entity.lesson",
}


def _entity_label(entity_type: str) -> str:
    return tr(ENTITY_KEYS[entity_type])


def _entity_help(entity_type: str) -> str:
    return tr(f"bulk.help.{entity_type}")


class ComboCellDelegate(QStyledItemDelegate):
    def __init__(self, options: list[tuple[str, str]], parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._options = options

    def createEditor(self, parent: QWidget, option, index):  # noqa: ANN001
        del option, index
        combo = StandardComboBox(parent)
        combo.setEditable(True)
        for label, value in self._options:
            combo.addItem(label, value)
        return combo

    def setEditorData(self, editor, index) -> None:  # noqa: ANN001
        value = str(index.data(Qt.ItemDataRole.EditRole) or "")
        combo = editor
        text_index = combo.findText(value)
        if text_index >= 0:
            combo.setCurrentIndex(text_index)
        else:
            combo.setEditText(value)

    def setModelData(self, editor, model, index) -> None:  # noqa: ANN001
        model.setData(index, editor.currentText().strip(), Qt.ItemDataRole.EditRole)


class BulkImportDialog(QDialog):
    def __init__(self, project: Project, entity_type: str, parent=None) -> None:
        super().__init__(parent)
        self.project = project
        self.entity_type = entity_type
        self._items: list = []
        self._headers = list(BULK_HEADERS[entity_type])
        self._hints = list(BULK_FIELD_HINTS[entity_type])

        label = _entity_label(entity_type)
        self.setWindowTitle(tr("bulk.title", entity=label))
        self.resize(1040, 680)
        self.setMinimumSize(820, 560)

        root = QVBoxLayout(self)
        root.setContentsMargins(24, 22, 24, 20)
        root.setSpacing(12)

        self._title_label = QLabel(tr("bulk.title", entity=label))
        self._title_label.setObjectName("dialogTitle")
        root.addWidget(self._title_label)
        self._subtitle_label = QLabel(tr("bulk.subtitle"))
        self._subtitle_label.setObjectName("dialogSubtitle")
        self._subtitle_label.setWordWrap(True)
        root.addWidget(self._subtitle_label)

        self._help_label = QLabel(_entity_help(entity_type))
        self._help_label.setObjectName("infoBanner")
        self._help_label.setWordWrap(True)
        root.addWidget(self._help_label)

        toolbar = QHBoxLayout()
        toolbar.setSpacing(8)
        self._add_row_btn = QPushButton(tr("bulk.btn.add_row"))
        self._add_row_btn.clicked.connect(lambda: self._add_row(focus=True))
        self._duplicate_row_btn = QPushButton(tr("bulk.btn.duplicate_row"))
        self._duplicate_row_btn.setObjectName("secondaryButton")
        self._duplicate_row_btn.clicked.connect(self._duplicate_selected_rows)
        self._remove_row_btn = QPushButton(tr("bulk.btn.remove_row"))
        self._remove_row_btn.setObjectName("secondaryButton")
        self._remove_row_btn.clicked.connect(self._remove_selected_rows)
        self._example_row_btn = QPushButton(tr("bulk.btn.example_row"))
        self._example_row_btn.setObjectName("ghostButton")
        self._example_row_btn.clicked.connect(self._insert_example_row)
        self._paste_button = QPushButton(tr("bulk.btn.paste"))
        self._paste_button.setObjectName("secondaryButton")
        self._paste_button.clicked.connect(self._paste_clipboard)
        self._file_button = QPushButton(tr("bulk.btn.csv"))
        self._file_button.setObjectName("secondaryButton")
        self._file_button.clicked.connect(self._load_file)
        self._clear_button = QPushButton(tr("bulk.btn.clear"))
        self._clear_button.setObjectName("ghostButton")
        self._clear_button.clicked.connect(self._clear_table)
        toolbar.addWidget(self._add_row_btn)
        toolbar.addWidget(self._duplicate_row_btn)
        toolbar.addWidget(self._remove_row_btn)
        toolbar.addWidget(self._example_row_btn)
        toolbar.addStretch()
        toolbar.addWidget(self._paste_button)
        toolbar.addWidget(self._file_button)
        toolbar.addWidget(self._clear_button)
        root.addLayout(toolbar)

        self.table = QTableWidget(0, len(self._headers))
        self.table.setObjectName("bulkGrid")
        self.table.setHorizontalHeaderLabels(self._headers)
        self.table.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.Stretch)
        self.table.horizontalHeader().setMinimumSectionSize(90)
        self.table.verticalHeader().setVisible(True)
        self.table.verticalHeader().setDefaultSectionSize(34)
        self.table.setAlternatingRowColors(True)
        self.table.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
        self.table.setSelectionMode(QAbstractItemView.SelectionMode.ExtendedSelection)
        self.table.setEditTriggers(QAbstractItemView.EditTrigger.AllEditTriggers)
        self.table.itemChanged.connect(self._on_item_changed)
        self.table.cellDoubleClicked.connect(self._prepare_cell_edit)
        self.table.currentCellChanged.connect(
            lambda row, col, _prev_row, _prev_col: self._prepare_cell_edit(row, col)
        )
        self._apply_column_delegates()
        root.addWidget(self.table, 1)

        status_row = QHBoxLayout()
        self.status_label = QLabel(tr("bulk.status_empty"))
        self.status_label.setObjectName("cardSubtitle")
        status_row.addWidget(self.status_label)
        status_row.addStretch()
        duplicate_label = QLabel(tr("bulk.duplicate_label"))
        status_row.addWidget(duplicate_label)
        self.duplicate_mode = StandardComboBox()
        self.duplicate_mode.addItem(tr("bulk.duplicate_update"), True)
        self.duplicate_mode.addItem(tr("bulk.duplicate_skip"), False)
        status_row.addWidget(self.duplicate_mode)
        root.addLayout(status_row)

        buttons = QDialogButtonBox(
            QDialogButtonBox.StandardButton.Save
            | QDialogButtonBox.StandardButton.Cancel
        )
        buttons.button(QDialogButtonBox.StandardButton.Save).setText(tr("bulk.apply"))
        buttons.button(QDialogButtonBox.StandardButton.Cancel).setText(tr("action.cancel"))
        buttons.button(QDialogButtonBox.StandardButton.Cancel).setObjectName(
            "secondaryButton"
        )
        buttons.accepted.connect(self.accept)
        buttons.rejected.connect(self.reject)
        root.addWidget(buttons)

        QShortcut(QKeySequence("Ctrl+Return"), self, self.accept)
        QShortcut(QKeySequence("Ctrl+V"), self.table, self._paste_clipboard)
        QShortcut(QKeySequence("Insert"), self, lambda: self._add_row(focus=True))
        QShortcut(QKeySequence("Delete"), self.table, self._remove_selected_rows)

        self._seed_rows()
        self._refresh_status()

    def _apply_column_delegates(self) -> None:
        room_options = [(label, code) for code, label in ROOM_TYPE_LABELS.items()]
        if self.entity_type == "room":
            self.table.setItemDelegateForColumn(1, ComboCellDelegate(room_options, self.table))
        elif self.entity_type == "lesson":
            self.table.setItemDelegateForColumn(6, ComboCellDelegate(room_options, self.table))
            if self.project.branches:
                branch_options = [(item.name, item.name) for item in self.project.branches]
                self.table.setItemDelegateForColumn(
                    2, ComboCellDelegate(branch_options, self.table)
                )

    def _seed_rows(self) -> None:
        count = BULK_INITIAL_ROWS[self.entity_type]
        for index in range(count):
            self._add_row(values=suggest_bulk_row(self.entity_type, self.project, index=index))

    def _make_item(self, value: str = "", *, placeholder: str = "") -> QTableWidgetItem:
        item = QTableWidgetItem(value)
        item.setTextAlignment(Qt.AlignmentFlag.AlignVCenter | Qt.AlignmentFlag.AlignLeft)
        if placeholder and not value:
            item.setData(Qt.ItemDataRole.UserRole, placeholder)
            item.setForeground(QColor(COLORS["text_soft"]))
            item.setText(placeholder)
        return item

    def _add_row(
        self,
        *,
        values: list[str] | None = None,
        focus: bool = False,
        row_index: int | None = None,
    ) -> int:
        if row_index is None:
            row_index = self.table.rowCount()
        self.table.blockSignals(True)
        self.table.insertRow(row_index)
        row_values = values or suggest_bulk_row(
            self.entity_type,
            self.project,
            index=row_index,
        )
        for column in range(len(self._headers)):
            value = row_values[column] if column < len(row_values) else ""
            hint = self._hints[column] if column < len(self._hints) else ""
            item = self._make_item(value, placeholder=hint if not value else "")
            if value:
                item.setText(value)
                item.setForeground(QColor(COLORS["text"]))
            self.table.setItem(row_index, column, item)
        self.table.blockSignals(False)
        if focus:
            self.table.setCurrentCell(row_index, 0)
            self.table.editItem(self.table.item(row_index, 0))
        self._refresh_status()
        return row_index

    def _cell_value(self, row: int, column: int) -> str:
        item = self.table.item(row, column)
        if item is None:
            return ""
        text = item.text().strip()
        placeholder = str(item.data(Qt.ItemDataRole.UserRole) or "")
        if text == placeholder:
            return ""
        return text

    def _row_values(self, row: int) -> list[str]:
        return [self._cell_value(row, column) for column in range(len(self._headers))]

    def _collect_rows(self) -> list[list[str]]:
        return [self._row_values(row) for row in range(self.table.rowCount())]

    def _prepare_cell_edit(self, row: int, column: int) -> None:
        if row < 0 or column < 0:
            return
        item = self.table.item(row, column)
        if item is None:
            return
        placeholder = str(item.data(Qt.ItemDataRole.UserRole) or "")
        if placeholder and item.text() == placeholder:
            self.table.blockSignals(True)
            item.setText("")
            item.setForeground(QColor(COLORS["text"]))
            self.table.blockSignals(False)

    def _on_item_changed(self, item: QTableWidgetItem) -> None:
        placeholder = str(item.data(Qt.ItemDataRole.UserRole) or "")
        if placeholder and item.text().strip() and item.text() != placeholder:
            item.setForeground(QColor(COLORS["text"]))
        self._clear_row_errors()
        self._refresh_status()

    def _clear_row_errors(self) -> None:
        for row in range(self.table.rowCount()):
            for column in range(self.table.columnCount()):
                cell = self.table.item(row, column)
                if cell is not None:
                    cell.setBackground(QColor(COLORS["surface"]))

    def _mark_error_rows(self, message: str) -> None:
        row_index = None
        for token in message.replace(":", " ").split():
            cleaned = token.rstrip(".")
            if cleaned.isdigit():
                row_index = int(cleaned) - 2
                break
        if row_index is None or row_index < 0 or row_index >= self.table.rowCount():
            return
        for column in range(self.table.columnCount()):
            cell = self.table.item(row_index, column)
            if cell is not None:
                cell.setBackground(QColor(COLORS["danger_soft"]))

    def _refresh_status(self) -> None:
        filled = len(filter_empty_rows(self._collect_rows()))
        self.status_label.setText(
            f"{self.table.rowCount()} satır · "
            f"{bulk_row_count_label(self.entity_type, filled)} dolu"
        )

    def _remove_selected_rows(self) -> None:
        rows = sorted({index.row() for index in self.table.selectedIndexes()}, reverse=True)
        if not rows:
            return
        if self.table.rowCount() - len(rows) < 1:
            QMessageBox.information(
                self,
                tr("bulk.row_required_title"),
                tr("bulk.row_required"),
            )
            return
        self.table.blockSignals(True)
        for row in rows:
            self.table.removeRow(row)
        self.table.blockSignals(False)
        self._refresh_status()

    def _duplicate_selected_rows(self) -> None:
        rows = sorted({index.row() for index in self.table.selectedIndexes()})
        if not rows:
            self._add_row(focus=True)
            return
        offset = 0
        for row in rows:
            self._add_row(values=self._row_values(row), row_index=row + 1 + offset)
            offset += 1
        self._refresh_status()

    def _insert_example_row(self) -> None:
        self._add_row(values=list(BULK_EXAMPLES[self.entity_type]), focus=True)

    def _clear_table(self) -> None:
        answer = QMessageBox.question(
            self,
            tr("bulk.clear_confirm_title"),
            tr("bulk.clear_confirm"),
        )
        if answer != QMessageBox.StandardButton.Yes:
            return
        self.table.setRowCount(0)
        self._seed_rows()

    def _import_parsed_rows(
        self,
        parsed_rows: list[tuple[int, list[str]]],
        *,
        start_row: int | None = None,
        start_col: int = 0,
    ) -> None:
        if not parsed_rows:
            return
        if start_row is None or start_row < 0:
            start_row = self.table.rowCount()
        self.table.blockSignals(True)
        for offset, (_, values) in enumerate(parsed_rows):
            row_index = start_row + offset
            if row_index >= self.table.rowCount():
                self._add_row()
            for column, value in enumerate(values):
                target_col = start_col + column
                if target_col >= len(self._headers):
                    break
                item = self.table.item(row_index, target_col)
                if item is None:
                    item = self._make_item()
                    self.table.setItem(row_index, target_col, item)
                item.setText(value)
                item.setForeground(QColor(COLORS["text"]))
                item.setData(Qt.ItemDataRole.UserRole, "")
        self.table.blockSignals(False)
        self._refresh_status()

    def _paste_clipboard(self) -> None:
        text = QApplication.clipboard().text().strip()
        if not text:
            return
        from timetable.domain.bulk_import import _detect_delimiter, _read_rows

        try:
            parsed_rows = _read_rows(text, self.entity_type)
        except BulkImportError:
            import csv
            from io import StringIO

            delimiter = _detect_delimiter(text)
            reader = csv.reader(StringIO(text.lstrip("\ufeff")), delimiter=delimiter)
            parsed_rows = [
                (line_number, [cell.strip() for cell in row])
                for line_number, row in enumerate(reader, start=1)
                if any(cell.strip() for cell in row)
            ]
        start_row = self.table.currentRow()
        start_col = max(0, self.table.currentColumn())
        self._import_parsed_rows(parsed_rows, start_row=start_row, start_col=start_col)

    def _load_file(self) -> None:
        path, _ = QFileDialog.getOpenFileName(
            self,
            "Toplu Veri Dosyası Aç",
            "",
            "Tablo Dosyaları (*.csv *.tsv *.txt);;Tüm Dosyalar (*)",
        )
        if not path:
            return
        try:
            raw = Path(path).read_bytes()
            for encoding in ("utf-8-sig", "cp1254", "latin-1"):
                try:
                    text = raw.decode(encoding)
                    break
                except UnicodeDecodeError:
                    continue
            else:
                raise UnicodeDecodeError("utf-8", raw, 0, 1, "Kodlama çözülemedi")
            self.table.setRowCount(0)
            from timetable.domain.bulk_import import _read_rows

            parsed_rows = _read_rows(text, self.entity_type)
            self._import_parsed_rows(parsed_rows, start_row=0, start_col=0)
            if self.table.rowCount() == 0:
                self._seed_rows()
        except Exception as exc:
            QMessageBox.critical(self, tr("bulk.file_error_title"), str(exc))

    def _validate(self) -> bool:
        self._clear_row_errors()
        rows = self._collect_rows()
        try:
            items = parse_bulk_table_rows(self.entity_type, rows, self.project)
        except BulkImportError as exc:
            self._items = []
            self._mark_error_rows(str(exc))
            self.status_label.setText(tr("bulk.validation_failed_status"))
            QMessageBox.warning(self, tr("bulk.validation_error_title"), str(exc))
            return False

        self._items = items
        self.status_label.setText(tr("bulk.validated", count=len(items)))
        return True

    def accept(self) -> None:
        if not self._validate():
            return
        super().accept()

    def items(self):
        return list(self._items)

    def update_existing(self) -> bool:
        return bool(self.duplicate_mode.currentData())
