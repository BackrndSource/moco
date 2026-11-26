"""Composite motion controls for keyboard, joystick, and drive actions."""

from PyQt5.QtCore import pyqtSignal
from PyQt5.QtWidgets import (
    QHBoxLayout,
    QPushButton,
    QSizePolicy,
    QVBoxLayout,
    QWidget,
)

from .directional_pad import DirectionalPad
from core.robots.motion_logic import MotionControlLogic
from .value_slider import ValueSlider
from .velocity_joystick import VelocityJoystick


class MotionControlWidget(QWidget):
    """Manual directional controls, E-Stop, and speed slider."""

    velocity_command = pyqtSignal(float, float)
    motor_command_requested = pyqtSignal(bool)
    emergency_stop_requested = pyqtSignal()
    motor_state_changed = pyqtSignal(bool)

    # Speed limits for manual control
    MAX_LINEAR_VELOCITY = MotionControlLogic.MAX_LINEAR_VELOCITY
    MAX_ANGULAR_VELOCITY = MotionControlLogic.MAX_ANGULAR_VELOCITY
    DEFAULT_SPEED_PERCENT = MotionControlLogic.DEFAULT_SPEED_PERCENT

    def __init__(
        self,
        parent=None,
        stop_repeat_interval_ms: int = MotionControlLogic.DEFAULT_STOP_REPEAT_INTERVAL_MS,
        logic: MotionControlLogic | None = None,
        joystick_size: int = 96,
        button_height: int = 28,
    ):
        super().__init__(parent)
        self.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Fixed)
        self.joystick_size = joystick_size
        self.button_height = button_height
        self.mouse_joystick = None
        self.directional_pad = None
        self._panel_source = f"panel:{id(self)}"
        self.logic = logic or MotionControlLogic(
            self, stop_repeat_interval_ms=stop_repeat_interval_ms
        )
        self._connect_logic(self.logic)
        self._setup_ui()

    @property
    def linear_velocity(self) -> float:
        return self.logic.velocity[0]

    @property
    def angular_velocity(self) -> float:
        return self.logic.velocity[1]

    @property
    def speed_percent(self) -> int:
        return self.logic.speed_percent

    @property
    def motor_enabled(self) -> bool:
        return self.logic.motor_enabled

    def _setup_ui(self):
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(2)

        # Top row: directional buttons on the left, joystick on the right
        top_row = QHBoxLayout()
        top_row.setSpacing(6)

        self.directional_pad = DirectionalPad()
        self.directional_pad.action_changed.connect(
            lambda action, pressed: self.set_input_action(
                action, self._panel_source, pressed
            )
        )
        top_row.addWidget(self.directional_pad, 2)

        self.mouse_joystick = VelocityJoystick(size=self.joystick_size)
        self.mouse_joystick.setToolTip(
            "Arrastra para controlar el movimiento. El eje Y avanza y el eje X gira."
        )
        self.mouse_joystick.position_changed.connect(self._on_mouse_joystick_position)
        top_row.addWidget(self.mouse_joystick, 3)
        layout.addLayout(top_row)

        self.speed_slider = ValueSlider(
            label="Velocidad",
            minimum=0,
            maximum=100,
            initial_value=self.DEFAULT_SPEED_PERCENT,
            step=1,
            page_step=10,
            tick_interval=10,
            suffix="%",
        )
        self.speed_slider.value_changed.connect(self._on_speed_changed)
        layout.addWidget(self.speed_slider)

        buttons_row = QHBoxLayout()
        buttons_row.setSpacing(5)

        self.motor_toggle = QPushButton("OFF")
        self.motor_toggle.setCheckable(True)
        self.motor_toggle.setFixedHeight(self.button_height)
        self.motor_toggle.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Fixed)
        self.motor_toggle.clicked.connect(
            self.set_motor_enabled
        )
        self._update_motor_style()
        buttons_row.addWidget(self.motor_toggle)

        # Simple stop and emergency stop buttons
        self.stop_btn = QPushButton("STOP")
        self.stop_btn.setFixedHeight(self.button_height)
        self.stop_btn.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Fixed)
        self.stop_btn.setStyleSheet("""
            QPushButton {
                background-color: #252a2b;
                color: #e6e8e8;
                font-weight: bold;
                border: 1px solid #41494b;
                border-radius: 5px;
                padding: 0 6px;
            }
            QPushButton:hover { background-color: #2d3435; }
            QPushButton:pressed, QPushButton[controllerActive="true"] {
                background-color: #285d56;
                border-color: #329586;
            }
        """)
        self.stop_btn.pressed.connect(
            lambda: self.set_input_action("stop", self._panel_source, True)
        )
        self.stop_btn.released.connect(
            lambda: self.set_input_action("stop", self._panel_source, False)
        )
        buttons_row.addWidget(self.stop_btn)

        self.estop_btn = QPushButton("E-STOP")
        self.estop_btn.setFixedHeight(self.button_height)
        self.estop_btn.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Fixed)
        self.estop_btn.setStyleSheet("""
            QPushButton {
                background-color: #342323;
                color: #f0d2d2;
                font-weight: bold;
                border: 1px solid #674040;
                border-radius: 5px;
                padding: 0 6px;
            }
            QPushButton:hover { background-color: #462b2b; }
            QPushButton:pressed, QPushButton[controllerActive="true"] {
                background-color: #612f30;
                border-color: #a05252;
            }
        """)
        self.estop_btn.pressed.connect(self._on_estop)
        self.estop_btn.released.connect(
            lambda: self.set_input_action(
                "emergency_stop", self._panel_source, False
            )
        )
        buttons_row.addWidget(self.estop_btn)
        layout.addLayout(buttons_row)

    def _on_speed_changed(self, value):
        """Handle speed slider changes; value is a percentage from 0 to 100."""
        self.logic.set_speed_percent(value)

    def _on_logic_speed_changed(self, value: int):
        if self.speed_slider.value() == value:
            return
        self.speed_slider.blockSignals(True)
        self.speed_slider.set_value(value)
        self.speed_slider.blockSignals(False)

    def _on_mouse_joystick_position(self, turn: float, forward: float):
        self.logic.set_joystick_input(
            f"{self._panel_source}:mouse", turn, forward
        )

    def _on_logic_velocity_changed(self, linear: float, angular: float):
        self.velocity_command.emit(linear, angular)

    def _on_logic_motor_state_changed(self, enabled: bool):
        self._sync_motor_button(enabled)
        self.motor_state_changed.emit(enabled)

    def _on_direction_state_changed(self, action: str, active: bool):
        direction = {
            "move_forward": "forward",
            "move_backward": "backward",
            "turn_left": "left",
            "turn_right": "right",
        }.get(action)
        if direction:
            self.directional_pad.set_direction_active(direction, active)

    def _connect_logic(self, logic: MotionControlLogic):
        logic.velocity_changed.connect(self._on_logic_velocity_changed)
        logic.motor_command_requested.connect(
            self._on_logic_motor_command_requested
        )
        logic.emergency_stop_requested.connect(
            self._on_logic_emergency_stop_requested
        )
        logic.motor_state_changed.connect(self._on_logic_motor_state_changed)
        logic.direction_state_changed.connect(self._on_direction_state_changed)
        logic.stop_state_changed.connect(self._set_stop_active)
        logic.emergency_stop_state_changed.connect(self._set_estop_active)
        logic.speed_percent_changed.connect(self._on_logic_speed_changed)
        logic.joystick_input_changed.connect(self.set_joystick_position)

    def _disconnect_logic(self, logic: MotionControlLogic):
        connections = (
            (logic.velocity_changed, self._on_logic_velocity_changed),
            (logic.motor_command_requested, self._on_logic_motor_command_requested),
            (logic.emergency_stop_requested, self._on_logic_emergency_stop_requested),
            (logic.motor_state_changed, self._on_logic_motor_state_changed),
            (logic.direction_state_changed, self._on_direction_state_changed),
            (logic.stop_state_changed, self._set_stop_active),
            (logic.emergency_stop_state_changed, self._set_estop_active),
            (logic.speed_percent_changed, self._on_logic_speed_changed),
            (logic.joystick_input_changed, self.set_joystick_position),
        )
        for signal, slot in connections:
            try:
                signal.disconnect(slot)
            except (TypeError, RuntimeError):
                pass

    def set_logic(self, logic: MotionControlLogic):
        """Bind this view to a robot's shared motion state."""
        if not isinstance(logic, MotionControlLogic):
            raise TypeError("MotionControlWidget requires MotionControlLogic")
        if logic is self.logic:
            return
        self.clear_panel_inputs()
        self._disconnect_logic(self.logic)
        self.logic = logic
        self._connect_logic(logic)
        if self.directional_pad is None:
            return
        directions = (
            ("move_forward", "forward"),
            ("move_backward", "backward"),
            ("turn_left", "left"),
            ("turn_right", "right"),
        )
        for action, direction in directions:
            self.directional_pad.set_direction_active(
                direction,
                any(candidate.value == action for candidate in logic.active_actions),
            )
        self._set_stop_active(logic.stop_active)
        self._set_estop_active(logic.emergency_stop_active)
        self._sync_motor_button(logic.motor_enabled)
        self.set_joystick_position(*logic.joystick_input)
        self.speed_slider.blockSignals(True)
        self.speed_slider.set_value(logic.speed_percent)
        self.speed_slider.blockSignals(False)

    def clear_panel_inputs(self):
        self.logic.clear_input_source(self._panel_source)
        self.logic.clear_input_source(f"{self._panel_source}:mouse")

    def _on_logic_motor_command_requested(self, enabled: bool):
        self.motor_command_requested.emit(enabled)

    def _on_logic_emergency_stop_requested(self):
        self.emergency_stop_requested.emit()

    def set_input_action(self, action: str, source: str, pressed: bool):
        return self.logic.set_action(action, source, pressed)

    def set_controller_joystick_input(self, source: str, turn: float, forward: float):
        self.logic.set_joystick_input(source, turn, forward)

    def clear_input_source(self, source: str):
        self.logic.clear_input_source(source)

    def reset(self):
        self.logic.reset()
        self.set_joystick_position(0.0, 0.0)

    def _sync_motor_button(self, enabled: bool):
        self.motor_toggle.setChecked(enabled)
        self._update_motor_style()

    def set_mouse_joystick_enabled(self, enabled: bool):
        self.mouse_joystick.set_mouse_enabled(enabled)
        if not enabled:
            self.mouse_joystick.set_position(0.0, 0.0)
            self.logic.clear_input_source(f"{self._panel_source}:mouse")

    def set_joystick_position(self, turn: float, forward: float):
        self.mouse_joystick.set_position(turn, forward)

    def _set_stop_active(self, active: bool):
        self._set_controller_active(self.stop_btn, active)

    def _set_estop_active(self, active: bool):
        self._set_controller_active(self.estop_btn, active)

    @staticmethod
    def _set_controller_active(button: QPushButton, active: bool):
        button.setProperty("controllerActive", "true" if active else "false")
        button.style().unpolish(button)
        button.style().polish(button)
        button.update()

    def _update_motor_style(self):
        if self.motor_enabled:
            self.motor_toggle.setText("ON")
            self.motor_toggle.setStyleSheet(
                "QPushButton { background-color: #287c70; color: #ffffff; "
                "font-weight: bold; border: 1px solid #369889; "
                "border-radius: 5px; padding: 0 6px; } "
                "QPushButton:hover { background-color: #329586; }"
            )
        else:
            self.motor_toggle.setText("OFF")
            self.motor_toggle.setStyleSheet(
                "QPushButton { background-color: #252a2b; color: #aeb8b8; "
                "font-weight: bold; border: 1px solid #41494b; "
                "border-radius: 5px; padding: 0 6px; } "
                "QPushButton:hover { background-color: #2d3435; }"
            )

    def _on_estop(self):
        self.set_input_action("emergency_stop", self._panel_source, True)

    def set_motor_enabled(self, enabled: bool):
        self.logic.set_motor_enabled(enabled)
        self._sync_motor_button(self.logic.motor_enabled)

