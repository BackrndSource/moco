"""Non-selectable cards for the robot's saved Wi-Fi networks."""

from dataclasses import dataclass

from PyQt5.QtCore import Qt, pyqtSignal
from PyQt5.QtWidgets import QHBoxLayout, QLabel, QPushButton, QSizePolicy, QVBoxLayout, QWidget

from ui.theme import set_button_variant
from ui.theme.metrics import SPACE_SM, ZERO_MARGINS
from ui.widgets.cards.abstract_card_list import AbstractCardList, CardSelectionMode


@dataclass(frozen=True)
class WifiNetworkItem:
    index: int
    ssid: str
    priority: int


class WifiNetworkCard(QWidget):
    remove_requested = pyqtSignal(int)

    def __init__(self, item: WifiNetworkItem, parent=None):
        super().__init__(parent)
        self.setObjectName("wifiNetworkCard")
        self.setAttribute(Qt.WA_StyledBackground, True)
        layout = QHBoxLayout(self)
        layout.setContentsMargins(8, 4, 8, 4)
        layout.setSpacing(SPACE_SM)
        details = QVBoxLayout()
        details.setContentsMargins(*ZERO_MARGINS)
        details.setSpacing(0)
        name = QLabel(item.ssid)
        name.setProperty("visualRole", "cardTitle")
        details.addWidget(name)
        priority = QLabel(f"Prioridad: {item.priority}")
        priority.setProperty("visualRole", "cardDetail")
        details.addWidget(priority)
        layout.addLayout(details, 1)
        remove_button = QPushButton("Eliminar")
        remove_button.setProperty("compact", "true")
        set_button_variant(remove_button, "danger")
        remove_button.clicked.connect(lambda: self.remove_requested.emit(item.index))
        layout.addWidget(remove_button)
        self.setMinimumHeight(44)
        self.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Fixed)


class WifiNetworkCardList(AbstractCardList[WifiNetworkItem]):
    remove_requested = pyqtSignal(int)

    def __init__(self, parent=None):
        super().__init__(
            "No hay redes Wi-Fi configuradas.",
            CardSelectionMode.NONE,
            column_count=1,
            sort_key=lambda item: (-item.priority, item.ssid.casefold()),
            parent=parent,
        )

    def _item_key(self, item: WifiNetworkItem) -> str:
        return str(item.index)

    def _create_card(self, item: WifiNetworkItem) -> WifiNetworkCard:
        card = WifiNetworkCard(item)
        card.remove_requested.connect(self.remove_requested)
        return card
