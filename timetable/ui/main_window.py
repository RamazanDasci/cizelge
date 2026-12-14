from __future__ import annotations

import copy
import html
import sys
from pathlib import Path

from PySide6.QtCore import QSettings, QSize, QThread, Qt, QTimer, Slot
from PySide6.QtGui import QAction, QColor, QKeySequence
from PySide6.QtWidgets import (
    QAbstractItemView,
    QApplication,
    QComboBox,
    QDialog,
    QFileDialog,
    QFormLayout,
    QHBoxLayout,
    QHeaderView,
    QLabel,
    QLineEdit,
    QListWidget,
    QMainWindow,
    QMessageBox,
    QPushButton,
    QScrollArea,
    QSizePolicy,
    QSplitter,
    QStackedWidget,
    QStatusBar,
    QTableWidget,
    QTableWidgetItem,
    QTabWidget,
    QTextEdit,
    QToolBar,
    QVBoxLayout,
    QWidget,
)

from timetable.domain.bulk_import import merge_bulk_entities
from timetable.domain.export import export_program
from timetable.domain.academic_year import normalize_academic_year, validate_academic_year
from timetable.i18n import (
    NATIVE_LABELS,
    PROJECT_LOCALE_CODES,
    add_language_listener,
    current_language,
    set_language,
    tr,
)
from timetable.domain.models import Constraint, Project, ScheduleResult
from timetable.domain.rules import RULE_BY_KEY, RULE_CATEGORIES, constraint_summary
from timetable.storage.project_repository import ProjectRepository
from timetable.ui.branding import app_icon, make_logo_label
from timetable.ui.constraint_editor import ConstraintEditorDialog
from timetable.ui.bulk_import_dialog import BulkImportDialog
from timetable.ui.editors import (
    BranchEditorDialog,
    LessonEditorDialog,
    LessonHourEditorDialog,
    RoomEditorDialog,
    TeacherEditorDialog,
)
from timetable.ui.formatters import day_label, refresh_room_type_labels, room_type_label, schedule_status_label
from timetable.ui.local_project_dialog import LocalProjectDialog
from timetable.ui.widgets import StandardComboBox, WeeklyHoursDelegate
from timetable.ui.theme import COLORS, apply_application_theme
from timetable.ui.welcome_view import WelcomeView
from timetable.ui.schedule_grid_table import ScheduleGridTable
from timetable.solver.engine import SolverSettings
from timetable.ui.worker import SolverWorker


DAY_LABELS = {day: day_label(day) for day in (
    "monday", "tuesday", "wednesday", "thursday", "friday", "saturday", "sunday"
)}

LESSON_WEEKLY_HOURS_COLUMN = 4
TIME_LIMITS = (30, 60, 300, 900)
# 0: işlemciye göre; 2: belleği az bilgisayarlar için
PERFORMANCE_MODES = (("perf.auto", 0), ("perf.light", 2))
NAV_ITEM_KEYS = (
    "nav.overview",
    "nav.data",
    "nav.constraints",
    "nav.result",
)
STAT_CAPTION_KEYS = {
    "lessons": "overview.stat.lessons",
    "teachers": "overview.stat.teachers",
    "branches": "overview.stat.branches",
    "rooms": "overview.stat.rooms",
    "constraints": "overview.stat.constraints",
}
SOURCE_TAB_KEYS = (
    "data.tab.lessons",
    "data.tab.teachers",
    "data.tab.branches",
    "data.tab.hours",
    "data.tab.rooms",
)


class MainWindow(QMainWindow):
    def __init__(self) -> None:
        super().__init__()
        self.project = Project()
        self.project_path: Path | None = None
        self.worker_thread: QThread | None = None
        self._solver_heartbeat: QTimer | None = None
        self._solver_started_at = 0.0
        self.workspace_open = False
        self._dirty = False
        self._entity_buttons: dict[str, dict[str, QPushButton]] = {}
        self._constraint_buttons: dict[str, QPushButton] = {}
        self._stat_captions: dict[str, QLabel] = {}
        self.setWindowIcon(app_icon())
        self.setMinimumSize(960, 600)
        screen = QApplication.primaryScreen()
        available = screen.availableGeometry().size() if screen else QSize(1366, 768)
        self.resize(QSize(1440, 900).boundedTo(available))
        self._build_actions()
        self._build_ui()
        self._apply_style()
        add_language_listener(self.retranslate_ui)
        self.retranslate_ui()
        self._show_welcome()

    def _build_actions(self) -> None:
        toolbar = QToolBar()
        toolbar.setObjectName("appToolbar")
        toolbar.setMovable(False)
        toolbar.setFloatable(False)
        toolbar.setToolButtonStyle(Qt.ToolButtonStyle.ToolButtonTextOnly)
        toolbar.setIconSize(QSize(0, 0))
        self.addToolBar(toolbar)
        self.toolbar = toolbar

        self.toolbar_context = QLabel()
        self.toolbar_context.setObjectName("toolbarContext")
        self.toolbar_context.setMaximumWidth(220)
        toolbar.addWidget(self.toolbar_context)
        toolbar.addSeparator()

        self.new_action = QAction(self)
        self.new_action.setShortcut(QKeySequence.StandardKey.New)
        self.new_action.triggered.connect(self.new_local_project)
        self.open_action = QAction(self)
        self.open_action.setShortcut(QKeySequence.StandardKey.Open)
        self.open_action.triggered.connect(self.open_project)
        self.save_action = QAction(self)
        self.save_action.setShortcut(QKeySequence.StandardKey.Save)
        self.save_action.triggered.connect(self.save_project)
        self.generate_action = QAction(self)
        self.generate_action.setShortcut(QKeySequence("F5"))
        self.generate_action.triggered.connect(self.generate)

        toolbar.addAction(self.new_action)
        toolbar.addAction(self.open_action)
        toolbar.addAction(self.save_action)
        toolbar.addSeparator()
        toolbar.addAction(self.generate_action)
        self.export_action = QAction(self)
        self.export_action.setShortcut(QKeySequence("Ctrl+E"))
        self.export_action.triggered.connect(self.export_result)
        toolbar.addAction(self.export_action)

        spacer = QWidget()
        spacer.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Preferred)
        toolbar.addWidget(spacer)

        lang_host = QWidget()
        lang_layout = QHBoxLayout(lang_host)
        lang_layout.setContentsMargins(8, 0, 4, 0)
        lang_layout.setSpacing(6)
        self.language_label = QLabel()
        self.language_label.setObjectName("toolbarContext")
        self.language_combo = StandardComboBox()
        self.language_combo.setMinimumWidth(130)
        for code in PROJECT_LOCALE_CODES:
            self.language_combo.addItem(NATIVE_LABELS[code], code)
        self.language_combo.currentIndexChanged.connect(self._on_language_changed)
        lang_layout.addWidget(self.language_label)
        lang_layout.addWidget(self.language_combo)
        toolbar.addWidget(lang_host)

    def _build_ui(self) -> None:
        self.root_stack = QStackedWidget()
        self.welcome_view = WelcomeView()
        self.welcome_view.open_project_requested.connect(self.open_project)
        self.welcome_view.new_project_requested.connect(self.new_local_project)
        self.welcome_view.sample_requested.connect(self.open_sample_project)
        self.welcome_view.language_changed.connect(self._set_language)
        self.root_stack.addWidget(self.welcome_view)

        workspace = QWidget()
        workspace_layout = QHBoxLayout(workspace)
        workspace_layout.setContentsMargins(0, 0, 0, 0)
        workspace_layout.setSpacing(0)

        sidebar = QWidget()
        sidebar.setObjectName("sidebar")
        sidebar.setFixedWidth(244)
        sidebar_layout = QVBoxLayout(sidebar)
        sidebar_layout.setContentsMargins(22, 24, 18, 20)
        sidebar_layout.setSpacing(8)
        brand_row = QHBoxLayout()
        brand_row.setSpacing(10)
        brand_row.addWidget(make_logo_label(42, object_name="sidebarLogo"))
        brand_text = QVBoxLayout()
        brand_text.setSpacing(0)
        brand = QLabel()
        self.brand_mark_label = brand
        brand.setObjectName("brandMark")
        product = QLabel()
        product.setObjectName("brandProduct")
        self.brand_product_label = product
        brand_text.addWidget(brand)
        brand_text.addWidget(product)
        brand_row.addLayout(brand_text, 1)
        brand_host = QWidget()
        brand_host.setLayout(brand_row)
        sidebar_layout.addWidget(brand_host)
        sidebar_layout.addSpacing(20)
        section = QLabel()
        section.setObjectName("sidebarSection")
        self.sidebar_section_label = section
        sidebar_layout.addWidget(section)
        self.navigation = QListWidget()
        self.navigation.setObjectName("sideNavigation")
        self.navigation.setHorizontalScrollBarPolicy(
            Qt.ScrollBarPolicy.ScrollBarAlwaysOff
        )
        self.navigation.setVerticalScrollBarPolicy(
            Qt.ScrollBarPolicy.ScrollBarAlwaysOff
        )
        self.navigation.setTextElideMode(Qt.TextElideMode.ElideRight)
        self.navigation.currentRowChanged.connect(self._navigate)
        sidebar_layout.addWidget(self.navigation, 1)
        footer = QLabel()
        footer.setObjectName("sidebarFooter")
        self.sidebar_footer_label = footer
        sidebar_layout.addWidget(footer)

        self.pages = QStackedWidget()
        for page in (
            self._overview_page(),
            self._data_page(),
            self._constraints_page(),
            self._result_page(),
        ):
            scroller = QScrollArea()
            scroller.setWidgetResizable(True)
            scroller.setFrameShape(QScrollArea.Shape.NoFrame)
            scroller.setWidget(page)
            self.pages.addWidget(scroller)

        workspace_layout.addWidget(sidebar)
        workspace_layout.addWidget(self.pages, 1)
        self.root_stack.addWidget(workspace)

        self.setCentralWidget(self.root_stack)
        self.setStatusBar(QStatusBar())

    def _overview_page(self) -> QWidget:
        page = QWidget()
        page.setObjectName("pageRoot")
        layout = QVBoxLayout(page)
        layout.setContentsMargins(32, 28, 32, 30)
        layout.setSpacing(18)
        eyebrow = QLabel()
        eyebrow.setObjectName("pageEyebrow")
        self.overview_eyebrow = eyebrow
        title = QLabel()
        title.setObjectName("pageTitle")
        self.overview_title = title
        subtitle = QLabel()
        subtitle.setObjectName("pageSubtitle")
        subtitle.setWordWrap(True)
        self.overview_subtitle = subtitle
        layout.addWidget(eyebrow)
        layout.addWidget(title)
        layout.addWidget(subtitle)

        stats = QHBoxLayout()
        stats.setSpacing(12)
        self.stat_values: dict[str, QLabel] = {}
        for key in STAT_CAPTION_KEYS:
            card = QWidget()
            card.setObjectName("statCard")
            card_layout = QVBoxLayout(card)
            card_layout.setContentsMargins(16, 14, 16, 14)
            card_layout.setSpacing(2)
            value = QLabel("0")
            value.setObjectName("statValue")
            caption = QLabel()
            caption.setObjectName("statLabel")
            card_layout.addWidget(value)
            card_layout.addWidget(caption)
            stats.addWidget(card, 1)
            self.stat_values[key] = value
            self._stat_captions[key] = caption
        layout.addLayout(stats)

        metadata = QWidget()
        metadata.setObjectName("metadataCard")
        metadata_layout = QVBoxLayout(metadata)
        metadata_layout.setContentsMargins(20, 18, 20, 20)
        metadata_layout.setSpacing(12)
        metadata_title = QLabel()
        metadata_title.setObjectName("cardTitle")
        self.metadata_title_label = metadata_title
        metadata_subtitle = QLabel()
        metadata_subtitle.setObjectName("cardSubtitle")
        self.metadata_subtitle_label = metadata_subtitle
        metadata_layout.addWidget(metadata_title)
        metadata_layout.addWidget(metadata_subtitle)
        form = QFormLayout()
        form.setHorizontalSpacing(20)
        form.setVerticalSpacing(12)
        self.project_name = QLineEdit()
        self.project_name.editingFinished.connect(self._update_project_meta)
        self.academic_year = QLineEdit()
        self.academic_year.editingFinished.connect(self._update_project_meta)
        self.academic_year.setToolTip(tr("overview.academic_year_tooltip"))
        self.project_name_label = QLabel()
        self.academic_year_label = QLabel()
        form.addRow(self.project_name_label, self.project_name)
        form.addRow(self.academic_year_label, self.academic_year)
        metadata_layout.addLayout(form)
        layout.addWidget(metadata)
        layout.addStretch()
        return page

    def _data_page(self) -> QWidget:
        page = QWidget()
        page.setObjectName("pageRoot")
        layout = QVBoxLayout(page)
        layout.setContentsMargins(32, 28, 32, 30)
        layout.setSpacing(14)
        eyebrow = QLabel()
        eyebrow.setObjectName("pageEyebrow")
        self.data_eyebrow = eyebrow
        title = QLabel()
        title.setObjectName("pageTitle")
        self.data_title = title
        subtitle = QLabel()
        subtitle.setObjectName("pageSubtitle")
        subtitle.setWordWrap(True)
        self.data_subtitle = subtitle
        layout.addWidget(eyebrow)
        layout.addWidget(title)
        layout.addWidget(subtitle)

        tabs = QTabWidget()
        self._source_tabs = tabs
        self.teacher_table = self._table(2)
        self.branch_table = self._table(2)
        self.hour_table = self._table(3)
        self.room_table = self._table(3)
        self.lesson_table = self._table(7)
        self.lesson_table.setItemDelegateForColumn(
            LESSON_WEEKLY_HOURS_COLUMN,
            WeeklyHoursDelegate(self.lesson_table),
        )
        self.lesson_table.setEditTriggers(
            QAbstractItemView.EditTrigger.EditKeyPressed
            | QAbstractItemView.EditTrigger.AnyKeyPressed
        )
        self.lesson_table.cellChanged.connect(self._on_lesson_cell_changed)
        self._lesson_table_refreshing = False
        tabs.addTab(self._entity_tab(self.lesson_table, "lesson"), "")
        tabs.addTab(self._entity_tab(self.teacher_table, "teacher"), "")
        tabs.addTab(self._entity_tab(self.branch_table, "branch"), "")
        tabs.addTab(self._entity_tab(self.hour_table, "hour"), "")
        tabs.addTab(self._entity_tab(self.room_table, "room"), "")
        self.lesson_table.horizontalHeader().setSectionResizeMode(
            LESSON_WEEKLY_HOURS_COLUMN,
            QHeaderView.ResizeMode.ResizeToContents,
        )
        layout.addWidget(tabs)

        self.data_note = QLabel()
        self.data_note.setWordWrap(True)
        self.data_note.setObjectName("infoBanner")
        layout.addWidget(self.data_note)
        return page

    def _constraints_page(self) -> QWidget:
        page = QWidget()
        page.setObjectName("pageRoot")
        layout = QVBoxLayout(page)
        layout.setContentsMargins(32, 28, 32, 30)
        layout.setSpacing(13)
        eyebrow = QLabel()
        eyebrow.setObjectName("pageEyebrow")
        self.constraints_eyebrow = eyebrow
        title = QLabel()
        title.setObjectName("pageTitle")
        self.constraints_title = title
        layout.addWidget(eyebrow)
        header = QHBoxLayout()
        header.addWidget(title)
        header.addStretch()
        add_button = QPushButton()
        edit_button = QPushButton()
        edit_button.setObjectName("secondaryButton")
        duplicate_button = QPushButton()
        duplicate_button.setObjectName("ghostButton")
        toggle_button = QPushButton()
        toggle_button.setObjectName("ghostButton")
        delete_button = QPushButton()
        delete_button.setObjectName("dangerButton")
        add_button.clicked.connect(self._add_constraint)
        edit_button.clicked.connect(self._edit_constraint)
        duplicate_button.clicked.connect(self._duplicate_constraint)
        toggle_button.clicked.connect(self._toggle_constraint)
        delete_button.clicked.connect(self._delete_constraint)
        self._constraint_buttons = {
            "add": add_button,
            "edit": edit_button,
            "duplicate": duplicate_button,
            "toggle": toggle_button,
            "delete": delete_button,
        }
        header.addWidget(add_button)
        header.addWidget(edit_button)
        header.addWidget(duplicate_button)
        header.addWidget(toggle_button)
        header.addWidget(delete_button)
        layout.addLayout(header)

        intro = QLabel()
        intro.setWordWrap(True)
        intro.setObjectName("pageSubtitle")
        self.constraints_intro = intro
        layout.addWidget(intro)

        filters = QHBoxLayout()
        self.constraint_search = QLineEdit()
        self.constraint_search.textChanged.connect(self._refresh_constraints)
        self.constraint_category_filter = StandardComboBox()
        self.constraint_category_filter.currentIndexChanged.connect(
            self._refresh_constraints
        )
        filters.addWidget(self.constraint_search, 1)
        filters.addWidget(self.constraint_category_filter)
        layout.addLayout(filters)

        splitter = QSplitter()
        self.constraint_table = self._table(5)
        for column in range(4):
            self.constraint_table.horizontalHeader().setSectionResizeMode(
                column, QHeaderView.ResizeMode.ResizeToContents
            )
        self.constraint_table.itemSelectionChanged.connect(self._show_constraint_detail)
        self.constraint_table.cellDoubleClicked.connect(lambda _row, _column: self._edit_constraint())
        splitter.addWidget(self.constraint_table)
        right = QWidget()
        right.setObjectName("constraintDetailCard")
        right_layout = QVBoxLayout(right)
        self.constraint_detail_title = QLabel(tr("constraints.select_rule"))
        self.constraint_detail_title.setObjectName("constraintDetailTitle")
        self.constraint_detail_title.setWordWrap(True)
        right_layout.addWidget(self.constraint_detail_title)
        self.constraint_detail = QTextEdit()
        self.constraint_detail.setReadOnly(True)
        self.constraint_detail.setPlaceholderText(tr("constraints.detail_ph"))
        right_layout.addWidget(self.constraint_detail)
        splitter.addWidget(right)
        splitter.setSizes([900, 430])
        layout.addWidget(splitter, 1)
        return page

    def _result_page(self) -> QWidget:
        page = QWidget()
        page.setObjectName("pageRoot")
        layout = QVBoxLayout(page)
        layout.setContentsMargins(24, 16, 24, 18)
        layout.setSpacing(10)

        header = QHBoxLayout()
        header.setSpacing(8)
        title = QLabel()
        title.setObjectName("pageTitle")
        self.result_title = title
        header.addWidget(title)
        header.addStretch()
        settings = QSettings()
        self.time_limit_label = QLabel()
        self.time_limit_combo = StandardComboBox()
        for seconds in TIME_LIMITS:
            self.time_limit_combo.addItem(str(seconds), seconds)
        self.time_limit_combo.setCurrentIndex(
            max(0, self.time_limit_combo.findData(int(settings.value("solver/time_limit", 60))))
        )
        self.performance_label = QLabel()
        self.performance_combo = StandardComboBox()
        for key, workers in PERFORMANCE_MODES:
            self.performance_combo.addItem(key, workers)
        self.performance_combo.setCurrentIndex(
            max(0, self.performance_combo.findData(int(settings.value("solver/workers", 0))))
        )
        self.generate_button = QPushButton()
        self.generate_button.clicked.connect(self._generate_or_stop)
        for widget in (
            self.time_limit_label,
            self.time_limit_combo,
            self.performance_label,
            self.performance_combo,
            self.generate_button,
        ):
            header.addWidget(widget)
        layout.addLayout(header)

        edit_row = QHBoxLayout()
        view_label = QLabel()
        view_label.setObjectName("cardTitle")
        self.result_view_label = view_label
        self.result_view_combo = StandardComboBox()
        self.result_view_combo.currentIndexChanged.connect(self._on_result_view_mode_changed)
        self.cancel_move_button = QPushButton()
        self.cancel_move_button.setObjectName("secondaryButton")
        self.cancel_move_button.clicked.connect(self._cancel_schedule_move)
        self.remove_from_schedule_button = QPushButton()
        self.remove_from_schedule_button.setObjectName("dangerButton")
        self.remove_from_schedule_button.clicked.connect(self._remove_schedule_item)
        self.schedule_edit_hint = QLabel()
        self.schedule_edit_hint.setObjectName("pageSubtitle")
        self.schedule_edit_hint.setWordWrap(True)
        edit_row.addWidget(view_label)
        edit_row.addWidget(self.result_view_combo)
        edit_row.addWidget(self.schedule_edit_hint, 1)
        edit_row.addWidget(self.cancel_move_button)
        edit_row.addWidget(self.remove_from_schedule_button)
        layout.addLayout(edit_row)

        self.result_status = QLabel()
        self.result_status.setObjectName("resultStatusNeutral")
        self.result_status.setWordWrap(True)
        layout.addWidget(self.result_status)
        self.result_tabs = QTabWidget()
        self.result_tabs.setMinimumHeight(320)
        self.result_tabs.currentChanged.connect(self._on_result_tab_changed)
        layout.addWidget(self.result_tabs, 1)

        self.unscheduled_card = QWidget()
        self.unscheduled_card.setObjectName("diagnosticsCard")
        unscheduled_layout = QVBoxLayout(self.unscheduled_card)
        unscheduled_layout.setContentsMargins(14, 10, 14, 12)
        unscheduled_title = QLabel()
        unscheduled_title.setObjectName("cardTitle")
        self.unscheduled_title_label = unscheduled_title
        unscheduled_layout.addWidget(unscheduled_title)
        self.unscheduled_table = self._table(5)
        self.unscheduled_table.setFixedHeight(130)
        unscheduled_layout.addWidget(self.unscheduled_table)
        layout.addWidget(self.unscheduled_card)

        self.diagnostics_card = QWidget()
        self.diagnostics_card.setObjectName("diagnosticsCard")
        diagnostics_layout = QVBoxLayout(self.diagnostics_card)
        diagnostics_layout.setContentsMargins(14, 10, 14, 12)
        diagnostics_title = QLabel()
        diagnostics_title.setObjectName("cardTitle")
        self.diagnostics_title_label = diagnostics_title
        diagnostics_layout.addWidget(diagnostics_title)
        self.diagnostics = QTextEdit()
        self.diagnostics.setReadOnly(True)
        self.diagnostics.setFixedHeight(72)
        diagnostics_layout.addWidget(self.diagnostics)
        layout.addWidget(self.diagnostics_card)
        return page

    @staticmethod
    def _table(columns: int) -> QTableWidget:
        table = QTableWidget(0, columns)
        table.horizontalHeader().setSectionResizeMode(QHeaderView.Stretch)
        table.setSelectionBehavior(QTableWidget.SelectRows)
        table.setSelectionMode(QAbstractItemView.SelectionMode.SingleSelection)
        table.setEditTriggers(QTableWidget.NoEditTriggers)
        table.setAlternatingRowColors(True)
        table.setShowGrid(False)
        table.setWordWrap(True)
        table.verticalHeader().setVisible(False)
        table.verticalHeader().setDefaultSectionSize(38)
        return table

    def _entity_tab(self, table: QTableWidget, entity_type: str) -> QWidget:
        wrapper = QWidget()
        layout = QVBoxLayout(wrapper)
        controls = QHBoxLayout()
        add_button = QPushButton("Ekle")
        bulk_button = QPushButton("Toplu Ekle / Güncelle")
        bulk_button.setObjectName("secondaryButton")
        edit_button = QPushButton("Düzenle")
        delete_button = QPushButton("Sil")
        edit_button.setObjectName("secondaryButton")
        delete_button.setObjectName("dangerButton")
        add_button.clicked.connect(lambda: self._add_entity(entity_type))
        bulk_button.clicked.connect(lambda: self._bulk_add_entities(entity_type))
        edit_button.clicked.connect(lambda: self._edit_entity(entity_type))
        delete_button.clicked.connect(lambda: self._delete_entity(entity_type))
        self._entity_buttons[entity_type] = {
            "add": add_button,
            "bulk": bulk_button,
            "edit": edit_button,
            "delete": delete_button,
        }
        controls.addWidget(add_button)
        controls.addWidget(bulk_button)
        controls.addWidget(edit_button)
        controls.addWidget(delete_button)
        controls.addStretch()
        layout.addLayout(controls)
        layout.addWidget(table)
        table.cellDoubleClicked.connect(
            lambda row, column: self._on_entity_cell_activated(entity_type, row, column)
        )
        return wrapper

    def _on_entity_cell_activated(self, entity_type: str, row: int, column: int) -> None:
        if entity_type == "lesson" and column == LESSON_WEEKLY_HOURS_COLUMN:
            item = self.lesson_table.item(row, column)
            if item is not None:
                self.lesson_table.editItem(item)
            return
        self._edit_entity(entity_type)

    def _navigate(self, index: int) -> None:
        if index >= 0:
            self.pages.setCurrentIndex(index)

    def _show_welcome(self) -> None:
        self.workspace_open = False
        self.root_stack.setCurrentIndex(0)
        self.toolbar.setVisible(False)
        self.statusBar().setVisible(False)
        self._refresh_action_state()

    def _show_workspace(self) -> None:
        self.workspace_open = True
        self.toolbar.setVisible(True)
        self.statusBar().setVisible(True)
        self.root_stack.setCurrentIndex(1)
        self.navigation.setCurrentRow(0)
        self._refresh_all()

    def new_local_project(self) -> None:
        if not self._confirm_project_switch():
            return
        dialog = LocalProjectDialog(self)
        if dialog.exec() != QDialog.DialogCode.Accepted:
            return
        self.project = dialog.project()
        self.project_path = None
        self._mark_dirty()
        self._show_workspace()
        self.statusBar().showMessage(tr("msg.new_project_created"), 6000)

    def _confirm_project_switch(self) -> bool:
        if not self.workspace_open or not self._dirty:
            return True
        answer = QMessageBox.question(
            self,
            tr("msg.unsaved_changes_title"),
            tr("msg.unsaved_changes"),
            QMessageBox.StandardButton.Yes
            | QMessageBox.StandardButton.No
            | QMessageBox.StandardButton.Cancel,
        )
        if answer == QMessageBox.StandardButton.Cancel:
            return False
        if answer == QMessageBox.StandardButton.Yes:
            return self.save_project()
        return True

    def _mark_dirty(self) -> None:
        self._dirty = True

    def _mark_clean(self) -> None:
        self._dirty = False

    def _update_project_meta(self) -> None:
        self.project.name = self.project_name.text().strip() or tr("project.default_name")
        raw_year = self.academic_year.text()
        year_error = validate_academic_year(raw_year)
        if year_error:
            QMessageBox.warning(self, tr("msg.invalid_academic_year_title"), year_error)
            self.academic_year.setText(self.project.academic_year)
            self.academic_year.setFocus()
            self.academic_year.selectAll()
            return
        self.project.academic_year = normalize_academic_year(raw_year)
        self.academic_year.setText(self.project.academic_year)
        self._mark_dirty()
        self._refresh_titles()

    def _refresh_titles(self) -> None:
        if not self.workspace_open:
            self.setWindowTitle(tr("app.title"))
            return
        self.setWindowTitle(f"{tr('app.title')} — {self.project.name}")
        self.toolbar_context.setText(self.project.name)
        self.toolbar_context.setToolTip(self.project.name)

    def _refresh_all(self) -> None:
        self.project_name.setText(self.project.name)
        self.academic_year.setText(self.project.academic_year)
        self._fill_tables()
        self._refresh_constraints()
        self._refresh_results()
        self._refresh_action_state()
        self.stat_values["lessons"].setText(str(len(self.project.lessons)))
        self.stat_values["teachers"].setText(str(len(self.project.teachers)))
        self.stat_values["branches"].setText(str(len(self.project.branches)))
        self.stat_values["rooms"].setText(str(len(self.project.rooms)))
        self.stat_values["constraints"].setText(
            str(sum(1 for item in self.project.constraints if item.enabled))
        )
        self._refresh_titles()

    def _refresh_action_state(self) -> None:
        running = self.worker_thread is not None
        self.new_action.setEnabled(not running)
        self.open_action.setEnabled(not running)
        self.save_action.setEnabled(self.workspace_open)
        self.generate_action.setEnabled(self.workspace_open and not running)
        self.export_action.setEnabled(
            self.workspace_open and not running and bool(self.project.result.items)
        )

    def _fill_tables(self) -> None:
        self._set_table_headers()
        self._set_rows(
            self.teacher_table,
            [[x.code, x.name] for x in self.project.teachers],
            [x.id for x in self.project.teachers],
        )
        self._set_rows(
            self.branch_table,
            [[x.name, x.grade_level] for x in self.project.branches],
            [x.id for x in self.project.branches],
        )
        self._set_rows(
            self.hour_table,
            [[x.number, x.start_time, x.end_time] for x in self.project.lesson_hours],
            [x.id for x in self.project.lesson_hours],
        )
        self._set_rows(
            self.room_table,
            [[x.name, room_type_label(x.room_type), x.capacity] for x in self.project.rooms],
            [x.id for x in self.project.rooms],
        )
        teacher_names = {item.id: item.name for item in self.project.teachers}
        branch_names = {item.id: item.name for item in self.project.branches}
        self._fill_lesson_table(teacher_names, branch_names)

    def _fill_lesson_table(
        self,
        teacher_names: dict[str, str],
        branch_names: dict[str, str],
    ) -> None:
        self._lesson_table_refreshing = True
        self.lesson_table.setRowCount(len(self.project.lessons))
        for row_index, lesson in enumerate(self.project.lessons):
            row = [
                lesson.code,
                lesson.name,
                branch_names.get(lesson.branch_id, "—"),
                ", ".join(teacher_names.get(item, "?") for item in lesson.teacher_ids),
                lesson.weekly_hours,
                lesson.block_pattern,
                room_type_label(lesson.room_type),
            ]
            for column_index, value in enumerate(row):
                item = QTableWidgetItem(str(value))
                flags = Qt.ItemFlag.ItemIsSelectable | Qt.ItemFlag.ItemIsEnabled
                if column_index == 0:
                    item.setData(Qt.ItemDataRole.UserRole, lesson.id)
                if column_index == LESSON_WEEKLY_HOURS_COLUMN:
                    item.setTextAlignment(
                        Qt.AlignmentFlag.AlignCenter | Qt.AlignmentFlag.AlignVCenter
                    )
                    item.setToolTip(tr("cell.weekly_hours_tip"))
                    flags |= Qt.ItemFlag.ItemIsEditable
                item.setFlags(flags)
                self.lesson_table.setItem(row_index, column_index, item)
        self._lesson_table_refreshing = False

    def _on_lesson_cell_changed(self, row: int, column: int) -> None:
        if self._lesson_table_refreshing or column != LESSON_WEEKLY_HOURS_COLUMN:
            return
        id_item = self.lesson_table.item(row, 0)
        value_item = self.lesson_table.item(row, column)
        if id_item is None or value_item is None:
            return
        lesson_id = id_item.data(Qt.ItemDataRole.UserRole)
        if not lesson_id:
            return
        try:
            new_hours = int(str(value_item.text()).strip())
        except ValueError:
            new_hours = 0
        if new_hours < 1:
            QMessageBox.warning(
                self,
                tr("msg.invalid_hours_title"),
                tr("msg.invalid_hours"),
            )
            self._fill_tables()
            return
        lesson = next(
            (item for item in self.project.lessons if item.id == str(lesson_id)),
            None,
        )
        if lesson is None:
            return
        if lesson.weekly_hours == new_hours:
            return
        lesson.weekly_hours = new_hours
        self._invalidate_result()
        self._mark_dirty()
        self._refresh_action_state()
        self._refresh_results()
        self.statusBar().showMessage(
            tr("msg.hours_updated", name=lesson.name or tr("cell.lesson_default"), hours=new_hours),
            2500,
        )

    @staticmethod
    def _set_rows(
        table: QTableWidget,
        rows: list[list[object]],
        row_ids: list[str] | None = None,
    ) -> None:
        table.setRowCount(len(rows))
        for row_index, row in enumerate(rows):
            for column_index, value in enumerate(row):
                item = QTableWidgetItem(str(value))
                if column_index == 0 and row_ids and row_index < len(row_ids):
                    item.setData(Qt.ItemDataRole.UserRole, row_ids[row_index])
                table.setItem(row_index, column_index, item)

    def _refresh_constraints(self) -> None:
        selected_id = self._selected_constraint_id()
        search = (
            self.constraint_search.text().strip().casefold()
            if hasattr(self, "constraint_search")
            else ""
        )
        category = (
            str(self.constraint_category_filter.currentData() or "")
            if hasattr(self, "constraint_category_filter")
            else ""
        )
        rows = []
        row_ids = []
        for constraint in self.project.constraints:
            definition = RULE_BY_KEY.get(constraint.constraint_type)
            summary = constraint_summary(constraint, self.project)
            haystack = " ".join(
                [
                    constraint.name,
                    definition.label if definition else constraint.constraint_type,
                    definition.category if definition else "",
                    summary,
                ]
            ).casefold()
            if search and search not in haystack:
                continue
            if category and (not definition or definition.category != category):
                continue
            rows.append(
                [
                    constraint.name,
                    definition.category if definition else tr("constraints.unknown_category"),
                    (
                        tr("constraint.hard")
                        if constraint.level == "hard"
                        else tr("constraint.soft", weight=constraint.weight)
                    ),
                    tr("constraint.enabled")
                    if constraint.enabled
                    else tr("constraint.disabled"),
                    summary,
                ]
            )
            row_ids.append(constraint.id)
        self._set_rows(self.constraint_table, rows, row_ids)
        for row, constraint_id in enumerate(row_ids):
            constraint = next(
                item for item in self.project.constraints if item.id == constraint_id
            )
            definition = RULE_BY_KEY.get(constraint.constraint_type)
            if not constraint.enabled:
                for column in range(self.constraint_table.columnCount()):
                    self.constraint_table.item(row, column).setForeground(
                        QColor(COLORS["text_soft"])
                    )
            if selected_id == constraint.id:
                self.constraint_table.selectRow(row)
        if not row_ids:
            self.constraint_detail_title.setText(tr("constraints.no_rules"))
            self.constraint_detail.clear()

    def _selected_constraint_id(self) -> str | None:
        if not hasattr(self, "constraint_table"):
            return None
        return self._selected_row_id(self.constraint_table)

    def _selected_constraint_index(self) -> int:
        constraint_id = self._selected_constraint_id()
        if not constraint_id:
            return -1
        return next(
            (
                index
                for index, constraint in enumerate(self.project.constraints)
                if constraint.id == constraint_id
            ),
            -1,
        )

    def _show_constraint_detail(self) -> None:
        index = self._selected_constraint_index()
        if index < 0:
            self.constraint_detail_title.setText(tr("constraints.select_rule"))
            self.constraint_detail.clear()
            return
        constraint = self.project.constraints[index]
        definition = RULE_BY_KEY.get(constraint.constraint_type)
        summary = constraint_summary(constraint, self.project)
        self.constraint_detail_title.setText(
            definition.label if definition else constraint.name
        )
        self.constraint_detail.setHtml(
            "<div style='font-size:14px; line-height:1.55'>"
            f"<p>{html.escape(definition.description if definition else '')}</p>"
            f"<p><b>{html.escape(tr('constraint.scope'))}:</b><br>{html.escape(summary)}</p>"
            f"<p><b>{html.escape(tr('constraint.behavior'))}:</b> "
            f"{html.escape(tr('constraint.hard') if constraint.level == 'hard' else tr('constraint.soft', weight=constraint.weight))}</p>"
            f"<p><b>{html.escape(tr('table.status'))}:</b> "
            f"{html.escape(tr('constraint.enabled') if constraint.enabled else tr('constraint.disabled'))}</p>"
            "</div>"
        )

    def _result_view_mode(self) -> str:
        mode = self.result_view_combo.currentData()
        return mode if mode in {"branch", "teacher"} else "branch"

    def _on_result_view_mode_changed(self) -> None:
        self._rebuild_result_tabs()
        self._refresh_result_grid()

    def _on_result_tab_changed(self, _index: int) -> None:
        self._cancel_schedule_move()
        self._refresh_result_grid()

    def _rebuild_result_tabs(self) -> None:
        self.result_tabs.blockSignals(True)
        self.result_tabs.clear()
        day_headers = [DAY_LABELS.get(day, day) for day in self.project.days]
        mode = self._result_view_mode()
        if mode == "teacher":
            entities = self.project.teachers
            for teacher in entities:
                table = ScheduleGridTable()
                table.setHorizontalHeaderLabels(day_headers)
                table.schedule_changed.connect(self._on_schedule_edited)
                table.setProperty("result_view_mode", "teacher")
                table.setProperty("entity_id", teacher.id)
                self.result_tabs.addTab(table, teacher.name or tr("entity.teacher"))
        else:
            for branch in self.project.branches:
                table = ScheduleGridTable()
                table.setHorizontalHeaderLabels(day_headers)
                table.schedule_changed.connect(self._on_schedule_edited)
                table.setProperty("result_view_mode", "branch")
                table.setProperty("entity_id", branch.id)
                self.result_tabs.addTab(table, branch.name or tr("entity.branch"))
        self.result_tabs.blockSignals(False)

    def _active_schedule_table(self) -> ScheduleGridTable | None:
        table = self.result_tabs.currentWidget()
        return table if isinstance(table, ScheduleGridTable) else None

    def _on_schedule_edited(self) -> None:
        self._mark_dirty()
        self._refresh_unscheduled_table()
        self._update_schedule_edit_controls()

    def _cancel_schedule_move(self) -> None:
        table = self._active_schedule_table()
        if table is not None:
            table.cancel_move()
        self._update_schedule_edit_controls()

    def _remove_schedule_item(self) -> None:
        table = self._active_schedule_table()
        if table is None:
            return
        if not table.remove_active_item():
            QMessageBox.information(
                self,
                tr("msg.no_lesson_selected_title"),
                tr("msg.no_lesson_selected"),
            )

    def _update_schedule_edit_controls(self) -> None:
        has_result = self.project.result.status in {"optimal", "feasible"}
        table = self._active_schedule_table()
        pending = table.has_pending_move() if table is not None else False
        self.cancel_move_button.setEnabled(has_result and pending)
        self.remove_from_schedule_button.setEnabled(has_result)
        if pending:
            self.schedule_edit_hint.setText(tr("result.edit_hint_pending"))
        else:
            self.schedule_edit_hint.setText(tr("result.edit_hint"))

    def _refresh_unscheduled_table(self) -> None:
        self.unscheduled_card.setVisible(bool(self.project.result.unscheduled))
        lessons = {item.id: item for item in self.project.lessons}
        branches = {item.id: item.name for item in self.project.branches}
        teachers = {item.id: item.name for item in self.project.teachers}
        rows = []
        for entry in self.project.result.unscheduled:
            lesson_id = str(entry.get("lesson_id") or "")
            lesson = lessons.get(lesson_id)
            if lesson is None:
                continue
            missing = int(entry.get("missing_hours") or 0)
            if missing <= 0:
                continue
            teacher_text = ", ".join(
                teachers.get(teacher_id, "?") for teacher_id in lesson.teacher_ids
            ) or "—"
            rows.append(
                (
                    lesson.name or tr("entity.lesson"),
                    branches.get(lesson.branch_id, "—"),
                    teacher_text,
                    str(missing),
                    str(entry.get("reason_description") or tr("msg.unscheduled_default")),
                )
            )
        self.unscheduled_table.setRowCount(len(rows))
        for row_index, row in enumerate(rows):
            for column_index, value in enumerate(row):
                self.unscheduled_table.setItem(
                    row_index, column_index, QTableWidgetItem(value)
                )

    def _refresh_results(self) -> None:
        self._rebuild_result_tabs()
        status = self.project.result.status
        self.result_status.setText(
            tr(
                "result.status_line",
                status=schedule_status_label(status),
                score=self.project.result.score,
                seconds=f"{self.project.result.wall_time_seconds:.2f}",
            )
        )
        if status in {"optimal", "feasible"}:
            status_style = "resultStatusSuccess"
        elif status in {"infeasible", "model_invalid"}:
            status_style = "resultStatusError"
        else:
            status_style = "resultStatusNeutral"
        self.result_status.setObjectName(status_style)
        style = self.result_status.style()
        style.unpolish(self.result_status)
        style.polish(self.result_status)
        self.diagnostics.setPlainText("\n".join(self.project.result.diagnostics))
        self.diagnostics_card.setVisible(bool(self.project.result.diagnostics))
        self._refresh_result_grid()
        self._refresh_unscheduled_table()
        self._update_schedule_edit_controls()

    def _refresh_result_grid(self) -> None:
        table = self._active_schedule_table()
        if table is None:
            return
        view_mode = table.property("result_view_mode") or "branch"
        entity_id = table.property("entity_id")
        table.set_context(self.project, str(view_mode), str(entity_id))

    def open_project(self) -> None:
        if not self._confirm_project_switch():
            return
        path, _ = QFileDialog.getOpenFileName(
            self,
            tr("dialog.open_project_title"),
            "",
            tr("dialog.open_filter"),
        )
        if path:
            self._load_path(Path(path))

    def _load_path(self, path: Path) -> None:
        try:
            self.project = ProjectRepository.load(path)
            self.project_path = path
            self._mark_clean()
            self._show_workspace()
            self.statusBar().showMessage(tr("msg.opened_status", path=str(path)), 5000)
        except Exception as exc:
            QMessageBox.critical(self, tr("msg.open_failed_title"), str(exc))

    def open_sample_project(self) -> None:
        if not self._confirm_project_switch():
            return
        base = Path(getattr(sys, "_MEIPASS", Path(__file__).resolve().parents[2]))
        self._load_path(base / "examples" / "ornek_okul.timetable.json")
        # Örnek dosyanın üzerine yazılmasın: ilk kayıtta yeni yer sorulur.
        self.project_path = None

    def export_result(self) -> None:
        if not self.project.result.items:
            return
        path, _ = QFileDialog.getSaveFileName(
            self,
            tr("dialog.export_title"),
            f"{self.project.name}.html",
            "HTML (*.html);;CSV (*.csv)",
        )
        if not path:
            return
        try:
            export_program(self.project, path)
        except OSError as exc:
            QMessageBox.critical(self, tr("msg.save_failed_title"), str(exc))
            return
        self.statusBar().showMessage(tr("msg.exported_status", path=path), 6000)

    def closeEvent(self, event) -> None:  # noqa: N802 (Qt adı)
        if not self._confirm_project_switch():
            event.ignore()
            return
        if self._is_solver_running():
            self._worker.stop()
            self.worker_thread.quit()
            self.worker_thread.wait(15_000)
        event.accept()

    def save_project(self) -> bool:
        if not self.workspace_open:
            return False
        self._update_project_meta()
        if not self.project_path:
            path, _ = QFileDialog.getSaveFileName(
                self,
                tr("dialog.save_project_title"),
                f"{self.project.name}.timetable.json",
                tr("dialog.save_filter"),
            )
            if not path:
                return False
            self.project_path = Path(path)
        try:
            ProjectRepository.save(self.project, self.project_path)
            self._mark_clean()
            self.statusBar().showMessage(
                tr("msg.saved_status", path=str(self.project_path)),
                5000,
            )
            return True
        except Exception as exc:
            QMessageBox.critical(self, tr("msg.save_failed_title"), str(exc))
            return False

    def _entity_config(self, entity_type: str):
        return {
            "teacher": (self.teacher_table, self.project.teachers, TeacherEditorDialog),
            "branch": (self.branch_table, self.project.branches, BranchEditorDialog),
            "room": (self.room_table, self.project.rooms, RoomEditorDialog),
            "hour": (self.hour_table, self.project.lesson_hours, LessonHourEditorDialog),
            "lesson": (self.lesson_table, self.project.lessons, LessonEditorDialog),
        }[entity_type]

    @staticmethod
    def _selected_row_id(table: QTableWidget) -> str | None:
        row = table.currentRow()
        if row < 0:
            return None
        item = table.item(row, 0)
        role = item.data(Qt.ItemDataRole.UserRole) if item else None
        return str(role) if role else None

    def _open_entity_dialog(self, entity_type: str, value=None):
        _table, _collection, dialog_class = self._entity_config(entity_type)
        if entity_type == "lesson":
            if not self.project.branches or not self.project.teachers:
                QMessageBox.warning(
                    self,
                    tr("msg.source_missing_title"),
                    tr("msg.source_missing_lesson"),
                )
                return None
            return dialog_class(self.project, value, self)
        return dialog_class(value, self)

    def _add_entity(self, entity_type: str) -> None:
        dialog = self._open_entity_dialog(entity_type)
        if dialog is None or not dialog.exec():
            return
        value = dialog.value()
        _table, collection, _dialog = self._entity_config(entity_type)
        if not self._entity_is_unique(entity_type, value):
            return
        collection.append(value)
        self._invalidate_result()
        self._mark_dirty()
        self._refresh_all()

    def _bulk_add_entities(self, entity_type: str) -> None:
        if entity_type == "lesson" and (
            not self.project.branches or not self.project.teachers
        ):
            QMessageBox.warning(
                self,
                tr("msg.source_missing_title"),
                tr("msg.bulk_lesson_sources"),
            )
            return
        dialog = BulkImportDialog(self.project, entity_type, self)
        if dialog.exec() != QDialog.DialogCode.Accepted:
            return
        result = merge_bulk_entities(
            self.project,
            entity_type,
            dialog.items(),
            update_existing=dialog.update_existing(),
        )
        self._invalidate_result()
        self._mark_dirty()
        self._refresh_all()
        QMessageBox.information(
            self,
            tr("msg.bulk_complete_title"),
            tr(
                "msg.bulk_complete_body",
                added=result.added,
                updated=result.updated,
                skipped=result.skipped,
            ),
        )

    def _edit_entity(self, entity_type: str) -> None:
        table, collection, _dialog = self._entity_config(entity_type)
        entity_id = self._selected_row_id(table)
        if not entity_id:
            QMessageBox.information(self, tr("msg.select_title"), tr("msg.select_row_edit"))
            return
        index = next((i for i, item in enumerate(collection) if item.id == entity_id), -1)
        if index < 0:
            return
        dialog = self._open_entity_dialog(entity_type, collection[index])
        if dialog is None or not dialog.exec():
            return
        value = dialog.value()
        if not self._entity_is_unique(entity_type, value, ignore_id=entity_id):
            return
        collection[index] = value
        self._invalidate_result()
        self._mark_dirty()
        self._refresh_all()

    def _entity_is_unique(self, entity_type: str, value, ignore_id: str = "") -> bool:
        _table, collection, _dialog = self._entity_config(entity_type)
        if entity_type == "hour":
            duplicate = any(
                item.id != ignore_id and item.number == value.number for item in collection
            )
            label = tr("msg.duplicate_hour_number")
        elif entity_type == "lesson":
            duplicate = bool(value.code) and any(
                item.id != ignore_id and item.code.casefold() == value.code.casefold()
                for item in collection
            )
            label = tr("msg.duplicate_lesson_code")
        elif entity_type == "teacher":
            duplicate = bool(value.code) and any(
                item.id != ignore_id and item.code.casefold() == value.code.casefold()
                for item in collection
            )
            label = tr("msg.duplicate_teacher_code")
        else:
            duplicate = any(
                item.id != ignore_id and item.name.casefold() == value.name.casefold()
                for item in collection
            )
            label = tr("msg.duplicate_name")
        if duplicate:
            QMessageBox.warning(self, tr("msg.duplicate_record_title"), label)
            return False
        return True

    def _delete_entity(self, entity_type: str) -> None:
        table, collection, _dialog = self._entity_config(entity_type)
        entity_id = self._selected_row_id(table)
        if not entity_id:
            QMessageBox.information(self, tr("msg.select_title"), tr("msg.select_row_delete"))
            return
        if entity_type == "teacher" and any(
            entity_id in lesson.teacher_ids for lesson in self.project.lessons
        ):
            QMessageBox.warning(
                self,
                tr("msg.delete_teacher_in_use_title"),
                tr("msg.delete_teacher_blocked"),
            )
            return
        if entity_type == "branch" and any(
            lesson.branch_id == entity_id for lesson in self.project.lessons
        ):
            QMessageBox.warning(
                self,
                tr("msg.delete_branch_in_use_title"),
                tr("msg.delete_branch_blocked"),
            )
            return
        answer = QMessageBox.question(
            self,
            tr("msg.delete_confirm_title"),
            tr("msg.delete_confirm"),
        )
        if answer != QMessageBox.Yes:
            return
        collection[:] = [item for item in collection if item.id != entity_id]
        self._invalidate_result()
        self._mark_dirty()
        self._refresh_all()

    def _add_constraint(self) -> None:
        dialog = ConstraintEditorDialog(self.project, parent=self)
        if dialog.exec():
            self.project.constraints.append(dialog.value())
            self._invalidate_result()
            self._mark_dirty()
            self._refresh_all()

    def _edit_constraint(self) -> None:
        index = self._selected_constraint_index()
        if index < 0:
            QMessageBox.information(self, tr("msg.select_title"), tr("msg.select_rule_edit"))
            return
        constraint_id = self.project.constraints[index].id
        dialog = ConstraintEditorDialog(
            self.project,
            self.project.constraints[index],
            self,
        )
        if dialog.exec():
            self.project.constraints[index] = dialog.value()
            self._invalidate_result()
            self._mark_dirty()
            self._refresh_all()
            for row in range(self.constraint_table.rowCount()):
                item = self.constraint_table.item(row, 0)
                if item and str(item.data(Qt.ItemDataRole.UserRole)) == constraint_id:
                    self.constraint_table.selectRow(row)
                    break

    def _delete_constraint(self) -> None:
        index = self._selected_constraint_index()
        if index < 0:
            QMessageBox.information(self, tr("msg.select_title"), tr("msg.select_rule_delete"))
            return
        if (
            QMessageBox.question(
                self,
                tr("msg.delete_rule_title"),
                tr("msg.delete_rule_confirm"),
            )
            != QMessageBox.Yes
        ):
            return
        self.project.constraints.pop(index)
        self._invalidate_result()
        self._mark_dirty()
        self._refresh_all()

    def _duplicate_constraint(self) -> None:
        index = self._selected_constraint_index()
        if index < 0:
            QMessageBox.information(
                self,
                tr("msg.select_title"),
                tr("msg.select_rule_duplicate"),
            )
            return
        source = self.project.constraints[index]
        duplicated = Constraint(
            name=f"{source.name}{tr('constraint.duplicate_suffix')}",
            constraint_type=source.constraint_type,
            level=source.level,
            weight=source.weight,
            enabled=source.enabled,
            parameters=copy.deepcopy(source.parameters),
        )
        self.project.constraints.append(duplicated)
        self._invalidate_result()
        self._mark_dirty()
        self._refresh_all()

    def _toggle_constraint(self) -> None:
        index = self._selected_constraint_index()
        if index < 0:
            QMessageBox.information(
                self,
                tr("msg.select_title"),
                tr("msg.select_rule_toggle"),
            )
            return
        self.project.constraints[index].enabled = not self.project.constraints[index].enabled
        self._invalidate_result()
        self._mark_dirty()
        self._refresh_all()

    def _invalidate_result(self) -> None:
        self.project.result = ScheduleResult()

    def _set_solving(self, solving: bool) -> None:
        """Üretim sürerken veriler kilitlenir; yoksa sonuç eski veriye ait olur."""
        for index in range(3):
            self.pages.widget(index).setEnabled(not solving)
        self.result_tabs.setEnabled(not solving)
        self.time_limit_combo.setEnabled(not solving)
        self.performance_combo.setEnabled(not solving)
        self.generate_button.setEnabled(True)
        self.generate_button.setText(tr("action.stop" if solving else "action.generate"))
        self._refresh_action_state()

    def _generate_or_stop(self) -> None:
        if self.worker_thread is None:
            self.generate()
            return
        self.generate_button.setEnabled(False)
        self.result_status.setText(tr("result.stopping"))
        self._worker.stop()

    def _is_solver_running(self) -> bool:
        thread = self.worker_thread
        if thread is None:
            return False
        try:
            return thread.isRunning()
        except RuntimeError:
            self._clear_solver_thread()
            return False

    def _clear_solver_thread(self) -> None:
        if self._solver_heartbeat is not None:
            self._solver_heartbeat.stop()
            self._solver_heartbeat.deleteLater()
            self._solver_heartbeat = None
        # İşçi nesnesi, iş parçacığı bittikten sonra burada (arayüz tarafında) bırakılır.
        # Arka planda silinirse PySide ile Python kilidi birbirini bekleyip arayüzü dondurur.
        if self.worker_thread is not None:
            self.worker_thread.wait()
            self.worker_thread.deleteLater()
        self.worker_thread = None
        self._worker = None
        self._set_solving(False)

    def _start_solver_heartbeat(self) -> None:
        from time import perf_counter

        self._solver_started_at = perf_counter()
        if self._solver_heartbeat is not None:
            self._solver_heartbeat.stop()
            self._solver_heartbeat.deleteLater()
        self._solver_heartbeat = QTimer(self)
        self._solver_heartbeat.setInterval(1000)
        self._solver_heartbeat.timeout.connect(self._tick_solver_heartbeat)
        self._solver_heartbeat.start()

    @Slot()
    def _tick_solver_heartbeat(self) -> None:
        from time import perf_counter

        elapsed = int(perf_counter() - self._solver_started_at)
        current = self.result_status.text().split(" · ")[0]
        self.result_status.setText(f"{current} · {elapsed} sn")

    @Slot(str)
    def _on_solver_progress(self, message: str) -> None:
        self.result_status.setText(message)

    def generate(self) -> None:
        if not self.workspace_open:
            return
        if self._is_solver_running():
            QMessageBox.information(
                self,
                tr("msg.solver_running_title"),
                tr("msg.solver_running"),
            )
            return
        self.result_status.setText(tr("result.generating"))
        self.result_status.setObjectName("resultStatusNeutral")
        style = self.result_status.style()
        style.unpolish(self.result_status)
        style.polish(self.result_status)
        self.navigation.setCurrentRow(3)
        self._start_solver_heartbeat()
        thread = QThread(self)
        time_limit = int(self.time_limit_combo.currentData())
        workers = int(self.performance_combo.currentData())
        preferences = QSettings()
        preferences.setValue("solver/time_limit", time_limit)
        preferences.setValue("solver/workers", workers)
        worker = SolverWorker(
            self.project,
            SolverSettings(
                max_time_seconds=time_limit,
                workers=workers,
                stall_seconds=max(10.0, time_limit * 0.2),
            ),
        )
        worker.moveToThread(thread)
        thread.started.connect(worker.run)
        worker.progress.connect(
            self._on_solver_progress,
            Qt.ConnectionType.QueuedConnection,
        )
        worker.completed.connect(
            self._generation_completed,
            Qt.ConnectionType.QueuedConnection,
        )
        worker.failed.connect(
            self._generation_failed,
            Qt.ConnectionType.QueuedConnection,
        )
        worker.finished.connect(thread.quit)
        thread.finished.connect(self._clear_solver_thread)
        self.worker_thread = thread
        self._worker = worker
        self._set_solving(True)
        thread.start()

    @Slot(object)
    def _generation_completed(self, result) -> None:
        self.project.result = result
        self._mark_dirty()
        self._refresh_results()
        self._refresh_action_state()

    @Slot(str)
    def _generation_failed(self, message: str) -> None:
        self.result_status.setText(tr("result.failed"))
        self.result_status.setObjectName("resultStatusError")
        style = self.result_status.style()
        style.unpolish(self.result_status)
        style.polish(self.result_status)
        QMessageBox.critical(self, tr("msg.solver_error_title"), message)

    def _set_language(self, locale: str) -> None:
        set_language(locale)
        index = self.language_combo.findData(current_language())
        self.language_combo.blockSignals(True)
        if index >= 0:
            self.language_combo.setCurrentIndex(index)
        self.language_combo.blockSignals(False)
        self.welcome_view.retranslate_ui()

    def _on_language_changed(self) -> None:
        code = self.language_combo.currentData()
        if code:
            self._set_language(str(code))

    def _sync_language_combo(self) -> None:
        index = self.language_combo.findData(current_language())
        self.language_combo.blockSignals(True)
        if index >= 0:
            self.language_combo.setCurrentIndex(index)
        self.language_combo.blockSignals(False)

    def retranslate_ui(self) -> None:
        global DAY_LABELS
        DAY_LABELS = {day: day_label(day) for day in DAY_LABELS}
        self._sync_language_combo()
        self._refresh_titles()
        if not self.workspace_open:
            self.toolbar_context.setText(tr("app.toolbar_context"))
        self.data_note.setText(tr("data.note"))
        self.brand_mark_label.setText(tr("app.title"))
        self.language_label.setText(tr("language.label"))
        self.new_action.setText(tr("action.new"))
        self.open_action.setText(tr("action.open"))
        self.save_action.setText(tr("action.save"))
        self.generate_action.setText(tr("action.generate"))
        self.new_action.setToolTip(tr("tooltip.new"))
        self.open_action.setToolTip(tr("tooltip.open"))
        self.save_action.setToolTip(tr("tooltip.save"))
        self.generate_action.setToolTip(tr("tooltip.generate"))
        self.brand_product_label.setText(tr("brand.product"))
        self.sidebar_section_label.setText(tr("sidebar.section"))
        self.sidebar_footer_label.setText(tr("sidebar.footer"))
        current_nav = self.navigation.currentRow()
        self.navigation.clear()
        self.navigation.addItems([tr(key) for key in NAV_ITEM_KEYS])
        if 0 <= current_nav < self.navigation.count():
            self.navigation.setCurrentRow(current_nav)
        self.overview_eyebrow.setText(tr("overview.eyebrow"))
        self.overview_title.setText(tr("overview.title"))
        self.overview_subtitle.setText(tr("overview.subtitle"))
        for key, caption in self._stat_captions.items():
            caption.setText(tr(STAT_CAPTION_KEYS[key]))
        self.metadata_title_label.setText(tr("overview.metadata_title"))
        self.metadata_subtitle_label.setText(tr("overview.metadata_subtitle"))
        self.project_name_label.setText(tr("overview.project_name"))
        self.academic_year_label.setText(tr("overview.academic_year"))
        self.academic_year.setPlaceholderText(tr("overview.academic_year_ph"))
        self.academic_year.setToolTip(tr("overview.academic_year_tooltip"))
        self.data_eyebrow.setText(tr("data.eyebrow"))
        self.data_title.setText(tr("data.title"))
        self.data_subtitle.setText(tr("data.subtitle"))
        for index, key in enumerate(SOURCE_TAB_KEYS):
            self._source_tabs.setTabText(index, tr(key))
        for entity_type, buttons in self._entity_buttons.items():
            buttons["add"].setText(tr("action.add"))
            buttons["bulk"].setText(tr("action.bulk"))
            buttons["edit"].setText(tr("action.edit"))
            buttons["delete"].setText(tr("action.delete"))
        self.constraints_eyebrow.setText(tr("constraints.eyebrow"))
        self.constraints_title.setText(tr("constraints.title"))
        self.constraints_intro.setText(tr("constraints.intro"))
        self.constraint_search.setPlaceholderText(tr("constraints.search_ph"))
        category = self.constraint_category_filter.currentData()
        self.constraint_category_filter.blockSignals(True)
        self.constraint_category_filter.clear()
        self.constraint_category_filter.addItem(tr("constraints.all_categories"), "")
        for item in RULE_CATEGORIES:
            self.constraint_category_filter.addItem(item, item)
        restore = self.constraint_category_filter.findData(category)
        if restore >= 0:
            self.constraint_category_filter.setCurrentIndex(restore)
        self.constraint_category_filter.blockSignals(False)
        self._constraint_buttons["add"].setText(tr("constraints.add"))
        self._constraint_buttons["edit"].setText(tr("action.edit"))
        self._constraint_buttons["duplicate"].setText(tr("action.duplicate"))
        self._constraint_buttons["toggle"].setText(tr("action.toggle"))
        self._constraint_buttons["delete"].setText(tr("action.delete"))
        self.constraint_table.setHorizontalHeaderLabels(
            [
                tr("table.rule"),
                tr("table.category"),
                tr("table.level"),
                tr("table.status"),
                tr("table.summary"),
            ]
        )
        self.constraint_detail.setPlaceholderText(tr("constraints.detail_ph"))
        self.result_title.setText(tr("result.title"))
        self.generate_button.setText(
            tr("action.generate" if self.worker_thread is None else "action.stop")
        )
        self.export_action.setText(tr("action.export"))
        self.export_action.setToolTip(tr("tooltip.export"))
        self.time_limit_label.setText(tr("result.time_limit"))
        self.performance_label.setText(tr("result.performance"))
        for index, seconds in enumerate(TIME_LIMITS):
            text = tr("result.seconds", n=seconds) if seconds < 60 else tr("result.minutes", n=seconds // 60)
            self.time_limit_combo.setItemText(index, text)
        for index, (key, _workers) in enumerate(PERFORMANCE_MODES):
            self.performance_combo.setItemText(index, tr(key))
        self.cancel_move_button.setText(tr("action.cancel_move"))
        self.remove_from_schedule_button.setText(tr("action.remove_pool"))
        self._update_schedule_edit_controls()
        self.result_view_label.setText(tr("result.view"))
        view_mode = self.result_view_combo.currentData()
        self.result_view_combo.blockSignals(True)
        self.result_view_combo.clear()
        self.result_view_combo.addItem(tr("result.view_branch"), "branch")
        self.result_view_combo.addItem(tr("result.view_teacher"), "teacher")
        restore_view = self.result_view_combo.findData(view_mode or "branch")
        if restore_view >= 0:
            self.result_view_combo.setCurrentIndex(restore_view)
        self.result_view_combo.blockSignals(False)
        self.unscheduled_title_label.setText(tr("result.unscheduled_title"))
        self.unscheduled_table.setHorizontalHeaderLabels(
            [
                tr("table.unscheduled.lesson"),
                tr("table.unscheduled.branch"),
                tr("table.unscheduled.teacher"),
                tr("table.unscheduled.missing"),
                tr("table.unscheduled.reason"),
            ]
        )
        self.diagnostics_title_label.setText(tr("result.diagnostics_title"))
        self.diagnostics.setPlaceholderText(tr("result.diagnostics_ph"))
        if self.project.result.status == "not_run":
            self.result_status.setText(tr("result.status_not_run"))
        self.welcome_view.retranslate_ui()
        refresh_room_type_labels()
        if self.workspace_open:
            self._set_table_headers()
            self._refresh_action_state()
            self._refresh_constraints()
            self._refresh_results()
            self._show_constraint_detail()

    def _set_table_headers(self) -> None:
        self.teacher_table.setHorizontalHeaderLabels(
            [tr("table.code"), tr("table.teacher")]
        )
        self.branch_table.setHorizontalHeaderLabels(
            [tr("table.branch"), tr("table.grade")]
        )
        self.hour_table.setHorizontalHeaderLabels(
            [tr("table.hour_no"), tr("table.start"), tr("table.end")]
        )
        self.room_table.setHorizontalHeaderLabels(
            [tr("table.room"), tr("table.room_type"), tr("table.capacity")]
        )
        self.lesson_table.setHorizontalHeaderLabels(
            [
                tr("table.code"),
                tr("table.lesson"),
                tr("table.branch"),
                tr("table.teachers"),
                tr("table.weekly_hours"),
                tr("table.block"),
                tr("table.room_type"),
            ]
        )

    def _apply_style(self) -> None:
        application = QApplication.instance()
        if isinstance(application, QApplication):
            apply_application_theme(application)
