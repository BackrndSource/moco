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
from ui.theme.layouts import ALIGN_CENTER, ALIGN_RIGHT_CENTER, configure_layout
from ui.theme.metrics import (
    COMPACT_CARD_MARGINS,
    CONTROLLER_CARD_IMAGE_PIXMAP_SIZE,
    CONTROLLER_CARD_IMAGE_SIZE,
    SPACE_CARD,
    SPACE_MD,
    SPACE_SM,
    ZERO_MARGINS,
)


@dataclass(frozen=True)
class ControllerCardItem:
    """Display data for one controller card."""

    key: str
    title: str
    subtitle: str | None = None
    image_path: str | Path | None = None
    details: tuple[str, ...] = ()
    status: str | None = None
    status_tone: str = "success"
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

        layout = QHBoxLayout(self)
        layout.setContentsMargins(*COMPACT_CARD_MARGINS)
        layout.setSpacing(SPACE_MD)

        if item.image_path:
            image = QLabel()
            image.setFixedSize(*CONTROLLER_CARD_IMAGE_SIZE)
            image.setAlignment(ALIGN_CENTER)
            image.setProperty("visualRole", "controllerCardImage")
            pixmap = QPixmap(str(item.image_path))
            if not pixmap.isNull():
                image.setPixmap(
                    pixmap.scaled(
                        *CONTROLLER_CARD_IMAGE_PIXMAP_SIZE,
                        Qt.KeepAspectRatio,
                        Qt.SmoothTransformation,
                    )
                )
            layout.addWidget(image)

        content = QVBoxLayout()
        configure_layout(content, margins=ZERO_MARGINS, spacing=SPACE_SM)
        heading = QHBoxLayout()
        heading.setSpacing(SPACE_CARD)

        title = QLabel(item.title)
        title.setProperty("visualRole", "cardTitle")
        title.setToolTip(item.tooltip)
        title.setMinimumWidth(0)
        title.setSizePolicy(QSizePolicy.Ignored, QSizePolicy.Fixed)
        heading.addWidget(title, 1)

        if item.status:
            status = QLabel(item.status)
            status.setProperty("visualRole", "controllerStatus")
            status.setProperty("statusState", item.status_tone)
            heading.addWidget(status, 0, ALIGN_RIGHT_CENTER)
        content.addLayout(heading)

        if item.subtitle:
            subtitle = QLabel(item.subtitle)
            subtitle.setProperty("visualRole", "cardSubtitle")
            subtitle.setMinimumWidth(0)
            subtitle.setSizePolicy(QSizePolicy.Ignored, QSizePolicy.Fixed)
            content.addWidget(subtitle)

        if item.details:
            details = QHBoxLayout()
            details.setSpacing(SPACE_SM)
            for index, detail_text in enumerate(item.details):
                if index:
                    separator = QLabel("·")
                    separator.setProperty("visualRole", "cardSeparator")
                    details.addWidget(separator)
                detail = QLabel(detail_text)
                detail.setProperty(
                    "visualRole", "cardHighlight" if index == 0 else "cardDetail"
                )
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
