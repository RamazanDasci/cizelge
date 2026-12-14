from __future__ import annotations

from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import (
    QHBoxLayout,
    QLabel,
    QPushButton,
    QSizePolicy,
    QVBoxLayout,
    QWidget,
)

from timetable.i18n import NATIVE_LABELS, PROJECT_LOCALE_CODES, current_language, tr
from timetable.ui.branding import make_logo_label
from timetable.ui.widgets import StandardComboBox


class WelcomeView(QWidget):
    open_project_requested = Signal()
    new_project_requested = Signal()
    sample_requested = Signal()
    language_changed = Signal(str)

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setObjectName("welcomeRoot")
        layout = QVBoxLayout(self)
        layout.setContentsMargins(32, 24, 32, 24)
        layout.addStretch()

        shell = QWidget()
        shell.setObjectName("welcomeShell")
        shell.setMaximumWidth(1020)
        shell.setMinimumHeight(500)
        shell.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Preferred)
        shell_layout = QHBoxLayout(shell)
        shell_layout.setContentsMargins(0, 0, 0, 0)
        shell_layout.setSpacing(0)

        hero = QWidget()
        hero.setObjectName("welcomeHero")
        hero.setMinimumWidth(420)
        hero_layout = QVBoxLayout(hero)
        hero_layout.setContentsMargins(40, 36, 40, 36)
        hero_layout.setSpacing(15)

        brand_row = QHBoxLayout()
        brand_row.setSpacing(12)
        brand_row.addWidget(make_logo_label(52, object_name="welcomeLogo"))
        self.brand_label = QLabel()
        self.brand_label.setObjectName("welcomeBrand")
        brand_row.addWidget(self.brand_label, 1, alignment=Qt.AlignmentFlag.AlignVCenter)
        brand_host = QWidget()
        brand_host.setLayout(brand_row)
        hero_layout.addWidget(brand_host)
        hero_layout.addStretch()

        self.hero_title = QLabel()
        self.hero_title.setObjectName("welcomeHeroTitle")
        self.hero_title.setWordWrap(True)
        hero_layout.addWidget(self.hero_title)

        self.hero_text = QLabel()
        self.hero_text.setObjectName("welcomeHeroText")
        self.hero_text.setWordWrap(True)
        hero_layout.addWidget(self.hero_text)

        self.feature_labels: list[QLabel] = []
        for _ in range(3):
            label = QLabel()
            label.setObjectName("welcomeFeature")
            label.setWordWrap(True)
            hero_layout.addWidget(label)
            self.feature_labels.append(label)
        hero_layout.addStretch()

        self.hero_footer = QLabel()
        self.hero_footer.setObjectName("sidebarFooter")
        hero_layout.addWidget(self.hero_footer)

        card = QWidget()
        card.setObjectName("welcomeCard")
        card_layout = QVBoxLayout(card)
        card_layout.setContentsMargins(42, 36, 42, 36)
        card_layout.setSpacing(14)

        lang_row = QHBoxLayout()
        self.language_label = QLabel()
        self.language_label.setObjectName("cardTitle")
        lang_row.addWidget(self.language_label)
        self.language_combo = StandardComboBox()
        for code in PROJECT_LOCALE_CODES:
            self.language_combo.addItem(NATIVE_LABELS[code], code)
        self.language_combo.currentIndexChanged.connect(self._on_language_changed)
        lang_row.addWidget(self.language_combo, 1)
        card_layout.addLayout(lang_row)
        card_layout.addStretch()

        self.card_eyebrow = QLabel()
        self.card_eyebrow.setObjectName("pageEyebrow")
        card_layout.addWidget(self.card_eyebrow)

        self.card_title = QLabel()
        self.card_title.setObjectName("welcomeTitle")
        self.card_title.setWordWrap(True)
        card_layout.addWidget(self.card_title)

        self.card_subtitle = QLabel()
        self.card_subtitle.setWordWrap(True)
        self.card_subtitle.setObjectName("welcomeSubtitle")
        card_layout.addWidget(self.card_subtitle)

        self.new_button = QPushButton()
        self.new_button.setMinimumHeight(42)
        self.new_button.clicked.connect(self.new_project_requested.emit)
        card_layout.addWidget(self.new_button)

        self.open_button = QPushButton()
        self.open_button.setObjectName("secondaryButton")
        self.open_button.setMinimumHeight(42)
        self.open_button.clicked.connect(self.open_project_requested.emit)
        card_layout.addWidget(self.open_button)

        self.sample_button = QPushButton()
        self.sample_button.setObjectName("ghostButton")
        self.sample_button.clicked.connect(self.sample_requested.emit)
        card_layout.addWidget(self.sample_button)
        card_layout.addStretch()

        shell_layout.addWidget(hero, 5)
        shell_layout.addWidget(card, 6)
        centered = QHBoxLayout()
        centered.addStretch(1)
        centered.addWidget(shell, 20)
        centered.addStretch(1)
        layout.addLayout(centered)
        layout.addStretch()
        self.retranslate_ui()

    def _sync_language_combo(self) -> None:
        index = self.language_combo.findData(current_language())
        self.language_combo.blockSignals(True)
        if index >= 0:
            self.language_combo.setCurrentIndex(index)
        self.language_combo.blockSignals(False)

    def _on_language_changed(self) -> None:
        code = self.language_combo.currentData()
        if code:
            self.language_changed.emit(str(code))

    def retranslate_ui(self) -> None:
        self._sync_language_combo()
        self.brand_label.setText(tr("app.title"))
        self.hero_title.setText(tr("welcome.hero_title"))
        self.hero_text.setText(tr("welcome.hero_text"))
        for index, label in enumerate(self.feature_labels, start=1):
            label.setText(tr(f"welcome.feature{index}"))
        self.hero_footer.setText(tr("welcome.footer"))
        self.language_label.setText(tr("language.label"))
        self.card_eyebrow.setText(tr("welcome.eyebrow"))
        self.card_title.setText(tr("welcome.title"))
        self.card_subtitle.setText(tr("welcome.subtitle"))
        self.new_button.setText(tr("welcome.new_local"))
        self.open_button.setText(tr("welcome.open_saved"))
        self.sample_button.setText(tr("welcome.open_sample"))
