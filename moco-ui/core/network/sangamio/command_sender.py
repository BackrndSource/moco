"""Own the TCP connection and deliver short-lived SangamIO commands."""

import errno
import logging
import math
import select
import socket
import struct
import sys
import threading
import time
from collections import deque

from PyQt5.QtCore import QThread, pyqtSignal

from core.settings.model import DEFAULT_SETTINGS
from proto import sangamio_pb2

logger = logging.getLogger(__name__)
SENSOR_VALUE_FIELDS = {
    "Bool": "bool_val",
    "U8": "u32_val",
    "U16": "u32_val",
    "U32": "u32_val",
    "U64": "u64_val",
    "I8": "i32_val",
    "I16": "i32_val",
    "I32": "i32_val",
    "I64": "i64_val",
    "F32": "f32_val",
    "F64": "f64_val",
    "String": "string_val",
}


class CommandSender(QThread):
    connection_status = pyqtSignal(bool, str)

    def __init__(self, host: str, port: int, parent=None, settings_manager=None):
        super().__init__(parent)
        self.host, self.port = host, int(port)
        self._running = True
        self._stop_event = threading.Event()
        self._reconnect_requested = threading.Event()
        self._reconnect_reason_lock = threading.Lock()
        self._reconnect_reason = None
        self._keepalive_update_requested = threading.Event()
        self._applied_keepalive_settings = None
        self._condition = threading.Condition()
        self._connection_lock = threading.Lock()
        self._connected = False
        self._socket = None
        self._commands = deque()
        self._settings = settings_manager
        self._setting_values = (
            {
                key: settings_manager.get(key)
                for key in (
                    "tcp_connect_timeout",
                    "command_tcp_send_timeout",
                    "tcp_retry_interval",
                    "command_queue_limit",
                    "command_max_age",
                    "tcp_socket_check_interval",
                    "tcp_keepalive_idle_seconds",
                    "tcp_keepalive_interval_seconds",
                    "tcp_keepalive_probe_count",
                )
            }
            if settings_manager is not None
            else {
                "tcp_connect_timeout": DEFAULT_SETTINGS.tcp_connect_timeout,
                "command_tcp_send_timeout": DEFAULT_SETTINGS.command_tcp_send_timeout,
                "tcp_retry_interval": DEFAULT_SETTINGS.tcp_retry_interval,
                "command_queue_limit": DEFAULT_SETTINGS.command_queue_limit,
                "command_max_age": DEFAULT_SETTINGS.command_max_age,
                "tcp_socket_check_interval": DEFAULT_SETTINGS.tcp_socket_check_interval,
                "tcp_keepalive_idle_seconds": DEFAULT_SETTINGS.tcp_keepalive_idle_seconds,
                "tcp_keepalive_interval_seconds": DEFAULT_SETTINGS.tcp_keepalive_interval_seconds,
                "tcp_keepalive_probe_count": DEFAULT_SETTINGS.tcp_keepalive_probe_count,
            }
        )
        if settings_manager is not None:
            settings_manager.setting_changed.connect(self._on_setting_changed)

    def _on_setting_changed(self, key, value):
        if key in self._setting_values:
            with self._condition:
                self._setting_values[key] = value
                if key.startswith("tcp_keepalive_"):
                    self._keepalive_update_requested.set()
                    self._condition.notify_all()

    def run(self):
        while self._running:
            self.connection_status.emit(
                False, f"Connecting to {self.host}:{self.port}..."
            )
            if not self._connect():
                if self._running:
                    retry_interval = self._setting_values["tcp_retry_interval"]
                    logger.debug(
                        "TCP connection attempt to %s:%s failed; retrying in %.2f s",
                        self.host,
                        self.port,
                        retry_interval,
                    )
                    self.connection_status.emit(
                        False, "TCP connection failed; retrying..."
                    )
                    self._stop_event.wait(retry_interval)
                continue
            self.connection_status.emit(True, f"TCP connected to {self.host}")
            next_check = time.monotonic()
            while self._running or self._has_commands():
                if self._reconnect_requested.is_set():
                    reason = self._take_reconnect_reason()
                    self._report_disconnected(reason, f"{reason}; reconnecting...")
                    break
                if not self._send_pending():
                    if self._reconnect_requested.is_set():
                        continue
                    if self._running:
                        self._report_disconnected(
                            "TCP command send failed",
                            "TCP send failed; reconnecting...",
                        )
                    break
                self._apply_keepalive_update()
                now = time.monotonic()
                if self._running and now >= next_check:
                    if not self._is_connected():
                        self._report_disconnected(
                            "TCP keepalive/socket health check failed",
                            "TCP disconnected; reconnecting...",
                        )
                        break
                    next_check = now + self._setting_values["tcp_socket_check_interval"]
                with self._condition:
                    if self._running and not self._commands:
                        self._condition.wait(
                            self._setting_values["tcp_socket_check_interval"]
                        )
            self._close_socket()
            if self._running:
                self._stop_event.wait(self._setting_values["tcp_retry_interval"])
        self._close_socket()

    def _report_disconnected(self, reason: str, status_message: str):
        """Log the loss of an established TCP connection and publish its state."""
        logger.info("TCP disconnected from %s:%s: %s", self.host, self.port, reason)
        self.connection_status.emit(False, status_message)

    def _connect(self) -> bool:
        sock = None
        try:
            sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
            sock.setblocking(False)
            result = sock.connect_ex((self.host, self.port))
            pending = {
                errno.EINPROGRESS,
                errno.EWOULDBLOCK,
                errno.EALREADY,
                errno.EINTR,
                getattr(errno, "WSAEWOULDBLOCK", 10035),
                getattr(errno, "WSAEINPROGRESS", 10036),
                getattr(errno, "WSAEALREADY", 10037),
                getattr(errno, "WSAEINTR", 10004),
            }
            deadline = time.monotonic() + self._setting_values["tcp_connect_timeout"]
            if result not in (0, errno.EISCONN):
                if result not in pending:
                    raise OSError(result, "TCP connect failed")
                while True:
                    if self._stop_event.is_set():
                        sock.close()
                        return False
                    remaining = deadline - time.monotonic()
                    if remaining <= 0:
                        raise socket.timeout("TCP connect timed out")
                    _, writable, exceptional = select.select(
                        [], [sock], [sock], min(0.05, remaining)
                    )
                    if exceptional or writable:
                        error = sock.getsockopt(socket.SOL_SOCKET, socket.SO_ERROR)
                        if error:
                            raise OSError(error, "TCP connect failed")
                        break
            sock.setblocking(True)
            sock.settimeout(self._setting_values["command_tcp_send_timeout"])
            sock.setsockopt(socket.IPPROTO_TCP, socket.TCP_NODELAY, 1)
            self._configure_keepalive(sock)
            self._socket = sock
            with self._connection_lock:
                self._connected = True
            logger.info("TCP connected to %s:%s", self.host, self.port)
            return True
        except OSError as error:
            logger.debug(
                "TCP connection attempt to %s:%s failed: %s",
                self.host,
                self.port,
                error,
            )
            if sock is not None:
                sock.close()
            self._socket = None
            return False

    def _is_connected(self) -> bool:
        sock = self._socket
        try:
            if sock is None or sock.fileno() < 0:
                return False
            readable, _, exceptional = select.select([sock], [], [sock], 0)
            if exceptional:
                logger.debug("TCP socket exception reported for %s", self.host)
                return False
            if readable and sock.recv(1, socket.MSG_PEEK) == b"":
                logger.debug("TCP peer closed the connection to %s", self.host)
                return False
            return True
        except (OSError, ValueError) as error:
            logger.debug("TCP liveness check failed for %s: %s", self.host, error)
            return False

    def _keepalive_settings(self):
        return (
            self._setting_values["tcp_keepalive_idle_seconds"],
            self._setting_values["tcp_keepalive_interval_seconds"],
            self._setting_values["tcp_keepalive_probe_count"],
        )

    def _configure_keepalive(self, sock):
        idle_seconds, interval_seconds, probe_count = self._keepalive_settings()
        try:
            sock.setsockopt(socket.SOL_SOCKET, socket.SO_KEEPALIVE, 1)
        except OSError:
            logger.exception("Could not enable TCP keepalive for %s", self.host)
            return

        if sys.platform == "win32":
            control_code = getattr(socket, "SIO_KEEPALIVE_VALS", None)
            if control_code is not None and hasattr(sock, "ioctl"):
                try:
                    sock.ioctl(
                        control_code,
                        (
                            1,
                            math.ceil(idle_seconds * 1000),
                            math.ceil(interval_seconds * 1000),
                        ),
                    )
                except (OSError, TypeError, ValueError):
                    logger.exception(
                        "Could not configure Windows TCP keepalive timers for %s",
                        self.host,
                    )
            else:
                logger.debug(
                    "Windows socket API does not expose per-socket keepalive timers"
                )
            probe_option = getattr(socket, "TCP_KEEPCNT", None)
            if probe_option is not None:
                try:
                    sock.setsockopt(socket.IPPROTO_TCP, probe_option, int(probe_count))
                except OSError:
                    logger.debug(
                        "Could not set the Windows TCP keepalive probe count for %s",
                        self.host,
                        exc_info=True,
                    )
            else:
                logger.debug(
                    "Windows socket API does not expose a per-socket keepalive probe count"
                )
        else:
            idle_option = getattr(
                socket, "TCP_KEEPIDLE", getattr(socket, "TCP_KEEPALIVE", None)
            )
            options = (
                (idle_option, math.ceil(idle_seconds)),
                (
                    getattr(socket, "TCP_KEEPINTVL", None),
                    math.ceil(interval_seconds),
                ),
                (getattr(socket, "TCP_KEEPCNT", None), probe_count),
            )
            for option, value in options:
                if option is None:
                    continue
                try:
                    sock.setsockopt(socket.IPPROTO_TCP, option, int(value))
                except OSError:
                    logger.debug(
                        "Could not set TCP keepalive option %s for %s",
                        option,
                        self.host,
                        exc_info=True,
                    )

        self._applied_keepalive_settings = (
            idle_seconds,
            interval_seconds,
            probe_count,
        )
        logger.debug(
            "TCP keepalive configured for %s: idle=%.2fs interval=%.2fs probes=%s",
            self.host,
            idle_seconds,
            interval_seconds,
            probe_count,
        )

    def _apply_keepalive_update(self):
        if not self._keepalive_update_requested.is_set():
            return
        self._keepalive_update_requested.clear()
        sock = self._socket
        if sock is None:
            return
        settings = self._keepalive_settings()
        if settings != self._applied_keepalive_settings:
            self._configure_keepalive(sock)

    def request_reconnect(self, reason: str):
        """Request a thread-owned socket close and automatic reconnect."""
        with self._connection_lock:
            if not self._running:
                return
            with self._reconnect_reason_lock:
                self._reconnect_reason = str(reason)
                self._reconnect_requested.set()
            self._connected = False
        with self._condition:
            self._commands.clear()
            self._condition.notify_all()
        logger.debug("Requested TCP reconnect for %s: %s", self.host, reason)

    def _take_reconnect_reason(self):
        with self._reconnect_reason_lock:
            reason = self._reconnect_reason or "Connection health check failed"
            self._reconnect_reason = None
            self._reconnect_requested.clear()
            return reason

    def _close_socket(self):
        sock, self._socket = self._socket, None
        with self._connection_lock:
            self._connected = False
        if sock is not None:
            try:
                sock.close()
            except OSError:
                pass
        with self._condition:
            self._commands.clear()
            self._condition.notify_all()

    def send_command(self, command: dict) -> bool:
        """Queue a command for the thread that owns this TCP socket."""
        try:
            message = sangamio_pb2.Message(topic="command")
            component_control = message.command.component_control
            component_control.id = command.get("id", "")
            action_data = command.get("action", {})
            if isinstance(action_data, str):
                action_type, config_data = action_data.lower(), {}
            else:
                action_type = action_data.get("type", "enable").lower()
                config_data = action_data.get("config", {})
            action_types = {
                "enable": sangamio_pb2.ComponentAction.ENABLE,
                "disable": sangamio_pb2.ComponentAction.DISABLE,
                "reset": sangamio_pb2.ComponentAction.RESET,
                "configure": sangamio_pb2.ComponentAction.CONFIGURE,
            }
            if action_type not in action_types:
                raise ValueError(f"Unsupported component action: {action_type}")
            component_control.action.type = action_types[action_type]
            for key, value in config_data.items():
                sensor = sangamio_pb2.SensorValue()
                self._set_sensor_value(sensor, value)
                component_control.action.config[key].CopyFrom(sensor)
            protobuf_payload = message.SerializeToString()
            payload = struct.pack(">I", len(protobuf_payload)) + protobuf_payload
            is_drive_config = (
                component_control.id == "drive" and action_type == "configure"
            )
            is_zero_velocity = is_drive_config and all(
                config_data.get(axis, {}).get("F32") == 0
                for axis in ("linear", "angular")
            )
            is_safety_command = component_control.id == "drive" and (
                action_type in ("reset", "disable") or is_zero_velocity
            )
            kind = "drive_config" if is_drive_config else "other"
            with self._connection_lock:
                if (
                    not self._connected
                    or not self._running
                    or self._reconnect_requested.is_set()
                ):
                    return False
                with self._condition:
                    if is_drive_config:
                        self._commands = deque(
                            item for item in self._commands if item[1] != "drive_config"
                        )
                    if (
                        len(self._commands)
                        >= self._setting_values["command_queue_limit"]
                    ):
                        if not is_safety_command:
                            return False
                        self._commands.clear()
                    item = (
                        payload,
                        kind,
                        is_safety_command,
                        time.monotonic(),
                    )
                    if is_safety_command:
                        self._commands.appendleft(item)
                    else:
                        self._commands.append(item)
                    self._condition.notify()
            return True
        except Exception:
            logger.exception("Could not queue command for %s", self.host)
            return False

    def _send_pending(self) -> bool:
        while True:
            if self._reconnect_requested.is_set():
                return False
            with self._condition:
                if not self._commands:
                    return True
                payload, kind, _safety, queued_at = self._commands.popleft()
            if time.monotonic() - queued_at > self._setting_values["command_max_age"]:
                logger.debug("Discarded expired %s command for %s", kind, self.host)
                continue
            try:
                self._socket.sendall(payload)
                elapsed_ms = (time.monotonic() - queued_at) * 1000
                logger.debug(
                    "TCP accepted %s command for %s %.1f ms after enqueue",
                    kind,
                    self.host,
                    elapsed_ms,
                )
            except (AttributeError, OSError):
                logger.exception("Failed to send command to %s", self.host)
                return False

    def _has_commands(self):
        with self._condition:
            return bool(self._commands)

    def _set_sensor_value(self, sensor, value):
        if isinstance(value, dict):
            for key, field in SENSOR_VALUE_FIELDS.items():
                if key in value:
                    setattr(sensor, field, value[key])
                    return
        elif isinstance(value, bool):
            sensor.bool_val = value
        elif isinstance(value, int):
            sensor.i32_val = value
        elif isinstance(value, float):
            sensor.f32_val = value
        elif isinstance(value, str):
            sensor.string_val = value

    def request_stop(self):
        with self._connection_lock:
            self._running = False
        self._stop_event.set()
        with self._condition:
            self._commands = deque(item for item in self._commands if item[2])
            self._condition.notify_all()

    def stop(self):
        self.request_stop()
        self.wait()
