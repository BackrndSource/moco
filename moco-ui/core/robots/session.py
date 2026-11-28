"""Compose independent TCP command and UDP telemetry components for one robot."""

import logging

from PyQt5.QtCore import QObject, pyqtSignal

from core.network.sangamio.command_sender import CommandSender
from core.network.sangamio.telemetry_processor import TelemetryProcessor
from core.network.sangamio.telemetry_receiver import TelemetryReceiver
from core.network.sangamio.telemetry_watchdog import TelemetryWatchdog
from core.settings.model import DEFAULT_SETTINGS

logger = logging.getLogger(__name__)


class RobotSession(QObject):
    connection_status = pyqtSignal(bool, str)
    sensor_data_received = pyqtSignal(dict)
    telemetry_status_changed = pyqtSignal(str, str)

    def __init__(self, host, port=None, receiver=None, parent=None, settings_manager=None):
        super().__init__(parent)
        self.host = str(host)
        self.port = int(
            port if port is not None else DEFAULT_SETTINGS.sangamio_port
        )
        self._owns_receiver = receiver is None
        self.receiver = receiver or TelemetryReceiver(self.port, settings_manager=settings_manager)
        self.command_sender = CommandSender(self.host, self.port, parent=self, settings_manager=settings_manager)
        self.telemetry_processor = TelemetryProcessor(
            self.host, self, settings_manager=settings_manager
        )
        self.telemetry_watchdog = TelemetryWatchdog(
            self.host,
            self.receiver.last_packet_received_at,
            self,
            settings_manager=settings_manager,
        )
        self.command_sender.connection_status.connect(self._on_command_status)
        self.telemetry_processor.sensor_data_received.connect(self.sensor_data_received)
        self.telemetry_watchdog.state_changed.connect(self.telemetry_status_changed)
        self.telemetry_watchdog.disconnect_requested.connect(
            self.command_sender.request_reconnect
        )
        if self._owns_receiver:
            self.receiver.receiver_status_changed.connect(self._on_receiver_status)
        self._started = False
        self._stopped = False

    def start(self):
        if self._started or self._stopped:
            return
        if not self.receiver.register(self.host, self):
            self.connection_status.emit(False, "Another connection already uses this robot IP.")
            self._stopped = True
            return
        self._started = True
        self.telemetry_processor.start()
        if self._owns_receiver:
            self.receiver.start()
        self.command_sender.start()

    def send_command(self, command: dict) -> bool:
        return self.command_sender.send_command(command)

    def enqueue_datagram(self, packet: bytes):
        """Forward a routed UDP packet to the independent telemetry decoder."""
        self.telemetry_processor.enqueue_datagram(packet)

    def request_stop(self):
        if self._stopped:
            return
        self._stopped = True
        self.telemetry_watchdog.stop()
        self.receiver.unregister(self.host, self)
        self.command_sender.request_stop()
        self.telemetry_processor.request_stop()
        if self._owns_receiver:
            self.receiver.request_stop()

    def wait(self):
        if not self._started:
            return
        self.command_sender.wait()
        self.telemetry_processor.wait()
        if self._owns_receiver and self.receiver.isRunning():
            self.receiver.wait()
        self._started = False

    def stop(self):
        self.request_stop()
        self.wait()

    def _on_receiver_status(self, ready: bool, message: str):
        if not ready:
            self.connection_status.emit(False, f"UDP telemetry unavailable: {message}")

    def _on_command_status(self, connected: bool, message: str):
        if connected:
            self.telemetry_watchdog.start()
        else:
            self.telemetry_watchdog.pause()
        self.connection_status.emit(connected, message)
