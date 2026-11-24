"""Cards used by the main view to show robots stored in RobotManager."""

from PyQt5.QtCore import Qt
from PyQt5.QtWidgets import QHBoxLayout, QLabel, QPushButton, QSizePolicy, QVBoxLayout

from ui.robot_manager import Robot
from ui.widgets.abstract_card_list import AbstractCardList, CardSelectionMode


class ManagedRobotCard(QPushButton):
    """Card displaying the metadata currently known for one robot."""

    def __init__(self, robot: Robot, parent=None):
        super().__init__(parent)
        self.setObjectName("managedRobotCard")
        self.setMinimumHeight(78)
        self.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Fixed)
        self.setCursor(Qt.PointingHandCursor)
        self.setStyleSheet("""
            QPushButton#managedRobotCard {
                text-align: left;
                background-color: #202526;
                border: 1px solid #3a4042;
                border-radius: 10px;
                padding: 8px;
            }
            QPushButton#managedRobotCard:hover {
                background-color: #272e2f;
                border-color: #53605f;
            }
            QPushButton#managedRobotCard[selected="true"] {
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
        details.setSpacing(5)
        address = QLabel(robot.ip)
        address.setStyleSheet("font-size: 14px; font-weight: 700; color: #f0f3f3;")
        details.addWidget(address)
        device_id = "No disponible" if robot.device_id is None else str(robot.device_id)
        timestamp = "No disponible" if robot.timestamp is None else str(robot.timestamp)
        if robot.open_ports is None:
            ports = "No disponibles"
        elif robot.open_ports:
            ports = ", ".join(str(port) for port in sorted(robot.open_ports))
        else:
            ports = "Ninguno"
        metadata = QLabel(
            f"Device ID: {device_id}    Timestamp: {timestamp}    "
            f"Puertos abiertos: {ports}"
        )
        metadata.setStyleSheet("font-size: 11px; color: #aeb8b8;")
        details.addWidget(metadata)
        layout.addLayout(details, 1)


class ManagedRobotCardList(AbstractCardList[Robot]):
    """Selectable list of robots registered in the shared manager."""

    def __init__(self, column_count: int = 1, parent=None):
        super().__init__(
            "Aún no se han agregado robots al manager.",
            CardSelectionMode.SINGLE,
            allow_empty_selection=True,
            column_count=column_count,
            parent=parent,
        )

    def _item_key(self, item: Robot) -> str:
        return item.ip

    def _create_card(self, item: Robot) -> ManagedRobotCard:
        return ManagedRobotCard(item)
