"""
Control panel widget.

Provides grouped controls for:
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
    QScrollArea,
    QGroupBox,
)
from PyQt5.QtCore import Qt, pyqtSignal

from .compact_actuator import CompactActuatorRow
from .motion_control import MotionControlWidget
from core.robots.motion_logic import MotionControlLogic
from .actuator_controls import LidarControl, LEDControl, PowerControl



class ControlPanel(QWidget):
    """Compose motion, actuator, sensor, and power controls."""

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
            QScrollBar:vertical { background-color: #181a1b; width: 8px; }
            QScrollBar::handle:vertical { background-color: #3a4042; border-radius: 4px; min-height: 20px; }
            QScrollBar::handle:vertical:hover { background-color: #596162; }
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
