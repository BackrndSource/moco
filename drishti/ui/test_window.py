"""
Main window for Drishti robot visualization application.

Full-screen 3D wireframe robot visualization with real-time sensor data.
Connects to SangamIO for telemetry and controls.
"""

import ipaddress

from PyQt5.QtCore import Qt, pyqtSlot, QEvent
from PyQt5.QtWidgets import (
    QComboBox,
    QMainWindow,
    QMessageBox,
    QPushButton,
    QSpinBox,
    QWidget,
    QVBoxLayout,
    QHBoxLayout,
    QLabel,
    QStatusBar,
)
from PyQt5.QtGui import QFont, QKeyEvent
import logging

from ui.threads.telemetry_thread import TelemetryThread
from ui.robot_manager import RobotManager
from ui.widgets.robot_3d_view import Robot3DView
from ui.widgets.control_panel import ControlPanel

logger = logging.getLogger(__name__)


class TestWindow(QMainWindow):
    """Sensor and control view for a selected robot."""

    def __init__(
        self,
        port=5555,
        log_raw_packets=False,
        robot_manager: RobotManager | None = None,
    ):
        super().__init__()

        self.robot_manager = robot_manager
        self.robot_ip = None
        self.port = port
        self.log_raw_packets = log_raw_packets
        self.telemetry_thread = None
        self.lidar_enabled = False  # Lidar starts disabled
        self.side_brush_enabled = False
        self.main_brush_enabled = False
        self.vacuum_enabled = False

        # Drive control state
        self.linear_velocity = 0.0
        self.angular_velocity = 0.0
        self.motor_enabled = False
        self.pressed_keys = set()  # Track movement keys for combined motion

        # Initialize UI
        self.setWindowTitle("Drishti Test")
        self.setGeometry(100, 100, 800, 800)
        self.setStyleSheet("""
            QMainWindow {
                background-color: #1a1a1a;
                color: #e6e8e8;
            }
            QLabel {
                color: #e6e8e8;
            }
            QComboBox#robotSelector, QSpinBox#portSelector {
                background-color: #252a2b;
                color: #f0f3f3;
                border: 1px solid #596364;
                border-radius: 5px;
                padding: 5px 8px;
                min-height: 22px;
            }
            QComboBox#robotSelector QLineEdit {
                background-color: transparent;
                color: #f0f3f3;
                border: none;
                selection-background-color: #329586;
            }
            QComboBox#robotSelector QAbstractItemView {
                background-color: #252a2b;
                color: #f0f3f3;
                selection-background-color: #329586;
                selection-color: #ffffff;
            }
            QComboBox#robotSelector:disabled, QSpinBox#portSelector:disabled {
                background-color: #202425;
                color: #aeb8b8;
                border-color: #41494a;
            }
            QPushButton#testConnectionButton {
                background-color: #24483d;
                color: #f0f3f3;
                border: 1px solid #398372;
                border-radius: 5px;
                padding: 6px 14px;
            }
            QPushButton#testConnectionButton:hover {
                background-color: #2d5a4c;
            }
        """)

        # Create central widget and main layout
        central_widget = QWidget()
        self.setCentralWidget(central_widget)
        main_layout = QVBoxLayout(central_widget)
        main_layout.setContentsMargins(0, 0, 0, 0)

        # Title bar
        title_bar = self._create_title_bar()
        main_layout.addWidget(title_bar)

        connection_layout = QHBoxLayout()
        connection_layout.setContentsMargins(15, 8, 15, 8)
        connection_layout.addWidget(QLabel("Robot IP:"))
        self.robot_selector = QComboBox()
        self.robot_selector.setObjectName("robotSelector")
        self.robot_selector.setEditable(True)
        self.robot_selector.setInsertPolicy(QComboBox.NoInsert)
        self.robot_selector.setPlaceholderText("Selecciona un robot o escribe una IP")
        self.robot_selector.setToolTip(
            "Elige un robot del manager o escribe cualquier IP IPv4"
        )
        connection_layout.addWidget(self.robot_selector, 1)
        connection_layout.addWidget(QLabel("Puerto:"))
        self.port_selector = QSpinBox()
        self.port_selector.setObjectName("portSelector")
        self.port_selector.setRange(1, 65535)
        self.port_selector.setValue(self.port)
        self.port_selector.setToolTip("Puerto TCP de SangamIO")
        connection_layout.addWidget(self.port_selector)
        self.connect_button = QPushButton("Conectar")
        self.connect_button.setObjectName("testConnectionButton")
        self.connect_button.clicked.connect(self._connect_selected_robot)
        connection_layout.addWidget(self.connect_button)
        main_layout.addLayout(connection_layout)
        if self.robot_manager is not None:
            self.robot_manager.robots_changed.connect(self._refresh_robot_choices)
        self._refresh_robot_choices(
            self.robot_manager.robots if self.robot_manager is not None else ()
        )

        # Content area: robot view (left) + control panel (right)
        content_layout = QHBoxLayout()
        content_layout.setContentsMargins(0, 0, 0, 0)
        content_layout.setSpacing(0)

        # 3D robot view
        self.robot_3d_view = Robot3DView()
        content_layout.addWidget(self.robot_3d_view, 1)  # Stretch factor 1 (expands)

        # Control panel (right side, fixed width) - dark theme
        self.control_panel = ControlPanel()
        self.control_panel.setStyleSheet("background-color: #2d2d2d;")
        self.control_panel.command_requested.connect(self._on_panel_command)
        content_layout.addWidget(self.control_panel, 0)  # Stretch factor 0 (fixed)

        main_layout.addLayout(content_layout, 1)

        # Status bar
        self.status_bar = QStatusBar()
        self.status_bar.setStyleSheet("background-color: #252525; color: #aaa;")
        self.setStatusBar(self.status_bar)
        self.connection_status_label = QLabel("Sin robot seleccionado")
        self.connection_status_label.setStyleSheet("color: #666; font-weight: bold;")
        self.status_bar.addPermanentWidget(self.connection_status_label)

        # Ensure arrow keys go to main window for robot control
        self.setFocusPolicy(Qt.StrongFocus)
        self.installEventFilter(self)

    def _create_title_bar(self):
        """Create application title bar."""
        title_widget = QWidget()
        title_widget.setStyleSheet("background-color: #2d2d2d; padding: 8px;")
        title_widget.setFixedHeight(50)
        layout = QVBoxLayout(title_widget)
        layout.setContentsMargins(15, 5, 15, 5)

        title_label = QLabel("Drishti Sensor - CRL-200S")
        title_label.setFont(QFont("Arial", 14, QFont.Bold))
        title_label.setStyleSheet("color: white;")
        layout.addWidget(title_label)

        return title_widget

    def _start_telemetry(self):
        """Start telemetry thread to receive sensor data."""
        if not self.robot_ip:
            return
        try:
            self.status_bar.showMessage("Connecting to SangamIO...")

            # Create and start telemetry thread
            self.telemetry_thread = TelemetryThread(
                self.robot_ip,
                self.port,
                log_raw_packets=self.log_raw_packets,
            )
            self.telemetry_thread.sensor_data_received.connect(self._on_sensor_data)
            self.telemetry_thread.connection_status.connect(self._on_connection_status)
            self.telemetry_thread.start()

        except Exception as e:
            logger.error(f"Failed to start telemetry: {e}")
            self.connection_status_label.setText("Connection Failed")
            self.connection_status_label.setStyleSheet("color: red; font-weight: bold;")
            self.status_bar.showMessage(f"Error: {e}")

    def connect_to_robot(self, robot_ip, port=5555):
        """Connect to a robot explicitly selected from a discovery view."""
        try:
            robot_ip = str(ipaddress.IPv4Address(robot_ip.strip()))
        except (AttributeError, ipaddress.AddressValueError):
            QMessageBox.warning(
                self,
                "IP no válida",
                "Introduce una dirección IPv4 válida.",
            )
            return False

        self.stop_telemetry()
        self.robot_ip = robot_ip
        self.port = port
        self.robot_selector.setCurrentText(robot_ip)
        self.port_selector.setValue(port)
        self.setWindowTitle(f"Drishti Sensor - CRL-200S ({robot_ip})")
        self.connection_status_label.setText("Connecting...")
        self.connection_status_label.setStyleSheet("color: #666; font-weight: bold;")
        self._set_connection_controls(True)
        self._start_telemetry()
        return True

    def _refresh_robot_choices(self, robots):
        current_text = self.robot_selector.currentText()
        self.robot_selector.blockSignals(True)
        self.robot_selector.clear()
        self.robot_selector.addItems(sorted({robot.ip for robot in robots}))
        self.robot_selector.setCurrentText(current_text)
        self.robot_selector.blockSignals(False)

    def _connect_selected_robot(self, *_args):
        if self.robot_ip is not None:
            self.stop_telemetry()
            return
        self.connect_to_robot(
            self.robot_selector.currentText(), self.port_selector.value()
        )

    def _set_connection_controls(self, active: bool):
        self.robot_selector.setEnabled(not active)
        self.port_selector.setEnabled(not active)
        self.connect_button.setText("Desconectar" if active else "Conectar")

    def stop_telemetry(self):
        """Stop telemetry and clear the active robot selection."""
        thread = self.telemetry_thread
        if thread is not None and self.robot_ip is not None:
            self._trigger_emergency_stop()
        self.telemetry_thread = None
        if thread is not None:
            thread.stop()
        self.robot_ip = None
        self._set_connection_controls(False)
        self.setWindowTitle("Drishti Test")
        if hasattr(self, "connection_status_label"):
            self.connection_status_label.setText("Sin robot seleccionado")
            self.connection_status_label.setStyleSheet(
                "color: #666; font-weight: bold;"
            )
        if hasattr(self, "status_bar"):
            self.status_bar.showMessage("Sin robot seleccionado")

    @pyqtSlot(dict)
    def _on_sensor_data(self, data: dict):
        """Handle sensor data from telemetry thread."""
        if self.robot_ip is None:
            return
        # Update 3D robot view with new sensor values
        self.robot_3d_view.update_sensors(data)

        # Update control panel with sensor data
        self.control_panel.update_sensors(data)

        # Update status bar with timestamp
        timestamp = data.get("_timestamp_us", 0)
        group = data.get("_group_id", "unknown")
        self.status_bar.showMessage(f"{group} @ {timestamp}", 500)

    @pyqtSlot(dict)
    def _on_panel_command(self, command: dict):
        """Handle command from control panel."""
        self._send_command(command)

        cmd_type = command.get("type", "")
        component_id = command.get("id", "")
        action = command.get("action", {})
        action_type = action.get("type", "") if isinstance(action, dict) else ""

        # Handle ComponentControl commands
        if cmd_type == "ComponentControl":
            if component_id == "drive" and action_type == "Reset":
                self._set_motors_off()
                self.status_bar.showMessage("E-STOP", 2000)
                return

            # Handle lidar enable/disable
            if component_id == "lidar":
                if action_type == "Enable":
                    self.lidar_enabled = True
                    self.robot_3d_view.set_lidar_enabled(True)
                    self.status_bar.showMessage("Lidar ENABLED", 2000)
                elif action_type == "Disable":
                    self.lidar_enabled = False
                    self.robot_3d_view.set_lidar_enabled(False)
                    self.status_bar.showMessage("Lidar DISABLED", 2000)
                return

            # Handle drive enable/disable
            if component_id == "drive":
                if action_type == "Enable":
                    self.motor_enabled = True
                    self.status_bar.showMessage("Drive ENABLED", 2000)
                elif action_type == "Disable":
                    self.motor_enabled = False
                    self.status_bar.showMessage("Drive DISABLED", 2000)
                return

            # Handle actuator commands (vacuum, main_brush, side_brush)
            if component_id in ("vacuum", "main_brush", "side_brush"):
                config = action.get("config", {})
                speed = 0
                if "speed" in config:
                    speed_val = config["speed"]
                    speed = (
                        speed_val.get("U8", 0)
                        if isinstance(speed_val, dict)
                        else speed_val
                    )

                # Sync main window state with panel
                if component_id == "vacuum":
                    self.vacuum_enabled = speed > 0
                elif component_id == "side_brush":
                    self.side_brush_enabled = speed > 0
                elif component_id == "main_brush":
                    self.main_brush_enabled = speed > 0

                # Map component_id back to actuator for 3D view
                actuator = component_id if component_id != "main_brush" else "brush"
                self.robot_3d_view.update_actuator(actuator, speed)
                self.status_bar.showMessage(f"{component_id}: {speed}%", 2000)
                return

    @pyqtSlot(bool, str)
    def _on_connection_status(self, connected: bool, message: str):
        """Handle connection status changes."""
        if self.robot_ip is None:
            return
        if connected:
            self.connection_status_label.setText(f"Connected to {self.robot_ip}")
            self.connection_status_label.setStyleSheet(
                "color: green; font-weight: bold;"
            )
        else:
            self.connection_status_label.setText("Disconnected")
            self.connection_status_label.setStyleSheet("color: red; font-weight: bold;")

        self.status_bar.showMessage(message, 3000)
        logger.info(message)

    def eventFilter(self, obj, event):
        """Intercept movement keys to ensure they control robot movement."""
        movement_keys = (
            Qt.Key_Up,
            Qt.Key_Down,
            Qt.Key_Left,
            Qt.Key_Right,
            Qt.Key_Q,
            Qt.Key_S,
            Qt.Key_D,
            Qt.Key_Z,
        )
        if event.type() == QEvent.KeyPress:
            key = event.key()
            if key in movement_keys:
                self.keyPressEvent(event)
                return True  # Event handled, don't propagate to widgets
        elif event.type() == QEvent.KeyRelease:
            key = event.key()
            if key in movement_keys:
                self.keyReleaseEvent(event)
                return True
        return super().eventFilter(obj, event)

    def keyPressEvent(self, event: QKeyEvent):
        """Handle key press events."""
        if event.key() == Qt.Key_L:
            # Toggle lidar
            self.lidar_enabled = not self.lidar_enabled
            self.control_panel.set_lidar_enabled(self.lidar_enabled)
            self.robot_3d_view.set_lidar_enabled(self.lidar_enabled)
            if self.lidar_enabled:
                self._send_command(
                    {
                        "type": "ComponentControl",
                        "id": "lidar",
                        "action": {"type": "Enable"},
                    }
                )
                self.status_bar.showMessage("Lidar ENABLED", 2000)
                logger.info("Lidar enabled")
            else:
                self._send_command(
                    {
                        "type": "ComponentControl",
                        "id": "lidar",
                        "action": {"type": "Disable"},
                    }
                )
                self.status_bar.showMessage("Lidar DISABLED", 2000)
                logger.info("Lidar disabled")
            # Toggle side brush
        elif event.key() == Qt.Key_F:
            self.side_brush_enabled = not self.side_brush_enabled
            speed = 100 if self.side_brush_enabled else 0
            if speed > 0:
                self._send_command(
                    {
                        "type": "ComponentControl",
                        "id": "side_brush",
                        "action": {
                            "type": "Configure",
                            "config": {"speed": {"U8": speed}},
                        },
                    }
                )
            else:
                self._send_command(
                    {
                        "type": "ComponentControl",
                        "id": "side_brush",
                        "action": {"type": "Disable"},
                    }
                )
            self.control_panel.set_actuator_state("side_brush", self.side_brush_enabled)
            self.robot_3d_view.update_actuator("side_brush", speed)
            state = "ON" if self.side_brush_enabled else "OFF"
            self.status_bar.showMessage(f"Side Brush {state}", 2000)
            logger.info(f"Side brush {state}")
        elif event.key() == Qt.Key_B:
            # Toggle main brush (rolling brush)
            self.main_brush_enabled = not self.main_brush_enabled
            speed = 100 if self.main_brush_enabled else 0
            if speed > 0:
                self._send_command(
                    {
                        "type": "ComponentControl",
                        "id": "main_brush",
                        "action": {
                            "type": "Configure",
                            "config": {"speed": {"U8": speed}},
                        },
                    }
                )
            else:
                self._send_command(
                    {
                        "type": "ComponentControl",
                        "id": "main_brush",
                        "action": {"type": "Disable"},
                    }
                )
            self.control_panel.set_actuator_state("brush", self.main_brush_enabled)
            self.robot_3d_view.update_actuator("brush", speed)
            state = "ON" if self.main_brush_enabled else "OFF"
            self.status_bar.showMessage(f"Main Brush {state}", 2000)
            logger.info(f"Main brush {state}")
        elif event.key() == Qt.Key_V:
            # Toggle vacuum pump
            self.vacuum_enabled = not self.vacuum_enabled
            speed = 100 if self.vacuum_enabled else 0
            if speed > 0:
                self._send_command(
                    {
                        "type": "ComponentControl",
                        "id": "vacuum",
                        "action": {
                            "type": "Configure",
                            "config": {"speed": {"U8": speed}},
                        },
                    }
                )
            else:
                self._send_command(
                    {
                        "type": "ComponentControl",
                        "id": "vacuum",
                        "action": {"type": "Disable"},
                    }
                )
            self.control_panel.set_actuator_state("vacuum", self.vacuum_enabled)
            self.robot_3d_view.update_actuator("vacuum", speed)
            state = "ON" if self.vacuum_enabled else "OFF"
            self.status_bar.showMessage(f"Vacuum {state}", 2000)
            logger.info(f"Vacuum {state}")
        elif event.key() == Qt.Key_M:
            # Toggle wheel motor (drive)
            self.motor_enabled = not self.motor_enabled
            self.control_panel.set_motor_enabled(self.motor_enabled)
            if self.motor_enabled:
                self._send_command(
                    {
                        "type": "ComponentControl",
                        "id": "drive",
                        "action": {"type": "Enable"},
                    }
                )
                self.status_bar.showMessage("Drive ENABLED", 2000)
                logger.info("Drive enabled")
            else:
                self.pressed_keys.clear()
                self.linear_velocity = 0.0
                self.angular_velocity = 0.0
                self._send_command(
                    {
                        "type": "ComponentControl",
                        "id": "drive",
                        "action": {"type": "Disable"},
                    }
                )
                self.control_panel.set_velocity(0.0, 0.0)
                self.status_bar.showMessage("Drive DISABLED", 2000)
                logger.info("Drive disabled")
        elif event.key() == Qt.Key_Escape:
            self.close()
        # Arrow keys and QSDZ control drive; combinations allow simultaneous turning.
        elif event.key() in (
            Qt.Key_Up,
            Qt.Key_Down,
            Qt.Key_Left,
            Qt.Key_Right,
            Qt.Key_Q,
            Qt.Key_S,
            Qt.Key_D,
            Qt.Key_Z,
        ):
            if not event.isAutoRepeat() and self.motor_enabled:
                self.pressed_keys.add(event.key())
                self._update_velocity_from_keys()
        elif event.key() == Qt.Key_Space:
            self._trigger_emergency_stop()
        else:
            super().keyPressEvent(event)

    def keyReleaseEvent(self, event: QKeyEvent):
        """Handle key release events for drive control."""
        if event.key() in (
            Qt.Key_Up,
            Qt.Key_Down,
            Qt.Key_Left,
            Qt.Key_Right,
            Qt.Key_Q,
            Qt.Key_S,
            Qt.Key_D,
            Qt.Key_Z,
        ):
            if not event.isAutoRepeat():
                self.pressed_keys.discard(event.key())
                self._update_velocity_from_keys()
        else:
            super().keyReleaseEvent(event)

    def _update_velocity_from_keys(self):
        """Update velocity based on currently pressed arrow keys.

        Supports key combinations for diagonal movement:
        - Up/Down and Z/S control linear velocity (forward/backward)
        - Left/Right and Q/D control angular velocity (turn left/right)
        - Combinations like Up+Left move forward while turning left

        Speed is controlled by the DriveControl widget's speed slider.
        """
        # Get speed from DriveControl's slider setting
        linear_speed = self.control_panel.drive_control._get_linear_speed()
        angular_speed = self.control_panel.drive_control._get_angular_speed()

        # Calculate linear velocity from Up/Down keys
        linear = 0.0
        if Qt.Key_Up in self.pressed_keys or Qt.Key_Z in self.pressed_keys:
            linear += linear_speed
        if Qt.Key_Down in self.pressed_keys or Qt.Key_S in self.pressed_keys:
            linear -= linear_speed

        # Calculate angular velocity from Left/Right keys
        angular = 0.0
        if Qt.Key_Left in self.pressed_keys or Qt.Key_Q in self.pressed_keys:
            angular += angular_speed
        if Qt.Key_Right in self.pressed_keys or Qt.Key_D in self.pressed_keys:
            angular -= angular_speed

        self.linear_velocity = linear
        self.angular_velocity = angular
        self._send_velocity()

    def _send_velocity(self):
        """Send current velocity to robot using ComponentControl protocol."""
        command = {
            "type": "ComponentControl",
            "id": "drive",
            "action": {
                "type": "Configure",
                "config": {
                    "linear": {"F32": self.linear_velocity},
                    "angular": {"F32": self.angular_velocity},
                },
            },
        }
        self._send_command(command)
        self.control_panel.set_velocity(self.linear_velocity, self.angular_velocity)
        logger.debug(
            f"Velocity: linear={self.linear_velocity:.2f}, angular={self.angular_velocity:.2f}"
        )

    def _send_command(self, command: dict):
        """Send a command to the robot via existing telemetry connection."""
        if self.telemetry_thread:
            if self.telemetry_thread.send_command(command):
                logger.debug(f"Command sent: {command}")
            else:
                self.status_bar.showMessage("Command failed: not connected", 3000)
        else:
            self.status_bar.showMessage("Command failed: no connection", 3000)

    def _trigger_emergency_stop(self):
        """Reset the drive before a disconnect or on the emergency-stop key."""
        self._send_command(
            {"type": "ComponentControl", "id": "drive", "action": {"type": "Reset"}}
        )
        self._set_motors_off()

    def _set_motors_off(self):
        """Clear motor and actuator state in both the model and visible controls."""
        self.pressed_keys.clear()
        self.linear_velocity = 0.0
        self.angular_velocity = 0.0
        self.motor_enabled = False
        self.lidar_enabled = False
        self.vacuum_enabled = False
        self.main_brush_enabled = False
        self.side_brush_enabled = False
        self.control_panel.set_motor_enabled(False)
        self.control_panel.set_velocity(0.0, 0.0)
        self.control_panel.set_lidar_enabled(False)
        self.control_panel.set_actuator_state("vacuum", False, 0)
        self.control_panel.set_actuator_state("main_brush", False, 0)
        self.control_panel.set_actuator_state("side_brush", False, 0)
        self.robot_3d_view.set_lidar_enabled(False)
        self.robot_3d_view.update_actuator("vacuum", 0)
        self.robot_3d_view.update_actuator("brush", 0)
        self.robot_3d_view.update_actuator("side_brush", 0)

    def closeEvent(self, event):
        """Handle window close event."""
        self.stop_telemetry()
        event.accept()
