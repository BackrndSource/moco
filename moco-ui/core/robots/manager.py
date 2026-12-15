"""Robot identities, per-robot connections, and reusable motion state."""

import ipaddress
import logging
from dataclasses import dataclass

from PyQt5.QtCore import QObject, pyqtSignal, pyqtSlot

from core.controllers.models import ControllerAction
from core.network.sangamio.telemetry_receiver import TelemetryReceiver
from core.robots.session import RobotSession
from core.robots.motion_logic import MotionControlLogic
from core.settings.model import DEFAULT_SETTINGS
from .models import Robot, RobotRuntimeState
from .store import RobotStore

logger = logging.getLogger(__name__)

DEFAULT_CONTROLLER_IDS: tuple[str, ...] = ()


@dataclass
class _RobotRuntime:
    session: RobotSession
    motion: MotionControlLogic
    state: RobotRuntimeState
    controller_ids: set[str]
    tcp_connection: str = "connecting"
    tcp_message: str = "Conectando a SangamIO..."
    telemetry_health: str = "waiting"
    telemetry_message: str = "Esperando telemetría UDP"


class RobotManager(QObject):
    """Own robot sessions and their control state for the application."""

    robots_changed = pyqtSignal(object)
    robot_removed = pyqtSignal(str)
    robot_name_changed = pyqtSignal(str, str)
    robot_state_changed = pyqtSignal(str, object)
    robot_sensors_received = pyqtSignal(str, object)
    controller_assignments_changed = pyqtSignal(str, object)
    telemetry_receiver_status_changed = pyqtSignal(bool, str)

    def __init__(
        self,
        parent=None,
        settings_manager=None,
    ):
        super().__init__(parent)
        port = settings_manager.get("sangamio_port") if settings_manager else DEFAULT_SETTINGS.sangamio_port
        if (
            not isinstance(port, int)
            or isinstance(port, bool)
            or not 1 <= port <= 65535
        ):
            raise ValueError("SangamIO port must be between 1 and 65535")
        self.port = port
        self.settings_manager = settings_manager
        self._robots: dict[str, Robot] = {}
        self._runtime: dict[str, _RobotRuntime] = {}
        self._session_ips: dict[RobotSession, str] = {}
        self._started = False
        self._store = RobotStore()
        if settings_manager is not None:
            settings_manager.setting_changed.connect(self._on_setting_changed)
        self.telemetry_receiver = TelemetryReceiver(
            port, self, settings_manager=settings_manager
        )
        self.telemetry_receiver.receiver_status_changed.connect(
            self.telemetry_receiver_status_changed
        )
        try:
            saved_assignments = self._store.load()
        except OSError:
            logger.exception("Could not load managed robot configuration")
            saved_assignments = {}
        for ip, robot_data in saved_assignments.items():
            name = robot_data["name"] or self._default_robot_name()
            self._add(
                Robot(ip, name), robot_data["controllers"], persist=False
            )

    def start(self):
        """Start the shared UDP receiver and all sessions after UI setup."""
        if self._started:
            return
        self._started = True
        if not self.telemetry_receiver.isRunning():
            self.telemetry_receiver.start()
        for runtime in self._runtime.values():
            runtime.session.start()

    @property
    def robots(self) -> tuple[Robot, ...]:
        return tuple(self._robots.values())

    def get(self, ip: str) -> Robot | None:
        return self._robots.get(ip)

    def get_state(self, ip: str) -> RobotRuntimeState | None:
        runtime = self._runtime.get(ip)
        return runtime.state if runtime is not None else None

    def get_motion_logic(self, ip: str) -> MotionControlLogic | None:
        runtime = self._runtime.get(ip)
        return runtime.motion if runtime is not None else None

    def get_controller_ids(self, ip: str) -> tuple[str, ...]:
        runtime = self._runtime.get(ip)
        return tuple(sorted(runtime.controller_ids)) if runtime is not None else ()

    def _on_setting_changed(self, key, value):
        for runtime in self._runtime.values():
            if key == "command_stop_repeat_interval_ms":
                runtime.motion.set_stop_repeat_interval(value)
            elif key in {
                "max_linear_velocity_default",
                "max_angular_velocity_default",
            }:
                settings = self.settings_manager
                runtime.motion.set_velocity_limits(
                    settings.get("max_linear_velocity_default"),
                    settings.get("max_angular_velocity_default"),
                )

    def add(self, robot: Robot) -> Robot:
        """Add a robot and immediately start its independent SangamIO session."""
        return self._add(robot, DEFAULT_CONTROLLER_IDS, persist=True)

    def set_name(self, ip: str, name: str) -> bool:
        """Rename one managed robot and persist the updated display identity."""
        runtime = self._runtime.get(ip)
        robot = self._robots.get(ip)
        if runtime is None or robot is None:
            return False
        name = name.strip()
        if not name or name == robot.name:
            return False
        self._robots[ip] = Robot(ip, name)
        self._persist()
        self.robot_name_changed.emit(ip, name)
        return True

    def _default_robot_name(self) -> str:
        existing_names = {robot.name for robot in self._robots.values()}
        index = 1
        while f"Robot #{index}" in existing_names:
            index += 1
        return f"Robot #{index}"

    def _add(self, robot: Robot, controller_ids, persist: bool) -> Robot:
        if not isinstance(robot, Robot):
            raise TypeError("RobotManager.add expects a Robot instance")
        try:
            ip = str(ipaddress.IPv4Address(robot.ip))
        except (ipaddress.AddressValueError, TypeError) as error:
            raise ValueError(f"Invalid robot IPv4 address: {robot.ip!r}") from error

        current = self._robots.get(ip)
        if current is not None:
            return current

        name = robot.name.strip() or self._default_robot_name()
        robot = Robot(ip, name)
        state = RobotRuntimeState()
        command_stop_interval = (
            self.settings_manager.get("command_stop_repeat_interval_ms")
            if self.settings_manager is not None
            else DEFAULT_SETTINGS.command_stop_repeat_interval_ms
        )
        motion = MotionControlLogic(
            self,
            command_stop_repeat_interval_ms=command_stop_interval,
            max_linear_velocity=(self.settings_manager.get("max_linear_velocity_default") if self.settings_manager else DEFAULT_SETTINGS.max_linear_velocity_default),
            max_angular_velocity=(self.settings_manager.get("max_angular_velocity_default") if self.settings_manager else DEFAULT_SETTINGS.max_angular_velocity_default),
            default_speed_percent=(self.settings_manager.get("default_speed_percent") if self.settings_manager else DEFAULT_SETTINGS.default_speed_percent),
        )
        session = RobotSession(
            ip,
            self.port,
            receiver=self.telemetry_receiver,
            parent=self,
            settings_manager=self.settings_manager,
        )
        runtime = _RobotRuntime(
            session=session,
            motion=motion,
            state=state,
            controller_ids=set(controller_ids),
        )
        self._robots[ip] = robot
        self._runtime[ip] = runtime
        self._session_ips[session] = ip

        session.connection_status.connect(self._on_session_connection_status)
        session.telemetry_status_changed.connect(
            lambda status, message, robot_ip=ip:
                self._on_session_telemetry_status(robot_ip, status, message)
        )
        session.sensor_data_received.connect(self._on_session_sensor_data)
        motion.velocity_changed.connect(
            lambda linear, angular, robot_ip=ip: self.send_command(
                robot_ip,
                {
                    "type": "ComponentControl",
                    "id": "drive",
                    "action": {
                        "type": "Configure",
                        "config": {
                            "linear": {"F32": linear},
                            "angular": {"F32": angular},
                        },
                    },
                },
            )
        )
        motion.motor_command_requested.connect(
            lambda enabled, robot_ip=ip: self.send_command(
                robot_ip,
                {
                    "type": "ComponentControl",
                    "id": "drive",
                    "action": {"type": "Enable" if enabled else "Disable"},
                },
            )
        )
        motion.emergency_stop_requested.connect(
            lambda robot_ip=ip: self.send_command(
                robot_ip,
                {
                    "type": "ComponentControl",
                    "id": "drive",
                    "action": {"type": "Reset"},
                },
            )
        )

        self.robots_changed.emit(self.robots)
        self.robot_state_changed.emit(ip, state)
        if persist:
            self._persist()
        if self._started:
            if not self.telemetry_receiver.isRunning():
                self.telemetry_receiver.start()
            session.start()
        return robot

    def remove(self, ip: str) -> bool:
        """Stop one robot safely and remove its runtime and identity."""
        try:
            ip = str(ipaddress.IPv4Address(ip))
        except (ipaddress.AddressValueError, TypeError):
            return False
        runtime = self._runtime.get(ip)
        if runtime is None:
            return False

        self._stop_runtime(runtime, "manager:remove")
        del self._runtime[ip]
        del self._robots[ip]
        self._persist()
        self.robot_removed.emit(ip)
        self.robots_changed.emit(self.robots)
        return True

    def set_controller_ids(self, ip: str, controller_ids):
        runtime = self._runtime.get(ip)
        if runtime is None:
            return False
        if isinstance(controller_ids, str):
            controller_ids = (controller_ids,)
        try:
            updated = {controller_id for controller_id in controller_ids}
        except TypeError as error:
            raise ValueError("Controller IDs must be an iterable of strings") from error
        if any(
            not isinstance(controller_id, str) or not controller_id
            for controller_id in updated
        ):
            raise ValueError("Controller IDs must be non-empty strings")
        if updated == runtime.controller_ids:
            return True
        runtime.controller_ids = updated
        self._persist()
        self.controller_assignments_changed.emit(ip, self.get_controller_ids(ip))
        return True

    def _persist(self):
        assignments = {
            ip: {
                "name": self._robots[ip].name,
                "controllers": tuple(sorted(runtime.controller_ids)),
            }
            for ip, runtime in self._runtime.items()
        }
        try:
            self._store.save(assignments)
        except OSError:
            logger.exception("Could not save managed robot configuration")

    def _stop_runtime(self, runtime: _RobotRuntime, source: str):
        runtime.motion.set_action(ControllerAction.EMERGENCY_STOP, source, True)
        runtime.motion.set_action(ControllerAction.EMERGENCY_STOP, source, False)
        runtime.session.stop()
        runtime.motion.reset()
        self._session_ips.pop(runtime.session, None)
        runtime.session.deleteLater()
        runtime.motion.deleteLater()

    def send_command(self, ip: str, command: dict) -> bool:
        runtime = self._runtime.get(ip)
        if runtime is None:
            return False
        return runtime.session.send_command(command)

    def stop(self):
        """Stop all sessions and the shared sensor receiver on application exit."""
        self._started = False
        runtimes = tuple(self._runtime.values())
        for runtime in runtimes:
            runtime.motion.set_action(
                ControllerAction.EMERGENCY_STOP, "manager:shutdown", True
            )
            runtime.motion.set_action(
                ControllerAction.EMERGENCY_STOP, "manager:shutdown", False
            )
            runtime.session.request_stop()
        for runtime in runtimes:
            runtime.session.wait()
            runtime.motion.reset()
            self._session_ips.pop(runtime.session, None)
            runtime.session.deleteLater()
            runtime.motion.deleteLater()
        self._runtime.clear()
        self.telemetry_receiver.stop()

    @pyqtSlot(bool, str)
    def _on_session_connection_status(self, connected: bool, message: str):
        ip = self._session_ips.get(self.sender())
        if ip is None:
            return
        runtime = self._runtime.get(ip)
        if runtime is None:
            return
        if connected:
            runtime.tcp_connection = "connected"
        elif message.lower().startswith("connecting"):
            runtime.tcp_connection = "connecting"
        else:
            runtime.tcp_connection = "disconnected"
        runtime.tcp_message = message
        self._publish_connection_state(ip, runtime)

    def _on_session_telemetry_status(self, ip: str, status: str, message: str):
        runtime = self._runtime.get(ip)
        if runtime is None:
            return
        runtime.telemetry_health = status
        runtime.telemetry_message = message
        self._publish_connection_state(ip, runtime)

    def _publish_connection_state(self, ip: str, runtime: _RobotRuntime):
        if runtime.tcp_connection == "disconnected":
            connection = "disconnected"
            message = runtime.tcp_message
        elif runtime.tcp_connection == "connecting":
            connection = "connecting"
            message = runtime.tcp_message
        elif runtime.telemetry_health == "no_telemetry":
            connection = "no_telemetry"
            message = runtime.telemetry_message
        else:
            connection = "connected"
            message = runtime.tcp_message
        battery_level = runtime.state.battery_level
        battery_voltage = runtime.state.battery_voltage
        is_charging = runtime.state.is_charging
        if runtime.tcp_connection == "disconnected":
            battery_level = None
            battery_voltage = None
            is_charging = None
        runtime.state = RobotRuntimeState(
            connection=connection,
            message=message,
            battery_level=battery_level,
            battery_voltage=battery_voltage,
            is_charging=is_charging,
        )
        self.robot_state_changed.emit(ip, runtime.state)

    @pyqtSlot(dict)
    def _on_session_sensor_data(self, data: dict):
        ip = self._session_ips.get(self.sender())
        if ip is None:
            return
        runtime = self._runtime.get(ip)
        if runtime is None:
            return
        old = runtime.state
        if any(
            key in data
            for key in ("battery_level", "battery_voltage", "is_charging")
        ):
            updated = RobotRuntimeState(
                connection=old.connection,
                message=old.message,
                battery_level=data.get("battery_level", old.battery_level),
                battery_voltage=data.get("battery_voltage", old.battery_voltage),
                is_charging=data.get("is_charging", old.is_charging),
            )
            if updated != old:
                runtime.state = updated
                self.robot_state_changed.emit(ip, updated)
        self.robot_sensors_received.emit(ip, data)
