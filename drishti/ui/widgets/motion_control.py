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
from .value_slider import ValueSlider
from .velocity_joystick import VelocityJoystick


class MotionControlWidget(QWidget):
    """Manual directional controls, E-Stop, and speed slider."""

    control_action_changed = pyqtSignal(str, bool)
    joystick_input = pyqtSignal(float, float)

    # Speed limits for manual control
    MAX_LINEAR_VELOCITY = 5.0  # m/s
    MAX_ANGULAR_VELOCITY = 5.0  # rad/s (~57 deg/s)
    DEFAULT_SPEED_PERCENT = 50  # Default slider position (50%)

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Fixed)
        self.linear_velocity = 0.0
        self.angular_velocity = 0.0
        self.speed_percent = self.DEFAULT_SPEED_PERCENT  # 0-100%
        self.motor_enabled = False
        self.mouse_joystick = None
        self.directional_pad = None
        self._setup_ui()

    def _setup_ui(self):
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(2)

        # Top row: directional buttons on the left, joystick on the right
        top_row = QHBoxLayout()
        top_row.setSpacing(8)

        self.directional_pad = DirectionalPad()
        self.directional_pad.action_changed.connect(self.control_action_changed.emit)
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
            lambda enabled: self.control_action_changed.emit("motor_toggle", enabled)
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
            lambda: self.control_action_changed.emit("stop", True)
        )
        self.stop_btn.released.connect(
            lambda: self.control_action_changed.emit("stop", False)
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
            lambda: self.control_action_changed.emit("emergency_stop", False)
        )
        buttons_row.addWidget(self.estop_btn)
        layout.addLayout(buttons_row)

    def _on_speed_changed(self, value):
        """Handle speed slider changes; value is a percentage from 0 to 100."""
        self.speed_percent = value

    def _on_mouse_joystick_position(self, turn: float, forward: float):
        self.joystick_input.emit(turn, forward)

    def set_mouse_joystick_enabled(self, enabled: bool):
        self.mouse_joystick.set_mouse_enabled(enabled)
        if not enabled:
            self.mouse_joystick.set_position(0.0, 0.0)

    def set_joystick_position(self, turn: float, forward: float):
        self.mouse_joystick.set_position(turn, forward)

    def set_direction_active(self, direction: str, active: bool):
        self.directional_pad.set_direction_active(direction, active)

    def set_stop_active(self, active: bool):
        self._set_controller_active(self.stop_btn, active)

    def set_estop_active(self, active: bool):
        self._set_controller_active(self.estop_btn, active)

    @staticmethod
    def _set_controller_active(button: QPushButton, active: bool):
        button.setProperty("controllerActive", "true" if active else "false")
        button.style().unpolish(button)
        button.style().polish(button)
        button.update()

    def _get_linear_speed(self):
        """Get current linear speed based on slider percentage."""
        return self.MAX_LINEAR_VELOCITY * self.speed_percent / 100.0

    def _get_angular_speed(self):
        """Get current angular speed based on slider percentage."""
        return self.MAX_ANGULAR_VELOCITY * self.speed_percent / 100.0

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
        self.linear_velocity = 0.0
        self.angular_velocity = 0.0
        self.control_action_changed.emit("emergency_stop", True)

    def set_motor_enabled(self, enabled: bool):
        self.motor_enabled = enabled
        self.motor_toggle.setChecked(enabled)
        self._update_motor_style()

    def set_velocity(self, linear: float, angular: float):
        self.linear_velocity = linear
        self.angular_velocity = angular
