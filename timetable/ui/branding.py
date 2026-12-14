from __future__ import annotations

import sys
from functools import lru_cache
from pathlib import Path

from PySide6.QtGui import QIcon, QPixmap
from PySide6.QtWidgets import QLabel, QWidget


LOGO_FILENAME = "logo.ico"


def asset_path(name: str) -> Path:
    if getattr(sys, "frozen", False):
        base = Path(getattr(sys, "_MEIPASS", Path(__file__).resolve().parents[1]))
        return base / "timetable" / "ui" / "assets" / name
    return Path(__file__).resolve().parent / "assets" / name


@lru_cache(maxsize=1)
def app_logo_path() -> Path:
    return asset_path(LOGO_FILENAME)


@lru_cache(maxsize=1)
def app_icon() -> QIcon:
    path = app_logo_path()
    if not path.is_file():
        return QIcon()
    return QIcon(str(path))


def logo_pixmap(size: int) -> QPixmap:
    icon = app_icon()
    if icon.isNull():
        return QPixmap()
    pixmap = icon.pixmap(size, size, QIcon.Mode.Normal, QIcon.State.Off)
    if pixmap.isNull():
        return QPixmap()
    return pixmap


def make_logo_label(
    size: int,
    *,
    object_name: str = "appLogo",
    parent: QWidget | None = None,
) -> QLabel:
    label = QLabel(parent)
    label.setObjectName(object_name)
    pixmap = logo_pixmap(size)
    if not pixmap.isNull():
        label.setPixmap(pixmap)
    label.setFixedSize(size, size)
    label.setScaledContents(False)
    return label
