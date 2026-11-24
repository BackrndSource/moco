"""Main Drishti tab showing robots stored in the application manager."""

import ipaddress

from PyQt5.QtWidgets import (
    QGroupBox,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QVBoxLayout,
    QWidget,
)

from ui.robot_manager import RobotManager
from ui.widgets.managed_robot_cards import ManagedRobotCardList
from ui.widgets.theme import DARK_WIDGET_STYLESHEET


class MainWindow(QWidget):
    """Primary tab for reviewing and managing discovered robots."""

    def __init__(self, robot_manager: RobotManager, parent=None):
        super().__init__(parent)
        self.robot_manager = robot_manager
        self.setStyleSheet(DARK_WIDGET_STYLESHEET)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(22, 18, 22, 10)
        layout.setSpacing(10)

        group = QGroupBox("Robots")
        group_layout = QVBoxLayout(group)
        group_layout.setSpacing(10)
        self.status_label = QLabel()
        self.robot_cards = ManagedRobotCardList()
        group_layout.addWidget(self.robot_cards, 1)

        footer = QHBoxLayout()
        self.remove_button = QPushButton("Quitar seleccionado")
        self.remove_button.setEnabled(False)
        self.remove_button.clicked.connect(self._remove_selected)
        footer.addWidget(self.remove_button)
        footer.addStretch()
        footer.addWidget(self.status_label)
        group_layout.addLayout(footer)
        layout.addWidget(group, 1)

        self.robot_cards.selection_changed.connect(self._update_selection)
        self.robot_manager.robots_changed.connect(self._refresh)
        self._refresh(self.robot_manager.robots)

    def _refresh(self, robots):
        selected = tuple(
            key
            for key in self.robot_cards.selected_keys
            if self.robot_manager.get(key) is not None
        )
        self.robot_cards.set_items(
            sorted(robots, key=lambda robot: ipaddress.ip_address(robot.ip)),
            selected_keys=selected,
        )
        self.status_label.setText(f"{len(robots)} dispositivo(s)")
        self._update_selection(self.robot_cards.selected_keys)

    def _update_selection(self, selected_keys=()):
        if not selected_keys:
            selected_keys = self.robot_cards.selected_keys
        self.remove_button.setEnabled(bool(selected_keys))

    def _remove_selected(self):
        selected_keys = self.robot_cards.selected_keys
        if selected_keys:
            self.robot_manager.remove(selected_keys[0])
