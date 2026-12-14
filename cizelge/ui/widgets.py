from __future__ import annotations

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QComboBox,
    QPushButton,
    QSizePolicy,
    QSpinBox,
    QStyledItemDelegate,
    QWidget,
)


class StandardComboBox(QComboBox):
    """Uygulama genelinde tutarlı genişlik ve açılır liste davranışı."""

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setSizeAdjustPolicy(
            QComboBox.SizeAdjustPolicy.AdjustToMinimumContentsLengthWithIcon
        )
        self.setMinimumContentsLength(14)
        self.setMaxVisibleItems(14)
        self.setSizePolicy(
            QSizePolicy.Policy.Expanding,
            QSizePolicy.Policy.Fixed,
        )
        view = self.view()
        view.setMinimumWidth(220)
        view.setSpacing(2)
        view.setVerticalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAsNeeded)

    def showPopup(self) -> None:
        popup_width = max(self.width(), 240)
        for index in range(self.count()):
            popup_width = max(popup_width, self.fontMetrics().horizontalAdvance(self.itemText(index)) + 48)
        self.view().setMinimumWidth(popup_width)
        super().showPopup()
        popup = self.view().window()
        if popup is not None:
            popup.setMinimumWidth(popup_width)


class FullscreenToggleButton(QPushButton):
    def __init__(self, dialog: QWidget, parent: QWidget | None = None) -> None:
        super().__init__("Tam ekran", parent)
        self._dialog = dialog
        self.setObjectName("compactSecondary")
        self.setCheckable(True)
        self.setToolTip("Tam ekran (F11)")
        self.clicked.connect(self._toggle)

    def sync_state(self) -> None:
        maximized = self._dialog.isMaximized()
        self.blockSignals(True)
        self.setChecked(maximized)
        self.setText("Pencere" if maximized else "Tam ekran")
        self.blockSignals(False)

    def _toggle(self) -> None:
        if self._dialog.isMaximized():
            self._dialog.showNormal()
        else:
            self._dialog.showMaximized()
        self.sync_state()


class WeeklyHoursDelegate(QStyledItemDelegate):
    """Ders listesinde haftalık saat için hızlı spinbox düzenleyici."""

    def __init__(
        self,
        parent: QWidget | None = None,
        *,
        minimum: int = 1,
        maximum: int = 40,
    ) -> None:
        super().__init__(parent)
        self._minimum = minimum
        self._maximum = maximum

    def createEditor(self, parent: QWidget, option, index) -> QWidget:
        editor = QSpinBox(parent)
        editor.setRange(self._minimum, self._maximum)
        editor.setAccelerated(True)
        editor.setAlignment(Qt.AlignmentFlag.AlignCenter)
        editor.setButtonSymbols(QSpinBox.ButtonSymbols.PlusMinus)
        editor.setKeyboardTracking(True)
        return editor

    def setEditorData(self, editor: QSpinBox, index) -> None:
        try:
            value = int(str(index.data(Qt.ItemDataRole.DisplayRole) or "1"))
        except ValueError:
            value = 1
        editor.setValue(max(self._minimum, min(self._maximum, value)))

    def setModelData(self, editor: QSpinBox, model, index) -> None:
        model.setData(index, str(editor.value()), Qt.ItemDataRole.EditRole)
