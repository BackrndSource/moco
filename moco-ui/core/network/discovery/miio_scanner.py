"""Background UDP broadcast discovery for Miio-compatible devices."""

import logging
import socket
import struct
import time

from PyQt5.QtCore import QThread, pyqtSignal
from core.settings.model import DEFAULT_SETTINGS

logger = logging.getLogger(__name__)

MIIO_HELLO = bytes.fromhex("21310020") + b"\xff" * 28
MIIO_PORT = 54321


class MiioDiscoveryWorker(QThread):
    """Send a Miio hello broadcast and collect valid device replies."""

    scan_finished = pyqtSignal(list)
    scan_failed = pyqtSignal(str)

    def __init__(
        self,
        broadcast: str,
        timeout: float | None = None,
        parent=None,
        port: int | None = None,
    ):
        super().__init__(parent)
        self.broadcast = broadcast
        self.port = port if port is not None else DEFAULT_SETTINGS.miio_discovery_port
        self.timeout = (
            timeout
            if timeout is not None
            else DEFAULT_SETTINGS.miio_discovery_timeout
        )

    def run(self):
        deadline = time.monotonic() + self.timeout
        found = {}
        try:
            with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as sock:
                sock.setsockopt(socket.SOL_SOCKET, socket.SO_BROADCAST, 1)
                sock.bind(("", 0))
                logger.debug(
                    "Sending Miio discovery to %s:%d (timeout %.2fs)",
                    self.broadcast,
                    self.port,
                    self.timeout,
                )
                sock.sendto(MIIO_HELLO, (self.broadcast, self.port))

                while not self.isInterruptionRequested():
                    remaining = deadline - time.monotonic()
                    if remaining <= 0:
                        break
                    sock.settimeout(min(0.1, remaining))
                    try:
                        data, address = sock.recvfrom(1024)
                    except socket.timeout:
                        continue

                    if len(data) < 16 or data[:2] != b"\x21\x31":
                        continue
                    device_id = int.from_bytes(data[8:12], "big")
                    device_timestamp = struct.unpack(">I", data[12:16])[0]
                    found[address[0]] = (address[0], device_id, device_timestamp)
                    logger.debug("Miio device discovered at %s", address[0])
        except OSError as error:
            logger.exception("Miio broadcast discovery failed")
            self.scan_failed.emit(str(error))
            return

        if not self.isInterruptionRequested():
            logger.debug("Miio discovery finished with %d device(s)", len(found))
            self.scan_finished.emit(sorted(found.values()))
