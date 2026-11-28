"""Cards and selection list for discovered robots."""

from dataclasses import dataclass

from PyQt5.QtCore import Qt, pyqtSignal
from PyQt5.QtWidgets import (
    QHBoxLayout,
    QLabel,
    QPushButton,
    QSizePolicy,
    QVBoxLayout,
)

from ui.widgets.cards.abstract_card_list import (
    AbstractCardList,
    CardSelectionMode,
)
from ui.theme.metrics import (
    CARD_MARGINS,
    DISCOVERY_BADGE_HEIGHT,
    DISCOVERY_CARD_ICON_SIZE,
    SPACE_CARD,
    SPACE_MD,
    SPACE_SM,
    ZERO_MARGINS,
)
from ui.theme.layouts import ALIGN_CENTER, ALIGN_VCENTER


@dataclass(frozen=True)
class LanDeviceItem:
    address: str
    sangamio_open: bool
    ssh_open: bool


class LanDeviceCard(QPushButton):
    """Horizontal network-device card with clear port availability states."""

    activated = pyqtSignal(str)

    def __init__(self, item: LanDeviceItem, sangamio_port: int, parent=None):
        super().__init__(parent)
        self._address = item.address
        self.setObjectName("lanDeviceCard")
        self.setCheckable(True)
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

        heading = QVBoxLayout()
        heading.setContentsMargins(*ZERO_MARGINS)
        heading.setSpacing(SPACE_CARD)

        address = QLabel(item.address)
        address.setProperty("visualRole", "cardTitle")
        heading.addWidget(address, 0, ALIGN_VCENTER)

        badge_layout = QHBoxLayout()
        badge_layout.setContentsMargins(*ZERO_MARGINS)
        badge_layout.setSpacing(SPACE_SM)
        badge_layout.addWidget(
            self._port_badge(f"SangamIO · {sangamio_port}", item.sangamio_open),
            0,
            ALIGN_VCENTER,
        )
        badge_layout.addWidget(
            self._port_badge("SSH · 22", item.ssh_open), 0, ALIGN_VCENTER
        )
        badge_layout.addStretch(1)
        heading.addLayout(badge_layout)

        layout.addLayout(heading, 1)
        layout.setAlignment(heading, ALIGN_VCENTER)

    @staticmethod
    def _port_badge(label: str, available: bool) -> QLabel:
        badge = QLabel(label)
        badge.setFixedHeight(DISCOVERY_BADGE_HEIGHT)
        badge.setProperty("visualRole", "cardBadge")
        badge.setProperty("statusState", "success" if available else "neutral")
        return badge

    def mouseDoubleClickEvent(self, event):
        super().mouseDoubleClickEvent(event)
        if event.button() == Qt.LeftButton:
            self.activated.emit(self._address)


class LanDeviceCardList(AbstractCardList[LanDeviceItem]):
    """Robot-specific visuals built on shared card-list selection behavior."""

    device_activated = pyqtSignal(str)

    def __init__(self, sangamio_port: int, column_count: int = 4, parent=None):
        self._sangamio_port = sangamio_port
        super().__init__(
            "Aún no se han encontrado dispositivos.",
            CardSelectionMode.SINGLE,
            allow_empty_selection=True,
            column_count=column_count,
            parent=parent,
        )

    def _item_key(self, item: LanDeviceItem) -> str:
        return item.address

    def _create_card(self, item: LanDeviceItem) -> LanDeviceCard:
        card = LanDeviceCard(item, self._sangamio_port)
        card.activated.connect(self.device_activated)
        return card
