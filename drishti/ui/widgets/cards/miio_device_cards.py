"""Cards for devices discovered using the Miio broadcast protocol."""

from dataclasses import dataclass

from PyQt5.QtCore import Qt, pyqtSignal
from PyQt5.QtWidgets import QHBoxLayout, QLabel, QPushButton, QSizePolicy, QVBoxLayout

from ui.widgets.cards.abstract_card_list import AbstractCardList, CardSelectionMode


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
        self.setStyleSheet("""
            QPushButton#miioDeviceCard {
                text-align: left;
                background-color: #202526;
                border: 1px solid #3a4042;
                border-radius: 10px;
                padding: 6px;
            }
            QPushButton#miioDeviceCard:hover {
                background-color: #272e2f;
                border-color: #53605f;
            }
            QPushButton#miioDeviceCard[selected="true"] {
                background-color: #203a36;
                border: 1px solid #329586;
            }
        """)
        layout = QHBoxLayout(self)
        layout.setContentsMargins(8, 8, 8, 8)
        layout.setSpacing(10)

        icon = QLabel("R")
        icon.setFixedSize(54, 54)
        icon.setAlignment(Qt.AlignCenter)
        icon.setStyleSheet(
            "background-color: #293c3a; color: #8ed0c4;"
            "border: 1px solid #3b625b; border-radius: 11px;"
            "font-size: 20px; font-weight: 700;"
        )
        layout.addWidget(icon)

        details = QVBoxLayout()
        details.setContentsMargins(0, 0, 0, 0)
        details.setSpacing(1)
        address = QLabel(item.address)
        address.setStyleSheet("font-size: 14px; font-weight: 700; color: #f0f3f3;")
        details.addWidget(address)
        metadata_id = QLabel(f"Device ID: {item.device_id}")
        metadata_id.setStyleSheet("font-size: 11px; color: #aeb8b8;")
        details.addWidget(metadata_id)
        metadata_ts = QLabel(f"Timestamp: {item.timestamp}")
        metadata_ts.setStyleSheet("font-size: 11px; color: #aeb8b8;")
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
