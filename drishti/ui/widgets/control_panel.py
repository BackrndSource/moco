"""
Control panel widget.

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
    QSpinBox,
    QScrollArea,
    QGroupBox,
)
from PyQt5.QtCore import Qt, pyqtSignal

from .compact_actuator import CompactActuatorRow
from .motion_control import MotionControlWidget
from .motion_logic import MotionControlLogic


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


class ControlPanel(QWidget):
    """Control panel with collapsible groups."""

    command_requested = pyqtSignal(dict)
    motor_command_requested = pyqtSignal(bool)
    emergency_stop_requested = pyqtSignal()
    motor_state_changed = pyqtSignal(bool)
    velocity_command = pyqtSignal(float, float)

    def __init__(
        self,
        parent=None,
        stop_repeat_interval_ms: int = MotionControlLogic.DEFAULT_STOP_REPEAT_INTERVAL_MS,
        motion_logic: MotionControlLogic | None = None,
    ):
        super().__init__(parent)
        self.setFixedWidth(300)
        self.stop_repeat_interval_ms = stop_repeat_interval_ms
        self.motion_logic = motion_logic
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
        content.setFixedWidth(292)
        layout = QVBoxLayout(content)
        layout.setContentsMargins(5, 5, 5, 5)
        layout.setSpacing(6)

        # === Motion Control (TOP) ===
        self.motion_group = QGroupBox("Control de movimiento")
        motion_layout = QVBoxLayout(self.motion_group)
        self.motion_control = MotionControlWidget(
            stop_repeat_interval_ms=self.stop_repeat_interval_ms,
            logic=self.motion_logic,
        )
        self.motion_control.motor_command_requested.connect(
            self.motor_command_requested.emit
        )
        self.motion_control.emergency_stop_requested.connect(
            self.emergency_stop_requested.emit
        )
        self.motion_control.motor_state_changed.connect(self.motor_state_changed.emit)
        self.motion_control.velocity_command.connect(self.velocity_command.emit)
        motion_layout.addWidget(self.motion_control)
        layout.addWidget(self.motion_group)

        # === Cleaning Systems ===
        self.cleaning_group = QGroupBox("Sistemas de limpieza")
        cleaning_layout = QVBoxLayout(self.cleaning_group)
        self.actuator_row = CompactActuatorRow()
        self.actuator_row.command_changed.connect(self._on_actuator_command)
        cleaning_layout.addWidget(self.actuator_row)
        layout.addWidget(self.cleaning_group)

        # === Sensors ===
        self.sensors_group = QGroupBox("Sensores")
        sensors_layout = QVBoxLayout(self.sensors_group)
        self.lidar_control = LidarControl()
        self.lidar_control.lidar_toggled.connect(self._on_lidar_toggled)
        sensors_layout.addWidget(self.lidar_control)
        layout.addWidget(self.sensors_group)

        # === System ===
        self.system_group = QGroupBox("Sistema")
        system_layout = QVBoxLayout(self.system_group)
        self.led_ctrl = LEDControl()
        self.led_ctrl.command_changed.connect(self._on_led_command)
        system_layout.addWidget(self.led_ctrl)
        layout.addWidget(self.system_group)

        # === Power Management ===
        self.power_group = QGroupBox("Energía")
        power_layout = QVBoxLayout(self.power_group)
        self.power_control = PowerControl()
        self.power_control.command_requested.connect(self._forward_command)
        power_layout.addWidget(self.power_control)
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
        self.motion_control.set_motor_enabled(enabled)

    def set_actuator_state(self, actuator_id: str, enabled: bool, speed: int = 100):
        self.actuator_row.set_actuator_state(actuator_id, enabled, speed)
