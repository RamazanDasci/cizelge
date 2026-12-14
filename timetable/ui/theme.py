from __future__ import annotations

import sys
from pathlib import Path

from PySide6.QtGui import QColor, QFont, QPalette
from PySide6.QtWidgets import QApplication


COLORS = {
    "navy": "#14302B",
    "navy_hover": "#1F433C",
    "blue": "#0F766E",
    "blue_hover": "#0B5F59",
    "blue_soft": "#E6F4F1",
    "cyan": "#0E7490",
    "background": "#F3F6FA",
    "surface": "#FFFFFF",
    "surface_alt": "#F8FAFC",
    "border": "#D9E2EC",
    "border_strong": "#BCCCDC",
    "text": "#243B53",
    "text_muted": "#627D98",
    "text_soft": "#829AB1",
    "success": "#16815D",
    "success_soft": "#E8F7F1",
    "warning": "#A15C00",
    "warning_soft": "#FFF4DB",
    "danger": "#C0362C",
    "danger_soft": "#FFF0EF",
}


APP_STYLESHEET = """
QWidget {
    color: #243B53;
    font-family: "Segoe UI";
    font-size: 10pt;
}
QMainWindow, QDialog {
    background: #F3F6FA;
}
QLabel {
    background: transparent;
}
QToolTip {
    background: #14302B;
    color: #FFFFFF;
    border: 0;
    padding: 6px 8px;
}

QWidget#sidebar {
    background: #14302B;
    border: 0;
}
QLabel#brandMark {
    color: #FFFFFF;
    font-size: 15pt;
    font-weight: 700;
    padding: 0;
}
QLabel#sidebarLogo, QLabel#welcomeLogo {
    background: transparent;
}
QLabel#brandProduct {
    color: #9FB3C8;
    font-size: 9pt;
}
QLabel#sidebarSection {
    color: #829AB1;
    font-size: 8pt;
    font-weight: 700;
    letter-spacing: 1px;
}
QLabel#sidebarFooter {
    color: #9FB3C8;
    font-size: 8.5pt;
}
QListWidget#sideNavigation {
    background: transparent;
    color: #D9E2EC;
    border: 0;
    outline: 0;
    padding: 0;
}
QListWidget#sideNavigation::item {
    min-height: 24px;
    padding: 11px 14px;
    border-radius: 7px;
    margin: 2px 0;
}
QListWidget#sideNavigation::item:hover {
    background: #1F433C;
    color: #FFFFFF;
}
QListWidget#sideNavigation::item:selected {
    background: #0F766E;
    color: #FFFFFF;
    font-weight: 600;
}

QToolBar#appToolbar {
    background: #FFFFFF;
    border: 0;
    border-bottom: 1px solid #D9E2EC;
    spacing: 4px;
    padding: 6px 12px;
}
QToolBar#appToolbar::separator {
    width: 1px;
    margin: 2px 8px;
    background: #D9E2EC;
}
QToolBar#appToolbar QToolButton {
    background: transparent;
    color: #334E68;
    border: 0;
    border-radius: 6px;
    padding: 5px 10px;
    margin: 0;
    min-height: 0;
    font-weight: 600;
}
QToolBar#appToolbar QLabel#toolbarContext {
    color: #627D98;
    font-size: 9pt;
    padding: 0 8px;
    margin: 0;
}
QToolBar#appToolbar QToolButton:hover {
    background: #E6F4F1;
    color: #0F766E;
}
QToolBar#appToolbar QToolButton:pressed {
    background: #CFEAE4;
}
QToolBar#appToolbar QToolButton:disabled {
    color: #9FB3C8;
}

QWidget#pageRoot {
    background: #F3F6FA;
}
QLabel#pageEyebrow {
    color: #0F766E;
    font-size: 8.5pt;
    font-weight: 700;
    letter-spacing: 1px;
}
QLabel#pageTitle {
    color: #14302B;
    font-size: 23pt;
    font-weight: 700;
}
QLabel#pageSubtitle, QLabel#dialogSubtitle, QLabel#fieldHelp {
    color: #627D98;
    font-size: 9.5pt;
}
QLabel#dialogTitle {
    color: #14302B;
    font-size: 21pt;
    font-weight: 700;
}
QWidget#pageCard, QWidget#constraintDetailCard, QWidget#metadataCard,
QWidget#diagnosticsCard, QWidget#tableCard {
    background: #FFFFFF;
    border: 1px solid #D9E2EC;
    border-radius: 10px;
}
QLabel#cardTitle {
    color: #14302B;
    font-size: 12pt;
    font-weight: 700;
}
QLabel#cardSubtitle {
    color: #627D98;
    font-size: 9pt;
}

QWidget#statCard {
    background: #FFFFFF;
    border: 1px solid #D9E2EC;
    border-radius: 10px;
}
QLabel#statValue {
    color: #14302B;
    font-size: 22pt;
    font-weight: 700;
}
QLabel#statLabel {
    color: #627D98;
    font-size: 9pt;
    font-weight: 600;
}
QLabel#infoBanner {
    background: #EEF7FA;
    color: #285E70;
    border: 1px solid #B8DDE8;
    border-radius: 8px;
    padding: 11px 14px;
}
QLabel#warningBanner {
    background: #FFF4DB;
    color: #7C4A03;
    border: 1px solid #F4D58D;
    border-radius: 8px;
    padding: 11px 14px;
}
QLabel#resultStatusSuccess {
    background: #E8F7F1;
    color: #116149;
    border: 1px solid #A9DDCB;
    border-radius: 8px;
    padding: 10px 13px;
    font-weight: 600;
}
QLabel#resultStatusNeutral {
    background: #F8FAFC;
    color: #526D82;
    border: 1px solid #D9E2EC;
    border-radius: 8px;
    padding: 10px 13px;
}
QLabel#resultStatusError {
    background: #FFF0EF;
    color: #9F2D25;
    border: 1px solid #F1B5B0;
    border-radius: 8px;
    padding: 10px 13px;
    font-weight: 600;
}

QLineEdit, QTextEdit, QPlainTextEdit {
    background: #FFFFFF;
    color: #243B53;
    border: 1px solid #BCCCDC;
    border-radius: 7px;
    padding: 7px 9px;
    selection-background-color: #B5DDD5;
    selection-color: #14302B;
}
QComboBox {
    background: #FFFFFF;
    color: #243B53;
    border: 1px solid #BCCCDC;
    border-radius: 7px;
    padding: 7px 30px 7px 9px;
    min-height: 22px;
    selection-background-color: #B5DDD5;
    selection-color: #14302B;
}
QSpinBox, QTimeEdit {
    background: #FFFFFF;
    color: #243B53;
    border: 1px solid #BCCCDC;
    border-radius: 7px;
    padding: 7px 24px 7px 9px;
    min-height: 22px;
    selection-background-color: #B5DDD5;
    selection-color: #14302B;
}
QLineEdit {
    min-height: 22px;
}
QSpinBox, QTimeEdit {
    min-height: 22px;
}
QLineEdit:hover, QTextEdit:hover, QPlainTextEdit:hover, QComboBox:hover,
QSpinBox:hover, QTimeEdit:hover {
    border-color: #829AB1;
}
QLineEdit:focus, QTextEdit:focus, QPlainTextEdit:focus {
    border: 2px solid #0F766E;
    padding: 6px 8px;
}
QComboBox:focus, QComboBox:on {
    border: 2px solid #0F766E;
    padding: 6px 29px 6px 8px;
}
QSpinBox:focus, QTimeEdit:focus {
    border: 2px solid #0F766E;
    padding: 6px 23px 6px 8px;
}
QLineEdit:disabled, QTextEdit:disabled, QComboBox:disabled,
QSpinBox:disabled, QTimeEdit:disabled {
    background: #F0F4F8;
    color: #829AB1;
    border-color: #D9E2EC;
}
QComboBox::drop-down {
    subcontrol-origin: padding;
    subcontrol-position: center right;
    width: 26px;
    border: 0;
    border-left: 1px solid #D9E2EC;
    border-top-right-radius: 6px;
    border-bottom-right-radius: 6px;
    background: #F8FAFC;
}
QComboBox::drop-down:hover {
    background: #E6F4F1;
}
QSpinBox::up-button, QSpinBox::down-button,
QTimeEdit::up-button, QTimeEdit::down-button {
    subcontrol-origin: border;
    width: 22px;
    border: 0;
    border-left: 1px solid #D9E2EC;
    background: #F8FAFC;
}
QSpinBox::up-button, QTimeEdit::up-button {
    subcontrol-position: top right;
    height: 50%;
    border-top-right-radius: 6px;
}
QSpinBox::down-button, QTimeEdit::down-button {
    subcontrol-position: bottom right;
    height: 50%;
    border-bottom-right-radius: 6px;
}
QSpinBox::up-button:hover, QSpinBox::down-button:hover,
QTimeEdit::up-button:hover, QTimeEdit::down-button:hover {
    background: #E6F4F1;
}
QComboBox QAbstractItemView {
    background: #FFFFFF;
    color: #243B53;
    border: 1px solid #BCCCDC;
    border-radius: 7px;
    outline: 0;
    padding: 4px 2px;
    selection-background-color: #E6F4F1;
    selection-color: #0B4F49;
}
QComboBox QAbstractItemView::item {
    min-height: 28px;
    padding: 4px 10px;
    border-radius: 4px;
}
QComboBox QAbstractItemView::item:hover {
    background: #F0F4F8;
}
QComboBox QAbstractItemView::item:selected {
    background: #E6F4F1;
    color: #0B4F49;
}

QTableWidget#bulkGrid {
    background: #FFFFFF;
    border: 1px solid #D9E2EC;
    border-radius: 8px;
    gridline-color: #EEF2F7;
}
QTableWidget#bulkGrid::item {
    padding: 4px 8px;
}
QTableWidget#bulkGrid::item:selected {
    background: #E6F4F1;
    color: #0B4F49;
}

QPushButton {
    background: #0F766E;
    color: #FFFFFF;
    border: 1px solid #0F766E;
    border-radius: 7px;
    padding: 8px 15px;
    min-height: 20px;
    font-weight: 600;
}
QPushButton:hover {
    background: #0B5F59;
    border-color: #0B5F59;
}
QPushButton:pressed {
    background: #084C47;
    border-color: #084C47;
}
QPushButton:disabled {
    background: #D9E2EC;
    color: #829AB1;
    border-color: #D9E2EC;
}
QPushButton#secondaryButton, QPushButton#compactSecondary {
    background: #FFFFFF;
    color: #0F766E;
    border: 1px solid #8FCBC1;
}
QPushButton#secondaryButton:hover, QPushButton#compactSecondary:hover {
    background: #E6F4F1;
    border-color: #0F766E;
}
QPushButton#compactSecondary {
    padding: 3px 10px;
    min-height: 0;
    font-size: 9pt;
}
QPushButton#ghostButton {
    background: transparent;
    color: #486581;
    border: 1px solid transparent;
}
QPushButton#ghostButton:hover {
    background: #F0F4F8;
    color: #14302B;
}
QPushButton#dangerButton {
    background: #FFFFFF;
    color: #C0362C;
    border: 1px solid #E9AAA5;
}
QPushButton#dangerButton:hover {
    background: #FFF0EF;
    border-color: #C0362C;
}
QDialogButtonBox QPushButton#secondaryButton {
    background: #FFFFFF;
    color: #0F766E;
    border: 1px solid #8FCBC1;
}
QDialogButtonBox QPushButton#secondaryButton:hover {
    background: #E6F4F1;
    border-color: #0F766E;
}

QTabWidget::pane {
    background: #FFFFFF;
    border: 1px solid #D9E2EC;
    border-radius: 8px;
    top: -1px;
}
QTabBar::tab {
    background: transparent;
    color: #627D98;
    padding: 10px 16px;
    margin-right: 2px;
    border-bottom: 2px solid transparent;
    font-weight: 600;
}
QTabBar::tab:hover {
    color: #0F766E;
    background: #F8FAFC;
}
QTabBar::tab:selected {
    color: #0F766E;
    border-bottom: 2px solid #0F766E;
    background: #FFFFFF;
}

QTableWidget, QListWidget {
    background: #FFFFFF;
    alternate-background-color: #F8FAFC;
    border: 1px solid #D9E2EC;
    border-radius: 7px;
    gridline-color: #E7EDF3;
    outline: 0;
}
QTableWidget::item {
    padding: 7px;
}
QTableWidget::item:editable:enabled {
    background: #FFFDF5;
}
QTableWidget::item:selected, QListWidget::item:selected {
    background: #E6F4F1;
    color: #0B4F49;
}
QListWidget::item {
    padding: 6px 8px;
}
QListWidget::item:hover {
    background: #F0F4F8;
}
QHeaderView::section {
    background: #F0F4F8;
    color: #334E68;
    border: 0;
    border-right: 1px solid #D9E2EC;
    border-bottom: 1px solid #D9E2EC;
    padding: 9px 8px;
    font-weight: 700;
}

QGroupBox {
    background: #FFFFFF;
    border: 1px solid #D9E2EC;
    border-radius: 9px;
    margin-top: 14px;
    padding: 15px 12px 12px 12px;
    font-weight: 600;
    color: #334E68;
}
QGroupBox::title {
    subcontrol-origin: margin;
    subcontrol-position: top left;
    left: 12px;
    padding: 0 6px;
    background: #FFFFFF;
    color: #334E68;
}
QLabel#ruleInfo {
    background: #E6F4F1;
    border: 1px solid #B5DDD5;
    border-radius: 8px;
    padding: 12px 14px;
    color: #0B4F49;
}
QLabel#emptyRuleState {
    background: #F8FAFC;
    border: 1px dashed #BCCCDC;
    border-radius: 8px;
    padding: 28px;
    color: #627D98;
}
QLabel#constraintDetailTitle {
    color: #14302B;
    font-size: 14pt;
    font-weight: 700;
}

QWidget#welcomeRoot {
    background: #EDF2F7;
}
QWidget#welcomeShell {
    background: #FFFFFF;
    border: 1px solid #D9E2EC;
    border-radius: 16px;
}
QWidget#welcomeHero {
    background: #14302B;
    border-top-left-radius: 15px;
    border-bottom-left-radius: 15px;
}
QLabel#welcomeBrand {
    color: #FFFFFF;
    font-size: 23pt;
    font-weight: 700;
}
QLabel#welcomeHeroTitle {
    color: #FFFFFF;
    font-size: 20pt;
    font-weight: 700;
}
QLabel#welcomeHeroText {
    color: #BCCCDC;
    font-size: 10.5pt;
}
QLabel#welcomeFeature {
    color: #D9E2EC;
    font-size: 10pt;
    padding: 5px 0;
}
QLabel#welcomeTitle {
    color: #14302B;
    font-size: 20pt;
    font-weight: 700;
}
QLabel#welcomeSubtitle {
    color: #627D98;
    font-size: 10pt;
}
QCheckBox {
    spacing: 7px;
}

QScrollArea {
    background: transparent;
    border: 0;
}
QScrollArea > QWidget > QWidget {
    background: transparent;
}
QScrollBar:vertical {
    background: transparent;
    width: 10px;
    margin: 2px;
}
QScrollBar::handle:vertical {
    background: #BCCCDC;
    border-radius: 4px;
    min-height: 28px;
}
QScrollBar::handle:vertical:hover {
    background: #9FB3C8;
}
QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical,
QScrollBar::add-page:vertical, QScrollBar::sub-page:vertical {
    height: 0;
    background: transparent;
}
QSplitter::handle {
    background: #F3F6FA;
}
QSplitter::handle:horizontal {
    width: 8px;
}
QStatusBar {
    background: #FFFFFF;
    color: #627D98;
    border-top: 1px solid #D9E2EC;
}
"""


def _asset_url(name: str) -> str:
    if getattr(sys, "frozen", False):
        base = Path(getattr(sys, "_MEIPASS", Path(__file__).resolve().parent))
        path = base / "timetable" / "ui" / "assets" / name
    else:
        path = Path(__file__).resolve().parent / "assets" / name
    return path.as_posix()


def build_stylesheet() -> str:
    chevron_down = _asset_url("chevron-down.svg")
    chevron_up = _asset_url("chevron-up.svg")
    arrow_rules = f"""
QComboBox::down-arrow {{
    width: 12px;
    height: 12px;
    image: url({chevron_down});
}}
QSpinBox::up-arrow, QTimeEdit::up-arrow {{
    width: 10px;
    height: 10px;
    image: url({chevron_up});
}}
QSpinBox::down-arrow, QTimeEdit::down-arrow {{
    width: 10px;
    height: 10px;
    image: url({chevron_down});
}}
"""
    return APP_STYLESHEET + arrow_rules


def apply_application_theme(application: QApplication) -> None:
    application.setStyle("Fusion")
    application.setFont(QFont("Segoe UI", 10))

    palette = QPalette()
    palette.setColor(QPalette.ColorRole.Window, QColor(COLORS["background"]))
    palette.setColor(QPalette.ColorRole.WindowText, QColor(COLORS["text"]))
    palette.setColor(QPalette.ColorRole.Base, QColor(COLORS["surface"]))
    palette.setColor(QPalette.ColorRole.AlternateBase, QColor(COLORS["surface_alt"]))
    palette.setColor(QPalette.ColorRole.Text, QColor(COLORS["text"]))
    palette.setColor(QPalette.ColorRole.Button, QColor(COLORS["surface"]))
    palette.setColor(QPalette.ColorRole.ButtonText, QColor(COLORS["text"]))
    palette.setColor(QPalette.ColorRole.Highlight, QColor(COLORS["blue_soft"]))
    palette.setColor(QPalette.ColorRole.HighlightedText, QColor("#0B4F49"))
    palette.setColor(QPalette.ColorRole.PlaceholderText, QColor(COLORS["text_soft"]))
    application.setPalette(palette)
    application.setStyleSheet(build_stylesheet())
