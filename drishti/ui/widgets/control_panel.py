"""
Control panel widget for Drishti robot visualization.

Provides UI controls organized in collapsible groups:
- Motion Control (drive, e-stop)
- Cleaning Systems (vacuum, brushes, water pump)
- Sensors (lidar, cliff IR)
- System (LED, dustbox status)
- Calibration (IMU, compass)
- Power Management (MCU, charger, main board)
"""

from PyQt5.QtWidgets import (
    QWidget,
    QVBoxLayout,
    QHBoxLayout,
    QLabel,
    QSlider,
    QPushButton,
    QGridLayout,
    QSpinBox,
    QScrollArea,
    QSizePolicy,
)
from PyQt5.QtCore import Qt, pyqtSignal, QTimer

from .collapsible_group import CollapsibleGroup
from .compact_actuator import CompactActuatorRow
from .value_slider import ValueSlider
from .velocity_joystick import VelocityJoystick


class LidarControl(QWidget):
    """Widget for lidar control with toggle button and packet count."""

    lidar_toggled = pyqtSignal(bool)

    def __init__(self, parent=None):
        super().__init__(parent)
        self.enabled = False
        self._setup_ui()

    def _setup_ui(self):
        layout = QHBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(8)

        title = QLabel("Lidar")
        title.setStyleSheet("color: #aaa;")
        layout.addWidget(title)

        self.toggle_btn = QPushButton("OFF")
        self.toggle_btn.setCheckable(True)
        self.toggle_btn.setFixedWidth(45)
        self.toggle_btn.clicked.connect(self._on_toggle)
        self._update_toggle_style()
        layout.addWidget(self.toggle_btn)

        layout.addStretch()

    def _on_toggle(self):
        self.enabled = self.toggle_btn.isChecked()
        self._update_toggle_style()
        self.lidar_toggled.emit(self.enabled)

    def _update_toggle_style(self):
        if self.enabled:
            self.toggle_btn.setText("ON")
            self.toggle_btn.setStyleSheet(
                "background-color: #4CAF50; color: white; font-weight: bold;"
            )
        else:
            self.toggle_btn.setText("OFF")
            self.toggle_btn.setStyleSheet("background-color: #555; color: #ccc;")

    def set_enabled(self, enabled: bool):
        self.enabled = enabled
        self.toggle_btn.setChecked(enabled)
        self._update_toggle_style()

    def _on_timeout(self):
        self.status_dot.setStyleSheet("background-color: #555; border-radius: 5px;")


class LEDControl(QWidget):
    """LED mode control."""

    command_changed = pyqtSignal(int)

    def __init__(self, parent=None):
        super().__init__(parent)
        self._setup_ui()

    def _setup_ui(self):
        layout = QHBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(8)

        title = QLabel("LED")
        title.setStyleSheet("color: #aaa;")
        layout.addWidget(title)

        self.spinbox = QSpinBox()
        self.spinbox.setRange(0, 20)
        self.spinbox.setFixedWidth(50)
        self.spinbox.setFocusPolicy(Qt.ClickFocus)
        self.spinbox.setStyleSheet(
            "QSpinBox { background-color: #3a3a3a; color: #e0e0e0; border: 1px solid #555; }"
        )
        layout.addWidget(self.spinbox)

        self.send_btn = QPushButton("Set")
        self.send_btn.setFixedWidth(35)
        self.send_btn.setStyleSheet("background-color: #555; color: #e0e0e0;")
        self.send_btn.clicked.connect(
            lambda: self.command_changed.emit(self.spinbox.value())
        )
        layout.addWidget(self.send_btn)

        hint = QLabel("0=Off 1=Blue 7=Red")
        hint.setStyleSheet("color: #666; font-size: 8px;")
        layout.addWidget(hint)

        layout.addStretch()


class PowerControl(QWidget):
    """Power management controls."""

    command_requested = pyqtSignal(dict)

    def __init__(self, parent=None):
        super().__init__(parent)
        self._setup_ui()

    def _setup_ui(self):
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(4)

        btn_style = "background-color: #555; color: #e0e0e0; padding: 3px 6px;"
        btn_warn = "background-color: #8B4513; color: #e0e0e0; padding: 3px 6px;"

        # MCU row
        mcu_row = QHBoxLayout()
        mcu_label = QLabel("MCU")
        mcu_label.setStyleSheet("color: #aaa;")
        mcu_label.setFixedWidth(45)
        mcu_row.addWidget(mcu_label)

        mcu_wake = QPushButton("Wake")
        mcu_wake.setStyleSheet(btn_style)
        mcu_wake.clicked.connect(lambda: self._send("mcu", "Enable"))
        mcu_row.addWidget(mcu_wake)

        mcu_sleep = QPushButton("Sleep")
        mcu_sleep.setStyleSheet(btn_style)
        mcu_sleep.clicked.connect(lambda: self._send("mcu", "Disable"))
        mcu_row.addWidget(mcu_sleep)

        mcu_reset = QPushButton("Rst Err")
        mcu_reset.setStyleSheet(btn_style)
        mcu_reset.clicked.connect(lambda: self._send("mcu", "Reset"))
        mcu_row.addWidget(mcu_reset)

        layout.addLayout(mcu_row)

        # Charger row
        charger_row = QHBoxLayout()
        charger_label = QLabel("Charger")
        charger_label.setStyleSheet("color: #aaa;")
        charger_label.setFixedWidth(45)
        charger_row.addWidget(charger_label)

        charger_on = QPushButton("ON")
        charger_on.setStyleSheet(btn_style)
        charger_on.clicked.connect(lambda: self._send("charger", "Enable"))
        charger_row.addWidget(charger_on)

        charger_off = QPushButton("OFF")
        charger_off.setStyleSheet(btn_style)
        charger_off.clicked.connect(lambda: self._send("charger", "Disable"))
        charger_row.addWidget(charger_off)

        charger_row.addStretch()
        layout.addLayout(charger_row)

        # Board row
        board_row = QHBoxLayout()
        board_label = QLabel("Board")
        board_label.setStyleSheet("color: #aaa;")
        board_label.setFixedWidth(45)
        board_row.addWidget(board_label)

        board_on = QPushButton("ON")
        board_on.setStyleSheet(btn_style)
        board_on.clicked.connect(lambda: self._send("main_board", "Enable"))
        board_row.addWidget(board_on)

        board_off = QPushButton("OFF")
        board_off.setStyleSheet(btn_warn)
        board_off.clicked.connect(lambda: self._send("main_board", "Disable"))
        board_row.addWidget(board_off)

        board_restart = QPushButton("Restart")
        board_restart.setStyleSheet(btn_warn)
        board_restart.clicked.connect(lambda: self._send("main_board", "Reset"))
        board_row.addWidget(board_restart)

        layout.addLayout(board_row)

        # Warning
        warn = QLabel("OFF/Restart terminates daemon!")
        warn.setStyleSheet("color: #ff6b6b; font-size: 8px;")
        layout.addWidget(warn)

    def _send(self, component_id: str, action_type: str):
        self.command_requested.emit(
            {
                "type": "ComponentControl",
                "id": component_id,
                "action": {"type": action_type},
            }
        )


class DriveControl(QWidget):
    """Manual directional controls, E-Stop, and speed slider."""

    control_action_changed = pyqtSignal(str, bool)
    joystick_input = pyqtSignal(float, float)

    # Speed limits for manual control
    MAX_LINEAR_VELOCITY = 5.0  # m/s
    MAX_ANGULAR_VELOCITY = 5.0  # rad/s (~57 deg/s)
    DEFAULT_SPEED_PERCENT = 50  # Default slider position (50%)

    def __init__(self, parent=None):
        super().__init__(parent)
        self.linear_velocity = 0.0
        self.angular_velocity = 0.0
        self.speed_percent = self.DEFAULT_SPEED_PERCENT  # 0-100%
        self.motor_enabled = False
        self.mouse_joystick = None
        self._setup_ui()

    def _setup_ui(self):
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(6)

        # Top row: directional buttons on the left, joystick on the right
        top_row = QHBoxLayout()
        top_row.setSpacing(6)

        # Arrow buttons grid (left side)
        arrow_widget = QWidget()
        grid = QGridLayout(arrow_widget)
        grid.setSpacing(2)
        grid.setContentsMargins(0, 0, 0, 0)

        btn_style = """
            QPushButton {
                background-color: #555;
                color: #e0e0e0;
                border: none;
                border-radius: 3px;
            }
            QPushButton:hover { background-color: #666; }
            QPushButton:pressed { background-color: #4CAF50; }
        """

        self.btn_forward = QPushButton("▲")
        self.btn_forward.setFixedSize(36, 36)
        self.btn_forward.setStyleSheet(btn_style)
        self.btn_forward.pressed.connect(
            lambda: self.control_action_changed.emit("move_forward", True)
        )
        self.btn_forward.released.connect(
            lambda: self.control_action_changed.emit("move_forward", False)
        )
        grid.addWidget(self.btn_forward, 0, 1)

        self.btn_left = QPushButton("◀")
        self.btn_left.setFixedSize(36, 36)
        self.btn_left.setStyleSheet(btn_style)
        self.btn_left.pressed.connect(
            lambda: self.control_action_changed.emit("turn_left", True)
        )
        self.btn_left.released.connect(
            lambda: self.control_action_changed.emit("turn_left", False)
        )
        grid.addWidget(self.btn_left, 1, 0)

        self.btn_backward = QPushButton("▼")
        self.btn_backward.setFixedSize(36, 36)
        self.btn_backward.setStyleSheet(btn_style)
        self.btn_backward.pressed.connect(
            lambda: self.control_action_changed.emit("move_backward", True)
        )
        self.btn_backward.released.connect(
            lambda: self.control_action_changed.emit("move_backward", False)
        )
        grid.addWidget(self.btn_backward, 1, 1)

        self.btn_right = QPushButton("▶")
        self.btn_right.setFixedSize(36, 36)
        self.btn_right.setStyleSheet(btn_style)
        self.btn_right.pressed.connect(
            lambda: self.control_action_changed.emit("turn_right", True)
        )
        self.btn_right.released.connect(
            lambda: self.control_action_changed.emit("turn_right", False)
        )
        grid.addWidget(self.btn_right, 1, 2)

        top_row.addWidget(arrow_widget, 0, Qt.AlignVCenter)

        self.mouse_joystick = VelocityJoystick(size=104)
        self.mouse_joystick.setToolTip(
            "Arrastra para controlar el movimiento. El eje Y avanza y el eje X gira."
        )
        self.mouse_joystick.position_changed.connect(self._on_mouse_joystick_position)
        top_row.addWidget(self.mouse_joystick, 0, Qt.AlignVCenter)
        top_row.addStretch()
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
        button = {
            "forward": self.btn_forward,
            "backward": self.btn_backward,
            "left": self.btn_left,
            "right": self.btn_right,
        }.get(direction)
        if button is not None:
            button.setDown(active)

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


class ControlPanel(QWidget):
    """Control panel with collapsible groups."""

    command_requested = pyqtSignal(dict)
    action_requested = pyqtSignal(str, bool)
    joystick_input = pyqtSignal(float, float)

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setFixedWidth(250)
        self._setup_ui()

    def _setup_ui(self):
        main_layout = QVBoxLayout(self)
        main_layout.setContentsMargins(0, 0, 0, 0)
        main_layout.setSpacing(0)

        # Scroll area
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        scroll.setVerticalScrollBarPolicy(Qt.ScrollBarAsNeeded)
        scroll.setStyleSheet("""
            QScrollArea { border: none; background-color: transparent; }
            QScrollBar:vertical { background-color: #3a3a3a; width: 8px; }
            QScrollBar::handle:vertical { background-color: #555; border-radius: 4px; min-height: 20px; }
            QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical { height: 0; }
        """)

        content = QWidget()
        content.setFixedWidth(242)
        layout = QVBoxLayout(content)
        layout.setContentsMargins(5, 5, 5, 5)
        layout.setSpacing(6)

        # === Motion Control (TOP) ===
        self.motion_group = CollapsibleGroup("Motion Control")
        self.drive_control = DriveControl()
        self.drive_control.control_action_changed.connect(self.action_requested.emit)
        self.drive_control.joystick_input.connect(self.joystick_input.emit)
        self.motion_group.add_widget(self.drive_control)
        layout.addWidget(self.motion_group)

        # === Cleaning Systems ===
        self.cleaning_group = CollapsibleGroup("Cleaning Systems")
        self.actuator_row = CompactActuatorRow()
        self.actuator_row.command_changed.connect(self._on_actuator_command)
        self.cleaning_group.add_widget(self.actuator_row)
        layout.addWidget(self.cleaning_group)

        # === Sensors ===
        self.sensors_group = CollapsibleGroup("Sensors")
        self.lidar_control = LidarControl()
        self.lidar_control.lidar_toggled.connect(self._on_lidar_toggled)
        self.sensors_group.add_widget(self.lidar_control)
        layout.addWidget(self.sensors_group)

        # === System ===
        self.system_group = CollapsibleGroup("System")
        self.led_ctrl = LEDControl()
        self.led_ctrl.command_changed.connect(self._on_led_command)
        self.system_group.add_widget(self.led_ctrl)
        layout.addWidget(self.system_group)

        # === Power Management ===
        self.power_group = CollapsibleGroup("Power Management")
        self.power_control = PowerControl()
        self.power_control.command_requested.connect(self._forward_command)
        self.power_group.add_widget(self.power_control)
        layout.addWidget(self.power_group)

        layout.addStretch()
        scroll.setWidget(content)
        main_layout.addWidget(scroll)

    def _on_actuator_command(self, actuator_id: str, speed: int):
        component_id = "main_brush" if actuator_id == "brush" else actuator_id
        if speed > 0:
            cmd = {
                "type": "ComponentControl",
                "id": component_id,
                "action": {"type": "Configure", "config": {"speed": {"U8": speed}}},
            }
        else:
            cmd = {
                "type": "ComponentControl",
                "id": component_id,
                "action": {"type": "Disable"},
            }
        self.command_requested.emit(cmd)

    def _on_led_command(self, value: int):
        self.command_requested.emit(
            {
                "type": "ComponentControl",
                "id": "led",
                "action": {"type": "Configure", "config": {"state": {"U8": value}}},
            }
        )

    def _on_water_pump_command(self, speed: float):
        if speed > 0:
            cmd = {
                "type": "ComponentControl",
                "id": "water_pump",
                "action": {
                    "type": "Configure",
                    "config": {"speed": {"U8": int(speed)}},
                },
            }
        else:
            cmd = {
                "type": "ComponentControl",
                "id": "water_pump",
                "action": {"type": "Disable"},
            }
        self.command_requested.emit(cmd)

    def _on_lidar_toggled(self, enabled: bool):
        action = "Enable" if enabled else "Disable"
        self.command_requested.emit(
            {"type": "ComponentControl", "id": "lidar", "action": {"type": action}}
        )

    def _forward_command(self, command: dict):
        self.command_requested.emit(command)

    def set_lidar_enabled(self, enabled: bool):
        self.lidar_control.set_enabled(enabled)

    def set_motor_enabled(self, enabled: bool):
        self.drive_control.set_motor_enabled(enabled)

    def set_velocity(self, linear: float, angular: float):
        self.drive_control.set_velocity(linear, angular)

    def set_actuator_state(self, actuator_id: str, enabled: bool, speed: int = 100):
        self.actuator_row.set_actuator_state(actuator_id, enabled, speed)
