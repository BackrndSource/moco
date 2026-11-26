"""Selectable controller cards and their scrollable list widget."""

from dataclasses import dataclass
from pathlib import Path

from PyQt5.QtCore import Qt
from PyQt5.QtGui import QPixmap
from PyQt5.QtWidgets import (
    QHBoxLayout,
    QLabel,
    QPushButton,
    QSizePolicy,
    QVBoxLayout,
)

from ui.widgets.cards.abstract_card_list import AbstractCardList, CardSelectionMode


@dataclass(frozen=True)
class ControllerCardItem:
    """Display data for one controller card."""

    key: str
    title: str
    subtitle: str | None = None
    image_path: str | Path | None = None
    details: tuple[str, ...] = ()
    status: str | None = None
    status_color: str = "#71d1a3"
    tooltip: str = ""
    detail_tooltips: tuple[str, ...] = ()


class ControllerCard(QPushButton):
    """Compact horizontal controller card with details and status."""

    def __init__(self, item: ControllerCardItem, parent=None):
        super().__init__(parent)
        self.setObjectName("controllerCard")
        self.setCheckable(True)
        self.setMinimumHeight(84)
        self.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Fixed)
        self.setCursor(Qt.PointingHandCursor)
        self.setToolTip(item.tooltip)
        self.setStyleSheet("""
            QPushButton#controllerCard {
                text-align: left;
                background-color: #202526;
                border: 1px solid #3a4042;
                border-radius: 9px;
                padding: 6px;
            }
            QPushButton#controllerCard:hover {
                background-color: #272e2f;
                border-color: #53605f;
            }
            QPushButton#controllerCard[selected="true"] {
                background-color: #203a36;
                border: 1px solid #329586;
            }
        """)

        layout = QHBoxLayout(self)
        layout.setContentsMargins(8, 4, 8, 4)
        layout.setSpacing(11)

        if item.image_path:
            image = QLabel()
            image.setFixedSize(66, 66)
            image.setAlignment(Qt.AlignCenter)
            image.setStyleSheet(
                "background-color: #303738; border-radius: 6px; padding: 2px;"
            )
            pixmap = QPixmap(str(item.image_path))
            if not pixmap.isNull():
                image.setPixmap(
                    pixmap.scaled(62, 62, Qt.KeepAspectRatio, Qt.SmoothTransformation)
                )
            layout.addWidget(image)

        content = QVBoxLayout()
        content.setContentsMargins(0, 0, 0, 0)
        content.setSpacing(5)
        heading = QHBoxLayout()
        heading.setSpacing(8)

        title = QLabel(item.title)
        title.setStyleSheet("font-size: 13px; font-weight: 700; color: #f0f3f3;")
        title.setToolTip(item.tooltip)
        title.setMinimumWidth(0)
        title.setSizePolicy(QSizePolicy.Ignored, QSizePolicy.Fixed)
        heading.addWidget(title, 1)

        if item.status:
            status = QLabel(item.status)
            status.setStyleSheet(
                f"color: {item.status_color}; font-size: 10px; font-weight: 600;"
            )
            heading.addWidget(status, 0, Qt.AlignRight | Qt.AlignVCenter)
        content.addLayout(heading)

        if item.subtitle:
            subtitle = QLabel(item.subtitle)
            subtitle.setStyleSheet("color: #a6afaf; font-size: 10px;")
            subtitle.setMinimumWidth(0)
            subtitle.setSizePolicy(QSizePolicy.Ignored, QSizePolicy.Fixed)
            content.addWidget(subtitle)

        if item.details:
            details = QHBoxLayout()
            details.setSpacing(7)
            for index, detail_text in enumerate(item.details):
                if index:
                    separator = QLabel("·")
                    separator.setStyleSheet("color: #64706f; font-size: 12px;")
                    details.addWidget(separator)
                detail = QLabel(detail_text)
                detail_color = "#8ed0c4" if index == 0 else "#a6afaf"
                detail.setStyleSheet(f"color: {detail_color}; font-size: 11px;")
                if index < len(item.detail_tooltips):
                    detail.setToolTip(item.detail_tooltips[index])
                details.addWidget(detail)
            details.addStretch(1)
            content.addLayout(details)

        layout.addLayout(content, 1)


class ControllerCardList(AbstractCardList[ControllerCardItem]):
    """Controller-specific card list using shared list behavior."""

    def __init__(
        self,
        empty_message: str = "No hay controladores.",
        selection_mode: CardSelectionMode = CardSelectionMode.SINGLE,
        parent=None,
    ):
        super().__init__(empty_message, selection_mode, parent=parent)

    def _item_key(self, item: ControllerCardItem) -> str:
        return item.key

    def _create_card(self, item: ControllerCardItem) -> ControllerCard:
        return ControllerCard(item)
