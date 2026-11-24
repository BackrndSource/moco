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

from ui.widgets.abstract_card_list import (
    AbstractCardList,
    CardSelectionMode,
)


@dataclass(frozen=True)
class DiscoveredRobotItem:
    address: str
    sangamio_open: bool
    ssh_open: bool


class DiscoveredRobotCard(QPushButton):
    """Horizontal network-device card with clear port availability states."""

    activated = pyqtSignal(str)

    def __init__(self, item: DiscoveredRobotItem, sangamio_port: int, parent=None):
        super().__init__(parent)
        self._address = item.address
        self.setObjectName("discoveredRobotCard")
        self.setCheckable(True)
        self.setMinimumHeight(86)
        self.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Fixed)
        self.setCursor(Qt.PointingHandCursor)
        self.setStyleSheet("""
            QPushButton#discoveredRobotCard {
                text-align: left;
                background-color: #202526;
                border: 1px solid #3a4042;
                border-radius: 10px;
                padding: 6px;
            }
            QPushButton#discoveredRobotCard:hover {
                background-color: #272e2f;
                border-color: #53605f;
            }
            QPushButton#discoveredRobotCard[selected="true"] {
                background-color: #203a36;
                border: 1px solid #329586;
            }
        """)

        layout = QHBoxLayout(self)
        layout.setContentsMargins(10, 5, 10, 5)
        layout.setSpacing(13)

        icon = QLabel("R")
        icon.setFixedSize(54, 54)
        icon.setAlignment(Qt.AlignCenter)
        icon.setStyleSheet(
            "background-color: #293c3a; color: #8ed0c4;"
            "border: 1px solid #3b625b; border-radius: 11px;"
            "font-size: 20px; font-weight: 700;"
        )
        layout.addWidget(icon)

        heading = QVBoxLayout()
        heading.setContentsMargins(0, 0, 0, 0)
        heading.setSpacing(4)

        address = QLabel(item.address)
        address.setStyleSheet("font-size: 14px; font-weight: 700; color: #f0f3f3;")
        heading.addWidget(address, 0, Qt.AlignVCenter)

        badge_layout = QHBoxLayout()
        badge_layout.setContentsMargins(0, 0, 0, 0)
        badge_layout.setSpacing(7)
        badge_layout.addWidget(
            self._port_badge(f"SangamIO · {sangamio_port}", item.sangamio_open),
            0,
            Qt.AlignVCenter,
        )
        badge_layout.addWidget(
            self._port_badge("SSH · 22", item.ssh_open), 0, Qt.AlignVCenter
        )
        badge_layout.addStretch(1)
        heading.addLayout(badge_layout)

        layout.addLayout(heading, 1)
        layout.setAlignment(heading, Qt.AlignVCenter)

    @staticmethod
    def _port_badge(label: str, available: bool) -> QLabel:
        badge = QLabel(label)
        badge.setFixedHeight(16)
        if available:
            badge.setStyleSheet(
                "background-color: #24483d; color: #9ce0bd;"
                "border: none; border-radius: 6px;"
                "padding: 0px 6px; font-size: 9px; font-weight: 600;"
            )
        else:
            badge.setStyleSheet(
                "background-color: #303536; color: #969f9f;"
                "border: none; border-radius: 6px;"
                "padding: 0px 6px; font-size: 9px;"
            )
        return badge

    def mouseDoubleClickEvent(self, event):
        super().mouseDoubleClickEvent(event)
        if event.button() == Qt.LeftButton:
            self.activated.emit(self._address)


class DiscoveredRobotCardList(AbstractCardList[DiscoveredRobotItem]):
    """Robot-specific visuals built on shared card-list selection behavior."""

    robot_activated = pyqtSignal(str)

    def __init__(self, sangamio_port: int, column_count: int = 4, parent=None):
        self._sangamio_port = sangamio_port
        super().__init__(
            "Aún no se han encontrado dispositivos.",
            CardSelectionMode.SINGLE,
            allow_empty_selection=True,
            column_count=column_count,
            parent=parent,
        )

    def _item_key(self, item: DiscoveredRobotItem) -> str:
        return item.address

    def _create_card(self, item: DiscoveredRobotItem) -> DiscoveredRobotCard:
        card = DiscoveredRobotCard(item, self._sangamio_port)
        card.activated.connect(self.robot_activated)
        return card
