"""
Main window for Drishti robot visualization application.

Full-screen 3D wireframe robot visualization with real-time sensor data.
Connects to SangamIO for telemetry and controls.
"""

import ipaddress

from PyQt5.QtCore import Qt, pyqtSlot, pyqtSignal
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
    QLineEdit,
)
from PyQt5.QtGui import QFont, QKeyEvent
import logging

from ui.threads.telemetry_thread import TelemetryThread
from ui.robots import RobotManager
from ui.controllers.manager import ControllerManager
from ui.controllers.models import (
    ControllerAction,
    KeyboardController,
    JoystickController,
)
from ui.widgets.robot_3d_view import Robot3DView
from ui.widgets.control_panel import ControlPanel

logger = logging.getLogger(__name__)


class TestWindow(QMainWindow):
    """Sensor and control view for a selected robot."""

    controller_selection_changed = pyqtSignal(str)

    def __init__(
        self,
        port=5555,
        log_raw_packets=False,
        robot_manager: RobotManager | None = None,
        controller_manager: ControllerManager | None = None,
    ):
        super().__init__()

        self.robot_manager = robot_manager
        self.controller_manager = controller_manager
        self.controller_id = "system:keyboard"
        self._keyboard_actions_by_key: dict[int, set[ControllerAction]] = {}
        self._keyboard_action_counts: dict[ControllerAction, int] = {}
        self._joystick_actions: set[ControllerAction] = set()
        self._joystick_axes: dict[str, float] = {}
        self.robot_ip = None
        self.port = port
        self.log_raw_packets = log_raw_packets
        self.telemetry_thread = None
        self.lidar_enabled = False  # Lidar starts disabled
        self.side_brush_enabled = False
        self.main_brush_enabled = False
        self.vacuum_enabled = False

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

        controller_layout = QHBoxLayout()
        controller_layout.setContentsMargins(15, 0, 15, 8)
        controller_layout.addWidget(QLabel("Controlador:"))
        self.controller_selector = QComboBox()
        self.controller_selector.setObjectName("robotSelector")
        self.controller_selector.setToolTip("Controlador que manejará el robot")
        self.controller_selector.currentIndexChanged.connect(
            self._on_controller_selection_changed
        )
        controller_layout.addWidget(self.controller_selector, 1)
        main_layout.addLayout(controller_layout)
        if self.robot_manager is not None:
            self.robot_manager.robots_changed.connect(self._refresh_robot_choices)
            self.robot_manager.robots_changed.connect(
                self._on_managed_robot_registry_changed
            )
        self._refresh_robot_choices(
            self.robot_manager.robots if self.robot_manager is not None else ()
        )
        if self.controller_manager is not None:
            self.controller_manager.controllers_changed.connect(
                self._refresh_controller_choices
            )
            self.controller_manager.joystick_axes_changed.connect(
                self._on_joystick_axes_changed
            )
            self.controller_manager.joystick_controls_changed.connect(
                self._on_joystick_controls_changed
            )
        self._refresh_controller_choices(
            self.controller_manager.controllers
            if self.controller_manager is not None
            else ()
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
        self._test_motion_logic = self.control_panel.motion_control.logic
        self._using_manager_session = False
        self._motion_output_handlers_connected = False
        self.control_panel.setStyleSheet("background-color: #2d2d2d;")
        self.control_panel.command_requested.connect(self._on_panel_command)
        self._set_motion_output_handlers(True)
        self._sync_mouse_joystick_mode()
        content_layout.addWidget(self.control_panel, 0)  # Stretch factor 0 (fixed)

        main_layout.addLayout(content_layout, 1)

        # Status bar
        self.status_bar = QStatusBar()
        self.status_bar.setStyleSheet("background-color: #252525; color: #aaa;")
        self.setStatusBar(self.status_bar)
        self.connection_status_label = QLabel("Sin robot seleccionado")
        self.connection_status_label.setStyleSheet("color: #666; font-weight: bold;")
        self.status_bar.addPermanentWidget(self.connection_status_label)

        self.setFocusPolicy(Qt.StrongFocus)
        if self.robot_manager is not None:
            self.robot_manager.robot_removed.connect(
                self._on_managed_robot_removed
            )
            self.robot_manager.robot_state_changed.connect(
                self._on_managed_robot_state_changed
            )
            self.robot_manager.robot_sensors_received.connect(
                self._on_managed_robot_sensors_received
            )

    @pyqtSlot(str)
    def _on_managed_robot_removed(self, ip: str):
        if not self._using_manager_session or ip != self.robot_ip:
            return
        self.control_panel.motion_control.set_logic(self._test_motion_logic)
        self._set_motion_output_handlers(True)
        self._using_manager_session = False
        self.robot_ip = None
        self.telemetry_thread = None
        self._set_motors_off()
        self._set_connection_controls(False)
        self.connection_status_label.setText("Sin robot seleccionado")
        self.connection_status_label.setStyleSheet(
            "color: #666; font-weight: bold;"
        )
        self.status_bar.showMessage("El robot fue quitado del manager")

    def _set_motion_output_handlers(self, enabled: bool):
        if enabled == self._motion_output_handlers_connected:
            return
        connections = (
            (self.control_panel.velocity_command, self._on_motion_velocity),
            (
                self.control_panel.motor_command_requested,
                self._send_drive_motor_command,
            ),
            (
                self.control_panel.emergency_stop_requested,
                self._trigger_emergency_stop,
            ),
        )
        for signal, slot in connections:
            if enabled:
                signal.connect(slot)
            else:
                signal.disconnect(slot)
        self._motion_output_handlers_connected = enabled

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
                udp_receiver=(
                    self.robot_manager.telemetry_receiver
                    if self.robot_manager is not None
                    else None
                ),
            )
            self.telemetry_thread.sensor_data_received.connect(self._on_sensor_data)
            self.telemetry_thread.connection_status.connect(self._on_connection_status)
            self.telemetry_thread.start()

        except Exception as e:
            logger.error(f"Failed to start telemetry: {e}")
            self.connection_status_label.setText("Connection Failed")
            self.connection_status_label.setStyleSheet("color: red; font-weight: bold;")
            self.status_bar.showMessage(f"Error: {e}")

    def _on_managed_robot_registry_changed(self, _robots):
        if (
            self.robot_ip is not None
            and self.robot_manager is not None
            and self.robot_manager.get(self.robot_ip) is not None
            and not self._using_manager_session
        ):
            self._attach_to_managed_robot()

    def _attach_to_managed_robot(self):
        """Reuse the manager's persistent session when this IP is registered."""
        if self.robot_ip is None or self.robot_manager is None:
            return
        thread = self.telemetry_thread
        if thread is not None:
            self._trigger_emergency_stop()
            self._clear_controller_input_state(self.controller_id)
            try:
                thread.connection_status.disconnect(self._on_connection_status)
                thread.sensor_data_received.disconnect(self._on_sensor_data)
            except (TypeError, RuntimeError):
                pass
            thread.stop()
            self.telemetry_thread = None
        self._using_manager_session = True
        self.port = self.robot_manager.port
        self._set_motion_output_handlers(False)
        self.control_panel.motion_control.set_logic(
            self.robot_manager.get_motion_logic(self.robot_ip)
        )
        self.port_selector.setValue(self.port)
        self._on_managed_robot_state_changed(
            self.robot_ip, self.robot_manager.get_state(self.robot_ip)
        )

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
        managed_robot = (
            self.robot_manager.get(robot_ip)
            if self.robot_manager is not None
            else None
        )
        self._using_manager_session = managed_robot is not None
        if self._using_manager_session:
            self._attach_to_managed_robot()
        else:
            self.port = port
            self.control_panel.motion_control.set_logic(self._test_motion_logic)
            self._set_motion_output_handlers(True)
        self.robot_selector.setCurrentText(robot_ip)
        self.port_selector.setValue(self.port)
        self.setWindowTitle(f"Drishti Sensor - CRL-200S ({robot_ip})")
        if self._using_manager_session:
            self._on_managed_robot_state_changed(
                robot_ip, self.robot_manager.get_state(robot_ip)
            )
        else:
            self.connection_status_label.setText("Connecting...")
            self.connection_status_label.setStyleSheet(
                "color: #666; font-weight: bold;"
            )
        self._set_connection_controls(True)
        if not self._using_manager_session:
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
        if self._using_manager_session and self.robot_ip is not None:
            motion = self.robot_manager.get_motion_logic(self.robot_ip)
            if motion is not None:
                self._clear_controller_input_state(self.controller_id)
                source = "test-window:disconnect"
                motion.set_action(ControllerAction.EMERGENCY_STOP, source, True)
                motion.set_action(ControllerAction.EMERGENCY_STOP, source, False)
            self.control_panel.motion_control.set_logic(self._test_motion_logic)
            self._set_motion_output_handlers(True)
        elif thread is not None and self.robot_ip is not None:
            self._trigger_emergency_stop()
        self.telemetry_thread = None
        if thread is not None:
            thread.stop()
        self._using_manager_session = False
        self._set_motors_off()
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
        if self.robot_ip is None or self._using_manager_session:
            return
        self._update_sensor_view(data)

    @pyqtSlot(str, object)
    def _on_managed_robot_sensors_received(self, ip: str, data: dict):
        if not self._using_manager_session or ip != self.robot_ip:
            return
        self._update_sensor_view(data)

    @pyqtSlot(str, object)
    def _on_managed_robot_state_changed(self, ip: str, state):
        if not self._using_manager_session or ip != self.robot_ip or state is None:
            return
        if state.connection == "connected":
            self.connection_status_label.setText(f"Connected to {ip}")
            self.connection_status_label.setStyleSheet(
                "color: #83d6a0; font-weight: bold;"
            )
        elif state.connection == "connecting":
            self.connection_status_label.setText("Connecting to SangamIO...")
            self.connection_status_label.setStyleSheet(
                "color: #e2c56e; font-weight: bold;"
            )
        else:
            self.connection_status_label.setText("Disconnected · retrying")
            self.connection_status_label.setStyleSheet(
                "color: #e59b9b; font-weight: bold;"
            )
        self.status_bar.showMessage(state.message, 3000)

    def _update_sensor_view(self, data: dict):

        # Update 3D robot view with new sensor values
        self.robot_3d_view.update_sensors(data)

        # Update status bar with timestamp
        timestamp = data.get("_timestamp_us", 0)
        group = data.get("_group_id", "unknown")
        self.status_bar.showMessage(f"{group} @ {timestamp}", 500)

    @pyqtSlot(dict)
    def _on_panel_command(self, command: dict):
        """Handle command from control panel."""
        cmd_type = command.get("type", "")
        component_id = command.get("id", "")
        action = command.get("action", {})
        action_type = action.get("type", "") if isinstance(action, dict) else ""
        if cmd_type != "ComponentControl":
            self._send_command(command)
            return
        if component_id == "drive":
            if action_type == "Reset":
                drive = self.control_panel.motion_control
                drive.set_input_action(
                    ControllerAction.EMERGENCY_STOP, "panel-command", True
                )
                drive.set_input_action(
                    ControllerAction.EMERGENCY_STOP, "panel-command", False
                )
            elif action_type in ("Enable", "Disable"):
                self._set_motor_enabled(action_type == "Enable")
            elif action_type == "Configure":
                self._send_command(command)
            return
        if component_id == "lidar":
            self._set_lidar_enabled(action_type == "Enable")
            return
        if component_id in ("vacuum", "main_brush", "side_brush"):
            config = action.get("config", {})
            speed = config.get("speed", 0)
            speed = speed.get("U8", 0) if isinstance(speed, dict) else speed
            speed = int(speed) if action_type != "Disable" else 0
            self._set_actuator_speed(component_id, speed)
            return
        self._send_command(command)

    def _on_motion_velocity(self, linear: float, angular: float):
        self._send_velocity(float(linear), float(angular))

    def _send_drive_motor_command(self, enabled: bool):
        self._send_component_state("drive", enabled)

    @pyqtSlot(bool, str)
    def _on_connection_status(self, connected: bool, message: str):
        """Handle connection status changes."""
        if self.robot_ip is None or self._using_manager_session:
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

    @staticmethod
    def _event_key(event: QKeyEvent) -> int:
        return event.key()

    def _handle_keyboard_event(self, event: QKeyEvent, pressed: bool):
        key = self._event_key(event)
        if (
            not key
            or self.controller_manager is None
            or self.controller_id != "system:keyboard"
        ):
            return False
        if pressed:
            if event.isAutoRepeat():
                return False
            actions_for_key = self.controller_manager.keyboard_actions_for_key(key)
            self._keyboard_actions_by_key[event.key()] = actions_for_key
            for action in actions_for_key:
                active_count = self._keyboard_action_counts.get(action, 0)
                self._keyboard_action_counts[action] = active_count + 1
                if active_count == 0:
                    self._perform_controller_action(
                        action, True, source=self._controller_input_source()
                    )
            return bool(actions_for_key)
        else:
            if event.isAutoRepeat():
                return False
            actions = self._keyboard_actions_by_key.pop(event.key(), set())
            for action in actions:
                active_count = self._keyboard_action_counts.get(action, 0)
                if active_count <= 1:
                    self._keyboard_action_counts.pop(action, None)
                    self._perform_controller_action(
                        action, False, source=self._controller_input_source()
                    )
                else:
                    self._keyboard_action_counts[action] = active_count - 1
            return bool(actions)

    def _refresh_controller_choices(self, controllers=None):
        if controllers is None:
            controllers = (
                self.controller_manager.controllers
                if self.controller_manager is not None
                else ()
            )
        selected_id = self.controller_id
        available = [
            controller
            for controller in controllers
            if isinstance(controller, KeyboardController)
            or (isinstance(controller, JoystickController) and controller.connected)
        ]
        self.controller_selector.blockSignals(True)
        self.controller_selector.clear()
        for controller in available:
            self.controller_selector.addItem(controller.display_name, controller.id)
        index = self.controller_selector.findData(selected_id)
        if index < 0:
            selected_id = "system:keyboard"
            index = self.controller_selector.findData(selected_id)
        self.controller_selector.setCurrentIndex(index)
        self.controller_selector.blockSignals(False)
        if self.controller_id != selected_id:
            self._clear_controller_input_state(self.controller_id)
            self.controller_id = selected_id
            self.controller_selection_changed.emit(selected_id)
        self._sync_mouse_joystick_mode()

    def _on_controller_selection_changed(self, _index: int):
        selected_id = self.controller_selector.currentData()
        if not selected_id or selected_id == self.controller_id:
            return
        self._clear_controller_input_state(self.controller_id)
        self.controller_id = selected_id
        self._sync_mouse_joystick_mode()
        self.controller_selection_changed.emit(selected_id)

    def _sync_mouse_joystick_mode(self):
        if not hasattr(self, "control_panel"):
            return
        controller = (
            self.controller_manager.get_controller(self.controller_id)
            if self.controller_manager is not None
            else None
        )
        self.control_panel.motion_control.set_mouse_joystick_enabled(
            not isinstance(controller, JoystickController)
        )

    def _controller_input_source(self, controller_id: str | None = None) -> str:
        return f"test:controller:{controller_id or self.controller_id}"

    def _clear_controller_input_state(self, controller_id: str | None = None):
        source = self._controller_input_source(controller_id)
        if hasattr(self, "control_panel"):
            self.control_panel.motion_control.clear_input_source(source)
        self._keyboard_actions_by_key.clear()
        self._keyboard_action_counts.clear()
        self._joystick_actions.clear()
        self._joystick_axes.clear()
        self.control_panel.motion_control.set_joystick_position(0.0, 0.0)

    def clear_keyboard_input(self):
        """Release held Qt keyboard actions after keyboard focus is lost."""
        if self.controller_id == "system:keyboard":
            self._clear_controller_input_state(self.controller_id)

    def _on_joystick_controls_changed(self, controller_id: str, controls):
        if controller_id != self.controller_id or self.controller_manager is None:
            return
        controller = self.controller_manager.get_controller(controller_id)
        if not isinstance(controller, JoystickController):
            return
        pressed_controls = set(controls)
        actions = {
            action
            for action, bindings in controller.action_bindings.items()
            if any(control in pressed_controls for control in bindings)
        }
        source = self._controller_input_source(controller_id)
        for action in self._joystick_actions - actions:
            self._perform_controller_action(action, False, source=source)
        for action in actions - self._joystick_actions:
            self._perform_controller_action(action, True, source=source)
        self._joystick_actions = actions

    def _on_joystick_axes_changed(self, controller_id: str, axes: dict):
        if controller_id != self.controller_id or self.controller_manager is None:
            return
        self._joystick_axes = dict(axes)
        controller = self.controller_manager.get_controller(controller_id)
        if isinstance(controller, JoystickController):
            self._update_joystick_velocity(controller)

    def _perform_controller_action(
        self, action: ControllerAction, pressed: bool, source: str
    ):
        if self.control_panel.motion_control.set_input_action(
            action, source, pressed
        ):
            return
        if not pressed:
            return
        if action is ControllerAction.LIDAR_TOGGLE:
            self._set_lidar_enabled(not self.lidar_enabled)
        elif action in (
            ControllerAction.VACUUM_TOGGLE,
            ControllerAction.MAIN_BRUSH_TOGGLE,
            ControllerAction.SIDE_BRUSH_TOGGLE,
        ):
            component_id, attribute = {
                ControllerAction.VACUUM_TOGGLE: ("vacuum", "vacuum_enabled"),
                ControllerAction.MAIN_BRUSH_TOGGLE: (
                    "main_brush",
                    "main_brush_enabled",
                ),
                ControllerAction.SIDE_BRUSH_TOGGLE: (
                    "side_brush",
                    "side_brush_enabled",
                ),
            }[action]
            enabled = not getattr(self, attribute)
            self._set_actuator_speed(component_id, 100 if enabled else 0)
        elif action in (
            ControllerAction.SPEED_INCREASE,
            ControllerAction.SPEED_DECREASE,
        ):
            slider = self.control_panel.motion_control.speed_slider
            delta = 10 if action is ControllerAction.SPEED_INCREASE else -10
            slider.set_value(max(0, min(100, slider.value() + delta)))

    def _send_component_state(self, component_id: str, enabled: bool):
        self._send_command(
            {
                "type": "ComponentControl",
                "id": component_id,
                "action": {"type": "Enable" if enabled else "Disable"},
            }
        )

    def _set_lidar_enabled(self, enabled: bool):
        self.lidar_enabled = enabled
        self.control_panel.set_lidar_enabled(enabled)
        self.robot_3d_view.set_lidar_enabled(enabled)
        self._send_component_state("lidar", enabled)
        self.status_bar.showMessage(
            f"Lidar {'ENABLED' if enabled else 'DISABLED'}", 2000
        )

    def _set_actuator_speed(self, component_id: str, speed: int):
        actuator_state = {
            "vacuum": ("vacuum_enabled", "vacuum"),
            "main_brush": ("main_brush_enabled", "brush"),
            "side_brush": ("side_brush_enabled", "side_brush"),
        }
        state = actuator_state.get(component_id)
        if state is None:
            return
        attribute, actuator = state
        enabled = speed > 0
        setattr(self, attribute, enabled)
        self.control_panel.set_actuator_state(actuator, enabled, speed)
        self.robot_3d_view.update_actuator(actuator, speed)
        self._send_actuator_state(component_id, speed)
        self.status_bar.showMessage(f"{component_id}: {speed}%", 2000)

    def _send_actuator_state(self, component_id: str, speed: int):
        action = (
            {"type": "Configure", "config": {"speed": {"U8": speed}}}
            if speed > 0
            else {"type": "Disable"}
        )
        self._send_command(
            {"type": "ComponentControl", "id": component_id, "action": action}
        )

    def _set_motor_enabled(self, enabled: bool):
        self.control_panel.motion_control.set_motor_enabled(enabled)

    def _update_joystick_velocity(self, controller: JoystickController):
        """Update the joystick's configured speed input, even while motors are off."""
        def mapped_value(action_name: str) -> float:
            axis = controller.axis_mapping.get(action_name)
            if axis is None:
                return 0.0
            value = max(-1.0, min(1.0, self._joystick_axes.get(axis, 0.0)))
            return -value if action_name in controller.inverted_axes else value

        drive = self.control_panel.motion_control
        if controller.axis_mapping.get("speed") is not None:
            drive.speed_slider.set_value(round((mapped_value("speed") + 1.0) * 50.0))
        turns = [mapped_value("turn")]
        if controller.axis_mapping.get("turn_secondary") is not None:
            turns.append(mapped_value("turn_secondary"))
        turn = max(turns, key=abs)
        forward = mapped_value("forward")
        drive.set_joystick_position(turn, forward)
        drive.set_controller_joystick_input(
            self._controller_input_source(controller.id), turn, forward
        )

    def _send_velocity(self, linear: float, angular: float):
        """Send current velocity to robot using ComponentControl protocol."""
        command = {
            "type": "ComponentControl",
            "id": "drive",
            "action": {
                "type": "Configure",
                "config": {
                    "linear": {"F32": linear},
                    "angular": {"F32": angular},
                },
            },
        }
        self._send_command(command)
        logger.debug(
            f"Velocity: linear={linear:.2f}, angular={angular:.2f}"
        )

    def _send_command(self, command: dict):
        """Send a command to the robot via existing telemetry connection."""
        if self.robot_ip is None:
            return
        if (
            self.robot_manager is not None
            and self.robot_manager.get(self.robot_ip) is not None
        ):
            if self.robot_manager.send_command(self.robot_ip, command):
                logger.debug("Command sent: %s", command)
            else:
                self.status_bar.showMessage("Command failed: not connected", 3000)
            return
        if self.telemetry_thread:
            if self.telemetry_thread.send_command(command):
                logger.debug(f"Command sent: {command}")
            else:
                self.status_bar.showMessage("Command failed: not connected", 3000)
        else:
            self.status_bar.showMessage("Command failed: no connection", 3000)

    def _trigger_emergency_stop(self):
        """Send the robot's emergency reset command for this motion panel."""
        self._send_command(
            {"type": "ComponentControl", "id": "drive", "action": {"type": "Reset"}}
        )
        self.status_bar.showMessage("E-STOP", 2000)

    def _set_motors_off(self):
        """Reset panel state after disconnecting its robot."""
        self.control_panel.motion_control.reset()
        self._keyboard_actions_by_key.clear()
        self._keyboard_action_counts.clear()
        self._joystick_actions.clear()
        self._joystick_axes.clear()
        self.lidar_enabled = False
        self.vacuum_enabled = False
        self.main_brush_enabled = False
        self.side_brush_enabled = False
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
