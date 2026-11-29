"""Cards for devices found through the Sangam UDP discovery protocol."""

from dataclasses import dataclass

from PyQt5.QtCore import Qt, pyqtSignal
from PyQt5.QtWidgets import QHBoxLayout, QLabel, QPushButton, QSizePolicy, QVBoxLayout

from ui.theme.layouts import ALIGN_CENTER
from ui.theme.metrics import (
    CARD_MARGINS,
    DISCOVERY_CARD_ICON_SIZE,
    SPACE_MD,
    SPACE_TIGHT,
    ZERO_MARGINS,
)
from ui.widgets.cards.abstract_card_list import AbstractCardList, CardSelectionMode


@dataclass(frozen=True)
class SangamDeviceItem:
    address: str
    mac: str
    uptime_seconds: int


class SangamDeviceCard(QPushButton):
    """Selectable card showing a Sangam device address, MAC, and uptime."""

    activated = pyqtSignal(str)

    def __init__(self, item: SangamDeviceItem, parent=None):
        super().__init__(parent)
        self._address = item.address
        self.setObjectName("sangamDeviceCard")
        self.setMinimumHeight(70)
        self.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Fixed)
        self.setCursor(Qt.PointingHandCursor)

        layout = QHBoxLayout(self)
        layout.setContentsMargins(*CARD_MARGINS)
        layout.setSpacing(SPACE_MD)
        icon = QLabel("S")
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
        mac = QLabel(f"MAC: {item.mac}")
        mac.setProperty("visualRole", "cardDetail")
        details.addWidget(mac)
        uptime = QLabel(f"Activo: {item.uptime_seconds} s")
        uptime.setProperty("visualRole", "cardDetail")
        details.addWidget(uptime)
        layout.addLayout(details, 1)

    def mouseDoubleClickEvent(self, event):
        super().mouseDoubleClickEvent(event)
        if event.button() == Qt.LeftButton:
            self.activated.emit(self._address)


class SangamDeviceCardList(AbstractCardList[SangamDeviceItem]):
    """Card list with the standard discovery selection behavior."""

    device_activated = pyqtSignal(str)

    def __init__(self, column_count: int = 4, parent=None):
        super().__init__(
            "Aún no se han encontrado dispositivos.",
            CardSelectionMode.SINGLE,
            allow_empty_selection=True,
            column_count=column_count,
            parent=parent,
        )

    def _item_key(self, item: SangamDeviceItem) -> str:
        return item.address

    def _create_card(self, item: SangamDeviceItem) -> SangamDeviceCard:
        card = SangamDeviceCard(item)
        card.activated.connect(self.device_activated)
        return card
