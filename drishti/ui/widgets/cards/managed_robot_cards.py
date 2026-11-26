"""Live robot cards with per-robot status and motion controls."""

from PyQt5.QtCore import Qt
from PyQt5.QtWidgets import (
    QCheckBox,
    QFrame,
    QGridLayout,
    QHBoxLayout,
    QLabel,
    QMessageBox,
    QPushButton,
    QSizePolicy,
    QVBoxLayout,
    QWidget,
)

from core.controllers.models import (
    ControllerAction,
    ControllerType,
    JoystickController,
)
from core.robots.manager import RobotManager
from core.robots.models import Robot, RobotRuntimeState
from ui.widgets.cards.abstract_card_list import AbstractCardList, CardSelectionMode
from ui.widgets.common.battery_indicator import BatteryIndicator
from ui.widgets.controls.motion_control import MotionControlWidget


class ManagedRobotCard(QFrame):
    """Display and control one robot without owning its network session."""

    def __init__(
        self,
        robot: Robot,
        robot_manager: RobotManager,
        parent=None,
    ):
        super().__init__(parent)
        self.robot = robot
        self.robot_manager = robot_manager
        self._assigned_controller_ids = set(robot_manager.get_controller_ids(robot.ip))
        self._controller_actions: dict[str, set[ControllerAction]] = {}
        self._controller_checks: dict[str, QCheckBox] = {}
        self.setObjectName("managedRobotCard")
        self.setFrameShape(QFrame.StyledPanel)
        self.setFrameShadow(QFrame.Plain)
        self.setLineWidth(1)
        self.setAttribute(Qt.WA_StyledBackground, True)
        self.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Fixed)
        self.setStyleSheet("""
            QFrame#managedRobotCard {
                background-color: #202526;
                border: 1px solid #53605f;
                border-radius: 8px;
            }
            QLabel { color: #e6e8e8; background: transparent; }
            QCheckBox#controllerAssignmentCard {
                background-color: #191c1d;
                color: #d7dede;
                border: 1px solid #3a4042;
                border-radius: 5px;
                padding: 0;
                spacing: 5px;
                font-size: 11px;
            }
            QCheckBox#controllerAssignmentCard:hover {
                background-color: #272e2f;
                border-color: #53605f;
            }
            QCheckBox#controllerAssignmentCard:checked {
                background-color: #203a36;
                border-color: #329586;
            }
            QCheckBox#controllerAssignmentCard::indicator {
                width: 0px;
                height: 0px;
                image: none;
                border: none;
            }
            QPushButton#removeRobotButton {
                background: #252a2b;
                color: #aeb8b8;
                border: 1px solid #41494b;
                border-radius: 5px;
                padding: 0;
                font-size: 15px;
            }
            QPushButton#removeRobotButton:hover {
                background: #3b2525;
                color: #f3c1c1;
                border-color: #704242;
            }
        """)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(8, 6, 8, 6)
        layout.setSpacing(4)

        header = QHBoxLayout()
        header.setSpacing(8)
        address = QLabel(robot.ip)
        address.setStyleSheet("font-size: 14px; font-weight: 700;")
        header.addWidget(address)
        self.ip_label = address

        self.connection_label = QLabel()
        self.connection_label.setAlignment(Qt.AlignCenter)
        self.connection_label.setMinimumWidth(86)
        self.connection_label.setFixedHeight(18)
        header.addWidget(self.connection_label)
        header.addStretch(1)
        self.battery_unknown_label = QLabel("Batería: sin datos")
        self.battery_unknown_label.setStyleSheet("color: #aeb8b8;")
        header.addWidget(self.battery_unknown_label)
        self.battery_indicator = BatteryIndicator(compact=True)
        self.battery_indicator.hide()
        header.addWidget(self.battery_indicator)

        self.remove_button = QPushButton("×")
        self.remove_button.setObjectName("removeRobotButton")
        self.remove_button.setFixedSize(25, 25)
        self.remove_button.setToolTip("Quitar robot del manager")
        self.remove_button.setAccessibleName("Quitar robot del manager")
        self.remove_button.clicked.connect(self._confirm_remove_robot)
        header.addWidget(self.remove_button)
        layout.addLayout(header)

        controller_panel = QWidget()
        controller_panel.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Preferred)
        controller_layout = QVBoxLayout(controller_panel)
        controller_layout.setContentsMargins(0, 0, 0, 0)
        controller_layout.setSpacing(0)
        self.controller_grid_widget = QWidget()
        self.controller_grid = QGridLayout(self.controller_grid_widget)
        self.controller_grid.setContentsMargins(0, 0, 0, 0)
        self.controller_grid.setHorizontalSpacing(5)
        self.controller_grid.setVerticalSpacing(3)
        self.controller_grid.setColumnStretch(0, 1)
        self.controller_grid.setAlignment(Qt.AlignTop)
        controller_layout.addWidget(self.controller_grid_widget, 1, Qt.AlignTop)

        self.motion_control = MotionControlWidget(
            logic=robot_manager.get_motion_logic(robot.ip),
            joystick_size=96,
            button_height=24,
        )
        self.motion_control.setFixedWidth(242)

        controls_row = QHBoxLayout()
        controls_row.setSpacing(10)
        controls_row.addWidget(controller_panel, 1, Qt.AlignTop)
        controls_row.addWidget(self.motion_control, 0, Qt.AlignTop)
        layout.addLayout(controls_row)

        robot_manager.robot_state_changed.connect(self._on_robot_state_changed)
        robot_manager.controller_assignments_changed.connect(
            self._on_controller_assignments_changed
        )
        self.update_state(robot_manager.get_state(robot.ip))

    @property
    def assigned_controller_ids(self) -> frozenset[str]:
        return frozenset(self._assigned_controller_ids)

    def update_state(self, state: RobotRuntimeState | None):
        if state is None:
            self._set_connection_status("Desconectado", "disconnected")
            self.battery_indicator.hide()
            self.battery_unknown_label.show()
            return
        status_text = {
            "connecting": "Conectando…",
            "connected": "Conectado",
            "disconnected": "Sin conexión",
        }.get(state.connection, state.message or "Sin conexión")
        self._set_connection_status(status_text, state.connection)
        self.connection_label.setToolTip(state.message)

        has_battery_data = any(
            value is not None
            for value in (
                state.battery_level,
                state.battery_voltage,
                state.is_charging,
            )
        )
        if has_battery_data:
            self.battery_unknown_label.hide()
            self.battery_indicator.show()
            self.battery_indicator.set_battery(
                state.battery_level,
                state.battery_voltage,
                state.is_charging,
            )
        else:
            self.battery_indicator.hide()
            self.battery_unknown_label.show()

    def update_controllers(self, controllers, assigned_controller_ids=None):
        if assigned_controller_ids is not None:
            self._assigned_controller_ids = set(assigned_controller_ids)
        for index in reversed(range(self.controller_grid.count())):
            item = self.controller_grid.takeAt(index)
            if item.widget() is not None:
                item.widget().deleteLater()
        self._controller_checks.clear()

        available = [
            controller
            for controller in controllers
            if controller.controller_type is ControllerType.KEYBOARD
            or (isinstance(controller, JoystickController) and controller.connected)
        ]
        for index, controller in enumerate(available):
            checkbox = ControllerAssignmentCheckBox(controller.display_name)
            checkbox.setObjectName("controllerAssignmentCard")
            checkbox.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Fixed)
            checkbox.setChecked(controller.id in self._assigned_controller_ids)
            checkbox.setToolTip(controller.display_name)
            checkbox.toggled.connect(
                lambda checked, controller_id=controller.id: (
                    self._set_controller_assigned(controller_id, checked)
                )
            )
            self.controller_grid.addWidget(checkbox, index, 0)
            self._controller_checks[controller.id] = checkbox
        self.controller_grid_widget.setVisible(bool(available))

    def _confirm_remove_robot(self, _checked: bool = False):
        first_confirmation = QMessageBox.question(
            self,
            "Quitar robot",
            f"¿Quitar el robot {self.robot.ip} del manager?",
            QMessageBox.Yes | QMessageBox.No,
            QMessageBox.No,
        )
        if first_confirmation != QMessageBox.Yes:
            return

        second_confirmation = QMessageBox.question(
            self,
            "Confirmar desconexión",
            f"Se cerrará la conexión con {self.robot.ip}. ¿Continuar?",
            QMessageBox.Yes | QMessageBox.No,
            QMessageBox.No,
        )
        if second_confirmation == QMessageBox.Yes:
            self.robot_manager.remove(self.robot.ip)

    def set_controller_actions(self, controller_id: str, actions):
        actions = set(actions)
        previous = self._controller_actions.get(controller_id, set())
        source = f"controller:{controller_id}"
        for action in previous - actions:
            self.motion_control.set_input_action(action, source, False)
        for action in actions - previous:
            self.motion_control.set_input_action(action, source, True)
        if actions:
            self._controller_actions[controller_id] = actions
        else:
            self._controller_actions.pop(controller_id, None)

    def set_controller_axes(self, controller: JoystickController, axes: dict):
        if controller.id not in self._assigned_controller_ids:
            return

        def mapped_value(action_name: str) -> float:
            axis = controller.axis_mapping.get(action_name)
            if axis is None:
                return 0.0
            value = max(-1.0, min(1.0, float(axes.get(axis, 0.0))))
            return -value if action_name in controller.inverted_axes else value

        if controller.axis_mapping.get("speed") is not None:
            self.motion_control.speed_slider.set_value(
                round((mapped_value("speed") + 1.0) * 50.0)
            )
        turns = [mapped_value("turn")]
        if controller.axis_mapping.get("turn_secondary") is not None:
            turns.append(mapped_value("turn_secondary"))
        turn = max(turns, key=abs)
        forward = mapped_value("forward")
        self.motion_control.set_joystick_position(turn, forward)
        self.motion_control.set_controller_joystick_input(
            f"controller:{controller.id}:axes", turn, forward
        )

    def clear_controller(self, controller_id: str):
        self.set_controller_actions(controller_id, ())
        self.motion_control.clear_input_source(f"controller:{controller_id}:axes")

    def _set_controller_assigned(self, controller_id: str, assigned: bool):
        selected = set(self._assigned_controller_ids)
        if assigned:
            selected.add(controller_id)
        else:
            selected.discard(controller_id)
        self.robot_manager.set_controller_ids(self.robot.ip, selected)

    def _on_robot_state_changed(self, ip: str, state):
        if ip == self.robot.ip:
            self.update_state(state)

    def _on_controller_assignments_changed(self, ip: str, controller_ids):
        if ip != self.robot.ip:
            return
        updated = set(controller_ids)
        for controller_id in self._assigned_controller_ids - updated:
            self.clear_controller(controller_id)
        self._assigned_controller_ids = updated
        for controller_id, checkbox in self._controller_checks.items():
            checkbox.blockSignals(True)
            checkbox.setChecked(controller_id in updated)
            checkbox.blockSignals(False)

    def _set_connection_status(self, text: str, state: str):
        colors = {
            "connecting": ("#302d1f", "#e2c56e"),
            "connected": ("#20382c", "#83d6a0"),
            "disconnected": ("#3b2525", "#e59b9b"),
        }
        background, foreground = colors.get(state, colors["disconnected"])
        self.connection_label.setText(text)
        self.connection_label.setStyleSheet(
            f"background-color: {background}; color: {foreground}; "
            "border-radius: 5px; font-size: 10px; font-weight: 600;"
        )


class ControllerAssignmentCheckBox(QCheckBox):
    """Checkbox card whose full background area responds to clicks."""

    def __init__(self, label: str, parent=None):
        super().__init__(parent)
        self.setAccessibleName(label)
        self.setText("")
        self.label = QLabel(label, self)
        self.label.setAlignment(Qt.AlignCenter)
        self.label.setAttribute(Qt.WA_TransparentForMouseEvents, True)
        self.label.setStyleSheet(
            "color: #d7dede; background: transparent; font-size: 11px;"
        )
        self.setMinimumHeight(28)
        label_layout = QHBoxLayout(self)
        label_layout.setContentsMargins(8, 7, 8, 7)
        label_layout.addStretch(1)
        label_layout.addWidget(self.label)
        label_layout.addStretch(1)

    def hitButton(self, position):
        return self.rect().contains(position)


class ManagedRobotCardList(AbstractCardList[Robot]):
    """Scrollable collection that preserves cards as runtime state changes."""

    def __init__(self, robot_manager: RobotManager, controller_manager, parent=None):
        super().__init__(
            "Aún no se han agregado robots al manager.",
            selection_mode=CardSelectionMode.NONE,
            column_count=3,
            parent=parent,
        )
        self.robot_manager = robot_manager
        self.controller_manager = controller_manager
        self._cards_layout.setHorizontalSpacing(6)
        self._cards_layout.setVerticalSpacing(6)
        self.cards = self._cards

    def set_robots(self, robots):
        robots = tuple(robots)
        keys = tuple(robot.ip for robot in robots)
        if tuple(self.cards) != keys:
            self.set_items(robots)

        controllers = self.controller_manager.controllers
        for robot in robots:
            card = self.cards[robot.ip]
            card.update_controllers(
                controllers, self.robot_manager.get_controller_ids(robot.ip)
            )
            card.update_state(self.robot_manager.get_state(robot.ip))

    def _item_key(self, item: Robot) -> str:
        return item.ip

    def _create_card(self, item: Robot) -> ManagedRobotCard:
        return ManagedRobotCard(item, self.robot_manager)

    def card_for(self, ip: str) -> ManagedRobotCard | None:
        return self.cards.get(ip)
