"""Main page for live status and control of managed robots."""

import ipaddress

from PyQt5.QtCore import QTimer, pyqtSignal
from PyQt5.QtGui import QKeyEvent
from PyQt5.QtWidgets import (
    QHBoxLayout,
    QLabel,
    QVBoxLayout,
    QWidget,
)

from ui.controllers.models import ControllerAction, JoystickController
from ui.robots import RobotManager
from ui.widgets.managed_robot_cards import ManagedRobotCardList
from ui.widgets.theme import DARK_WIDGET_STYLESHEET


class MainWindow(QWidget):
    """Show managed robots and route selected controllers to their cards."""

    joystick_inputs_changed = pyqtSignal(object)

    def __init__(
        self,
        robot_manager: RobotManager,
        controller_manager,
        parent=None,
    ):
        super().__init__(parent)
        self.robot_manager = robot_manager
        self.controller_manager = controller_manager
        self._keyboard_actions_by_key: dict[int, set[ControllerAction]] = {}
        self._keyboard_action_counts: dict[ControllerAction, int] = {}
        self._active_controller_actions: dict[str, set[ControllerAction]] = {}
        self._latest_joystick_axes: dict[str, dict[str, float]] = {}
        self.setStyleSheet(DARK_WIDGET_STYLESHEET)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(22, 18, 22, 10)
        layout.setSpacing(10)

        header = QHBoxLayout()
        title = QLabel("Robots")
        title.setStyleSheet("font-size: 18px; font-weight: 700; color: #f0f3f3;")
        header.addWidget(title)
        header.addStretch(1)
        self.status_label = QLabel()
        self.status_label.setStyleSheet("color: #aeb8b8;")
        header.addWidget(self.status_label)
        layout.addLayout(header)

        self.robot_cards = ManagedRobotCardList(
            robot_manager, controller_manager
        )
        layout.addWidget(self.robot_cards, 1)

        robot_manager.robots_changed.connect(self._refresh_robots)
        robot_manager.controller_assignments_changed.connect(
            self._on_controller_assignments_changed
        )
        controller_manager.controllers_changed.connect(
            self._refresh_controller_choices
        )
        controller_manager.joystick_axes_changed.connect(
            self._on_joystick_axes_changed
        )
        controller_manager.joystick_controls_changed.connect(
            self._on_joystick_controls_changed
        )

        self._refresh_robots(robot_manager.robots)
        self._refresh_controller_choices()

    def handle_keyboard_event(self, event: QKeyEvent, pressed: bool) -> bool:
        """Apply configured single-key actions to robots assigned the keyboard."""
        if self.controller_manager is None:
            return False
        key = int(event.key())
        if not key or event.isAutoRepeat():
            return False

        if pressed:
            actions = self.controller_manager.keyboard_actions_for_key(key)
            self._keyboard_actions_by_key[key] = actions
            for action in actions:
                count = self._keyboard_action_counts.get(action, 0)
                self._keyboard_action_counts[action] = count + 1
                if count == 0:
                    self._update_controller_action(
                        "system:keyboard", action, True
                    )
            return bool(actions)

        actions = self._keyboard_actions_by_key.pop(key, set())
        for action in actions:
            count = self._keyboard_action_counts.get(action, 0)
            if count <= 1:
                self._keyboard_action_counts.pop(action, None)
                self._update_controller_action(
                    "system:keyboard", action, False
                )
            else:
                self._keyboard_action_counts[action] = count - 1
        return bool(actions)

    def clear_panel_inputs(self):
        """Release mouse and on-panel inputs without dropping assigned controllers."""
        for card in self.robot_cards.cards.values():
            card.motion_control.clear_panel_inputs()

    def clear_keyboard_input(self):
        """Release held keyboard actions after the application loses focus."""
        self._keyboard_actions_by_key.clear()
        self._keyboard_action_counts.clear()
        self._set_controller_actions("system:keyboard", set())

    def _refresh_robots(self, robots):
        robots = tuple(
            sorted(robots, key=lambda robot: ipaddress.ip_address(robot.ip))
        )
        self.robot_cards.set_robots(robots)
        self._clear_unassigned_joystick_state()
        self.status_label.setText(f"{len(robots)} robot(s)")
        for card in self.robot_cards.cards.values():
            for controller_id, actions in self._active_controller_actions.items():
                if controller_id in card.assigned_controller_ids:
                    card.set_controller_actions(controller_id, actions)
            for controller_id, axes in self._latest_joystick_axes.items():
                controller = self.controller_manager.get_controller(controller_id)
                if (
                    isinstance(controller, JoystickController)
                    and controller_id in card.assigned_controller_ids
                ):
                    card.set_controller_axes(controller, axes)
        self._emit_enabled_joysticks()

    def _refresh_controller_choices(self, *_args):
        self.robot_cards.set_robots(self.robot_manager.robots)
        for controller_id in tuple(self._active_controller_actions):
            controller = self.controller_manager.get_controller(controller_id)
            if controller is None or not controller.connected:
                self._active_controller_actions.pop(controller_id, None)
                for card in self.robot_cards.cards.values():
                    card.clear_controller(controller_id)
        for controller_id in tuple(self._latest_joystick_axes):
            controller = self.controller_manager.get_controller(controller_id)
            if controller is None or not controller.connected:
                self._latest_joystick_axes.pop(controller_id, None)
                for card in self.robot_cards.cards.values():
                    card.clear_controller(controller_id)
        self._emit_enabled_joysticks()

    def _on_controller_assignments_changed(self, ip: str, controller_ids):
        self._clear_unassigned_joystick_state()

        def sync_actions():
            card = self.robot_cards.card_for(ip)
            if card is None:
                return
            for controller_id in controller_ids:
                card.set_controller_actions(
                    controller_id,
                    self._active_controller_actions.get(controller_id, set()),
                )
                axes = self._latest_joystick_axes.get(controller_id)
                controller = self.controller_manager.get_controller(controller_id)
                if axes is not None and isinstance(controller, JoystickController):
                    card.set_controller_axes(controller, axes)

        QTimer.singleShot(0, sync_actions)
        self._emit_enabled_joysticks()

    def _clear_unassigned_joystick_state(self):
        assigned = {
            controller_id
            for robot in self.robot_manager.robots
            for controller_id in self.robot_manager.get_controller_ids(robot.ip)
        }
        tracked = set(self._active_controller_actions) | set(
            self._latest_joystick_axes
        )
        for controller_id in tracked - assigned:
            controller = self.controller_manager.get_controller(controller_id)
            if not isinstance(controller, JoystickController):
                continue
            self._active_controller_actions.pop(controller_id, None)
            self._latest_joystick_axes.pop(controller_id, None)
            for card in self.robot_cards.cards.values():
                card.clear_controller(controller_id)

    def _on_joystick_controls_changed(self, controller_id: str, controls):
        controller = self.controller_manager.get_controller(controller_id)
        if not isinstance(controller, JoystickController) or not controller.connected:
            return
        pressed_controls = set(controls)
        actions = {
            action
            for action, bindings in controller.action_bindings.items()
            if any(control in pressed_controls for control in bindings)
        }
        self._set_controller_actions(controller_id, actions)

    def _on_joystick_axes_changed(self, controller_id: str, axes: dict):
        controller = self.controller_manager.get_controller(controller_id)
        if not isinstance(controller, JoystickController) or not controller.connected:
            return
        self._latest_joystick_axes[controller_id] = dict(axes)
        for card in self.robot_cards.cards.values():
            if controller_id in card.assigned_controller_ids:
                card.set_controller_axes(controller, axes)

    def _set_controller_actions(self, controller_id: str, actions):
        actions = set(actions)
        self._active_controller_actions[controller_id] = actions
        for card in self.robot_cards.cards.values():
            if controller_id in card.assigned_controller_ids:
                card.set_controller_actions(controller_id, actions)

    def _update_controller_action(
        self, controller_id: str, action: ControllerAction, pressed: bool
    ):
        actions = set(
            self._active_controller_actions.get(controller_id, set())
        )
        if pressed:
            actions.add(action)
        else:
            actions.discard(action)
        self._set_controller_actions(controller_id, actions)

    def _emit_enabled_joysticks(self):
        self.joystick_inputs_changed.emit(self.enabled_joystick_ids())

    def enabled_joystick_ids(self) -> tuple[str, ...]:
        enabled = set()
        for ip in self.robot_manager.robots:
            for controller_id in self.robot_manager.get_controller_ids(ip.ip):
                controller = self.controller_manager.get_controller(controller_id)
                if (
                    isinstance(controller, JoystickController)
                    and controller.connected
                ):
                    enabled.add(controller_id)
        return tuple(sorted(enabled))
