"""Shared UDP receiver for sensor streams from multiple SangamIO robots."""

import logging
import socket
import threading
import time

from PyQt5.QtCore import QThread, pyqtSignal
from core.settings.model import DEFAULT_SETTINGS

logger = logging.getLogger(__name__)


class TelemetryReceiver(QThread):
    """Bind one UDP port and dispatch packets to the matching robot session."""

    receiver_status_changed = pyqtSignal(bool, str)

    def __init__(self, port: int, parent=None, settings_manager=None):
        super().__init__(parent)
        self.port = int(port)
        self._running = True
        self._socket = None
        self._socket_timeout = (
            settings_manager.get("telemetry_socket_timeout")
            if settings_manager else DEFAULT_SETTINGS.telemetry_socket_timeout
        )
        if settings_manager is not None:
            settings_manager.setting_changed.connect(self._on_setting_changed)
        self._subscribers = {}
        self._last_packet_at = {}
        self._subscribers_lock = threading.RLock()

    def register(self, host: str, session) -> bool:
        """Route packets from host to session; reject duplicate sessions."""
        with self._subscribers_lock:
            current = self._subscribers.get(host)
            if current is not None and current is not session:
                return False
            self._subscribers[host] = session
            self._last_packet_at.pop(host, None)
            return True

    def unregister(self, host: str, session):
        with self._subscribers_lock:
            if self._subscribers.get(host) is session:
                del self._subscribers[host]
                self._last_packet_at.pop(host, None)

    def last_packet_received_at(self, host: str) -> float | None:
        """Return the monotonic arrival time of the last packet from a host."""
        with self._subscribers_lock:
            return self._last_packet_at.get(host)

    def run(self):
        udp_socket = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        self._socket = udp_socket
        try:
            udp_socket.bind(("0.0.0.0", self.port))
            udp_socket.settimeout(self._socket_timeout)
            self.receiver_status_changed.emit(True, f"UDP activo en {self.port}")
            logger.info("Shared SangamIO UDP receiver bound to port %s", self.port)

            while self._running:
                try:
                    packet, address = udp_socket.recvfrom(65536)
                except socket.timeout:
                    continue
                except OSError:
                    if self._running:
                        raise
                    break

                with self._subscribers_lock:
                    session = self._subscribers.get(address[0])
                    if session is not None:
                        self._last_packet_at[address[0]] = time.monotonic()
                if session is not None:
                    try:
                        session.enqueue_datagram(packet)
                    except Exception:
                        logger.exception(
                            "Could not process telemetry from %s", address[0]
                        )
        except OSError as error:
            if self._running:
                logger.exception("Shared SangamIO UDP receiver failed")
                self.receiver_status_changed.emit(False, str(error))
        finally:
            udp_socket.close()
            self._socket = None

    def stop(self):
        self.request_stop()
        if self.isRunning():
            self.wait()

    def request_stop(self):
        """Close the socket to request shutdown without waiting for the thread."""
        self._running = False
        udp_socket = self._socket
        if udp_socket is not None:
            try:
                udp_socket.close()
            except OSError:
                pass

    def _on_setting_changed(self, key, value):
        if key == "telemetry_socket_timeout":
            self._socket_timeout = value
