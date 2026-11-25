"""Own the TCP connection and deliver short-lived SangamIO commands."""

import errno
import logging
import select
import socket
import struct
import sys
import os
import threading
import time
from collections import deque

from PyQt5.QtCore import QThread, pyqtSignal

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", ".."))
from proto import sangamio_pb2

logger = logging.getLogger(__name__)
TCP_CONNECT_TIMEOUT_SECONDS = 1.5
TCP_SEND_TIMEOUT_SECONDS = 0.5
MAX_PENDING_COMMANDS = 128
MAX_COMMAND_AGE_SECONDS = 0.25
COMMAND_CHECK_INTERVAL_SECONDS = 0.5


class CommandSender(QThread):
    connection_status = pyqtSignal(bool, str)

    def __init__(self, host: str, port: int, parent=None):
        super().__init__(parent)
        self.host, self.port = host, int(port)
        self._running = True
        self._stop_event = threading.Event()
        self._condition = threading.Condition()
        self._connection_lock = threading.Lock()
        self._connected = False
        self._socket = None
        self._commands = deque()

    def run(self):
        while self._running:
            self.connection_status.emit(False, f"Connecting to {self.host}:{self.port}...")
            if not self._connect():
                if self._running:
                    self.connection_status.emit(False, "TCP connection failed; retrying...")
                    self._stop_event.wait(1.0)
                continue
            self.connection_status.emit(True, f"Connected to {self.host} (UDP telemetry active)")
            next_check = time.monotonic()
            while self._running or self._has_commands():
                if not self._send_pending():
                    if self._running:
                        self.connection_status.emit(False, "TCP send failed; reconnecting...")
                    break
                now = time.monotonic()
                if self._running and now >= next_check:
                    if not self._is_connected():
                        self.connection_status.emit(False, "TCP disconnected; reconnecting...")
                        break
                    next_check = now + COMMAND_CHECK_INTERVAL_SECONDS
                with self._condition:
                    if self._running and not self._commands:
                        self._condition.wait(COMMAND_CHECK_INTERVAL_SECONDS)
            self._close_socket()
            if self._running:
                self._stop_event.wait(1.0)
        self._close_socket()

    def _connect(self) -> bool:
        sock = None
        try:
            sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
            sock.setblocking(False)
            result = sock.connect_ex((self.host, self.port))
            pending = {
                errno.EINPROGRESS, errno.EWOULDBLOCK, errno.EALREADY, errno.EINTR,
                getattr(errno, "WSAEWOULDBLOCK", 10035),
                getattr(errno, "WSAEINPROGRESS", 10036),
                getattr(errno, "WSAEALREADY", 10037), getattr(errno, "WSAEINTR", 10004),
            }
            deadline = time.monotonic() + TCP_CONNECT_TIMEOUT_SECONDS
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
                    _, writable, exceptional = select.select([], [sock], [sock], min(0.05, remaining))
                    if exceptional or writable:
                        error = sock.getsockopt(socket.SOL_SOCKET, socket.SO_ERROR)
                        if error:
                            raise OSError(error, "TCP connect failed")
                        break
            sock.setblocking(True)
            sock.settimeout(TCP_SEND_TIMEOUT_SECONDS)
            sock.setsockopt(socket.IPPROTO_TCP, socket.TCP_NODELAY, 1)
            self._socket = sock
            with self._connection_lock:
                self._connected = True
            logger.info("TCP connected to %s:%s", self.host, self.port)
            return True
        except OSError as error:
            logger.debug("TCP connection to %s failed: %s", self.host, error)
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
            return not exceptional and not (readable and sock.recv(1, socket.MSG_PEEK) == b"")
        except (OSError, ValueError):
            return False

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
        try:
            msg = sangamio_pb2.Message(topic="command")
            ctrl = msg.command.component_control
            ctrl.id = command.get("id", "")
            action_data = command.get("action", {})
            if isinstance(action_data, str):
                action_type, config = action_data.lower(), {}
            else:
                action_type = action_data.get("type", "enable").lower()
                config = action_data.get("config", {})
            action_types = {
                "enable": sangamio_pb2.ComponentAction.ENABLE,
                "disable": sangamio_pb2.ComponentAction.DISABLE,
                "reset": sangamio_pb2.ComponentAction.RESET,
                "configure": sangamio_pb2.ComponentAction.CONFIGURE,
            }
            if action_type not in action_types:
                raise ValueError(f"Unsupported component action: {action_type}")
            ctrl.action.type = action_types[action_type]
            for key, value in config.items():
                sensor = sangamio_pb2.SensorValue()
                self._set_sensor_value(sensor, value)
                ctrl.action.config[key].CopyFrom(sensor)
            body = msg.SerializeToString()
            payload = struct.pack(">I", len(body)) + body
            is_drive = ctrl.id == "drive" and action_type == "configure"
            is_zero = is_drive and all(config.get(axis, {}).get("F32") == 0 for axis in ("linear", "angular"))
            safety = ctrl.id == "drive" and (action_type in ("reset", "disable") or is_zero)
            kind = "drive_config" if is_drive else "other"
            with self._connection_lock:
                if not self._connected or not self._running:
                    return False
                with self._condition:
                    if is_drive:
                        self._commands = deque(item for item in self._commands if item[1] != "drive_config")
                    if len(self._commands) >= MAX_PENDING_COMMANDS:
                        if not safety:
                            return False
                        self._commands.clear()
                    item = (payload, kind, safety, time.monotonic())
                    (self._commands.appendleft if safety else self._commands.append)(item)
                    self._condition.notify()
            return True
        except Exception:
            logger.exception("Could not queue command for %s", self.host)
            return False

    def _send_pending(self) -> bool:
        while True:
            with self._condition:
                if not self._commands:
                    return True
                payload, kind, _safety, queued_at = self._commands.popleft()
            if time.monotonic() - queued_at > MAX_COMMAND_AGE_SECONDS:
                logger.debug("Discarded expired %s command for %s", kind, self.host)
                continue
            try:
                self._socket.sendall(payload)
                logger.debug("TCP accepted %s command for %s %.1f ms after enqueue", kind, self.host, (time.monotonic() - queued_at) * 1000)
            except (AttributeError, OSError):
                logger.exception("Failed to send command to %s", self.host)
                return False

    def _has_commands(self):
        with self._condition:
            return bool(self._commands)

    def _set_sensor_value(self, sensor, value):
        fields = {"Bool": "bool_val", "U8": "u32_val", "U16": "u32_val", "U32": "u32_val", "U64": "u64_val", "I8": "i32_val", "I16": "i32_val", "I32": "i32_val", "I64": "i64_val", "F32": "f32_val", "F64": "f64_val", "String": "string_val"}
        if isinstance(value, dict):
            for key, field in fields.items():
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
