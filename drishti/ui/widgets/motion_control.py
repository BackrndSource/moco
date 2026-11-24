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
from .motion_logic import MotionControlLogic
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
    ):
        super().__init__(parent)
        self.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Fixed)
        self.mouse_joystick = None
        self.directional_pad = None
        self.logic = MotionControlLogic(
            self, stop_repeat_interval_ms=stop_repeat_interval_ms
        )
        self.logic.velocity_changed.connect(self._on_logic_velocity_changed)
        self.logic.motor_command_requested.connect(self.motor_command_requested.emit)
        self.logic.emergency_stop_requested.connect(self.emergency_stop_requested.emit)
        self.logic.motor_state_changed.connect(self._on_logic_motor_state_changed)
        self.logic.direction_state_changed.connect(self._on_direction_state_changed)
        self.logic.stop_state_changed.connect(self._set_stop_active)
        self.logic.emergency_stop_state_changed.connect(self._set_estop_active)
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
        top_row.setSpacing(8)

        self.directional_pad = DirectionalPad()
        self.directional_pad.action_changed.connect(
            lambda action, pressed: self.set_input_action(action, "panel", pressed)
        )
        top_row.addWidget(self.directional_pad, 2)

        self.mouse_joystick = VelocityJoystick(size=96)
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
        self.motor_toggle.setFixedHeight(28)
        self.motor_toggle.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Fixed)
        self.motor_toggle.clicked.connect(
            self.set_motor_enabled
        )
        self._update_motor_style()
        buttons_row.addWidget(self.motor_toggle)

        # Simple stop and emergency stop buttons
        self.stop_btn = QPushButton("STOP")
        self.stop_btn.setFixedHeight(28)
        self.stop_btn.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Fixed)
        self.stop_btn.setStyleSheet("""
            QPushButton {
                background-color: #666;
                color: white;
                font-weight: bold;
                border: 2px solid #555;
                border-radius: 4px;
            }
            QPushButton:hover { background-color: #777; }
            QPushButton:pressed, QPushButton[controllerActive="true"] {
                background-color: #999;
                border-color: #bbb;
            }
        """)
        self.stop_btn.pressed.connect(
            lambda: self.set_input_action("stop", "panel", True)
        )
        self.stop_btn.released.connect(
            lambda: self.set_input_action("stop", "panel", False)
        )
        buttons_row.addWidget(self.stop_btn)

        self.estop_btn = QPushButton("E-STOP")
        self.estop_btn.setFixedHeight(28)
        self.estop_btn.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Fixed)
        self.estop_btn.setStyleSheet("""
            QPushButton {
                background-color: #d32f2f;
                color: white;
                font-weight: bold;
                border: 2px solid #b71c1c;
                border-radius: 4px;
            }
            QPushButton:hover { background-color: #f44336; }
            QPushButton:pressed, QPushButton[controllerActive="true"] {
                background-color: #b71c1c;
                border-color: #ff8a80;
            }
        """)
        self.estop_btn.pressed.connect(self._on_estop)
        self.estop_btn.released.connect(
            lambda: self.set_input_action("emergency_stop", "panel", False)
        )
        buttons_row.addWidget(self.estop_btn)
        layout.addLayout(buttons_row)

    def _on_speed_changed(self, value):
        """Handle speed slider changes; value is a percentage from 0 to 100."""
        self.logic.set_speed_percent(value)

    def _on_mouse_joystick_position(self, turn: float, forward: float):
        self.logic.set_joystick_input("mouse", turn, forward)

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
            self.logic.clear_input_source("mouse")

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
                "background-color: #4CAF50; color: white; font-weight: bold; "
                "border: 2px solid #388e3c; border-radius: 4px;"
            )
        else:
            self.motor_toggle.setText("OFF")
            self.motor_toggle.setStyleSheet(
                "background-color: #555; color: #ccc; font-weight: bold; "
                "border: 2px solid #444; border-radius: 4px;"
            )

    def _on_estop(self):
        self.set_input_action("emergency_stop", "panel", True)

    def set_motor_enabled(self, enabled: bool):
        self.logic.set_motor_enabled(enabled)
        self._sync_motor_button(self.logic.motor_enabled)

