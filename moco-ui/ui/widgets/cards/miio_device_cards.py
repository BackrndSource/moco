"""Cards for devices discovered using the Miio broadcast protocol."""

from dataclasses import dataclass

from PyQt5.QtCore import Qt, pyqtSignal
from PyQt5.QtWidgets import QHBoxLayout, QLabel, QPushButton, QSizePolicy, QVBoxLayout

from ui.widgets.cards.abstract_card_list import AbstractCardList, CardSelectionMode
from ui.theme.metrics import (
    CARD_MARGINS,
    DISCOVERY_CARD_ICON_SIZE,
    SPACE_MD,
    SPACE_TIGHT,
    ZERO_MARGINS,
)
from ui.theme.layouts import ALIGN_CENTER


@dataclass(frozen=True)
class MiioDeviceItem:
    address: str
    device_id: int
    timestamp: int


class MiioDeviceCard(QPushButton):
    """Horizontal device card with its IP, device ID, and Miio timestamp."""

    activated = pyqtSignal(str)

    def __init__(self, item: MiioDeviceItem, parent=None):
        super().__init__(parent)
        self._address = item.address
        self.setObjectName("miioDeviceCard")
        self.setMinimumHeight(70)
        self.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Fixed)
        self.setCursor(Qt.PointingHandCursor)
        layout = QHBoxLayout(self)
        layout.setContentsMargins(*CARD_MARGINS)
        layout.setSpacing(SPACE_MD)

        icon = QLabel("R")
        icon.setFixedSize(*DISCOVERY_CARD_ICON_SIZE)
        icon.setAlignment(ALIGN_CENTER)
        icon.setProperty("visualRole", "cardIcon")
        layout.addWidget(icon)

        details = QVBoxLayout()
        details.setContentsMargins(*ZERO_MARGINS)
        details.setSpacing(SPACE_TIGHT)
        address = QLabel(item.address)
        address.setProperty("visualRole", "cardTitle")
        details.addWidget(address)
        metadata_id = QLabel(f"Device ID: {item.device_id}")
        metadata_id.setProperty("visualRole", "cardDetail")
        details.addWidget(metadata_id)
        metadata_ts = QLabel(f"Timestamp: {item.timestamp}")
        metadata_ts.setProperty("visualRole", "cardDetail")
        details.addWidget(metadata_ts)
        layout.addLayout(details, 1)

    def mouseDoubleClickEvent(self, event):
        super().mouseDoubleClickEvent(event)
        if event.button() == Qt.LeftButton:
            self.activated.emit(self._address)


class MiioDeviceCardList(AbstractCardList[MiioDeviceItem]):
    """Miio device cards using the shared discovery-list styling and layout."""

    device_activated = pyqtSignal(str)

    def __init__(self, column_count: int = 4, parent=None):
        super().__init__(
            "Aún no se han encontrado dispositivos.",
            CardSelectionMode.SINGLE,
            allow_empty_selection=True,
            column_count=column_count,
            parent=parent,
        )

    def _item_key(self, item: MiioDeviceItem) -> str:
        return item.address

    def _create_card(self, item: MiioDeviceItem) -> MiioDeviceCard:
        card = MiioDeviceCard(item)
        card.activated.connect(self.device_activated)
        return card
