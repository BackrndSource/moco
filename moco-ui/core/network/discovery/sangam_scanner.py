"""Background UDP broadcast discovery for sangam-discovery services."""

import json
import logging
import socket
import time

from PyQt5.QtCore import QThread, pyqtSignal

from core.settings.model import DEFAULT_SETTINGS

logger = logging.getLogger(__name__)

# Keep this request synchronized with sangam-discovery/src/protocol.rs.
SANGAM_DISCOVERY_REQUEST = b"SANGAM_DISCOVER"


class SangamDiscoveryWorker(QThread):
    """Broadcast a Sangam discovery request and collect valid JSON replies."""

    scan_finished = pyqtSignal(list)
    scan_failed = pyqtSignal(str)

    def __init__(
        self,
        broadcast: str,
        port: int | None = None,
        timeout: float | None = None,
        parent=None,
    ):
        super().__init__(parent)
        self.broadcast = broadcast
        self.port = (
            port if port is not None else DEFAULT_SETTINGS.sangam_discovery_port
        )
        self.timeout = (
            timeout
            if timeout is not None
            else DEFAULT_SETTINGS.sangam_discovery_timeout
        )

    def run(self):
        deadline = time.monotonic() + self.timeout
        found = {}
        try:
            with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as sock:
                sock.setsockopt(socket.SOL_SOCKET, socket.SO_BROADCAST, 1)
                sock.bind(("", 0))
                logger.debug(
                    "Sending Sangam discovery to %s:%d (timeout %.2fs)",
                    self.broadcast,
                    self.port,
                    self.timeout,
                )
                sock.sendto(
                    SANGAM_DISCOVERY_REQUEST, (self.broadcast, self.port)
                )

                while not self.isInterruptionRequested():
                    remaining = deadline - time.monotonic()
                    if remaining <= 0:
                        break
                    sock.settimeout(min(0.1, remaining))
                    try:
                        payload, peer = sock.recvfrom(2048)
                    except socket.timeout:
                        continue

                    response = self._parse_response(payload)
                    if response is None:
                        logger.debug("Ignoring invalid Sangam reply from %s", peer)
                        continue
                    found[peer[0]] = (peer[0], response[0], response[1])
                    logger.debug(
                        "Sangam device discovered at %s (MAC %s)",
                        peer[0],
                        response[0],
                    )
        except OSError as error:
            logger.exception("Sangam broadcast discovery failed")
            self.scan_failed.emit(str(error))
            return

        if not self.isInterruptionRequested():
            logger.debug("Sangam discovery finished with %d device(s)", len(found))
            self.scan_finished.emit(sorted(found.values()))

    @staticmethod
    def _parse_response(payload: bytes) -> tuple[str, int] | None:
        try:
            response = json.loads(payload.decode("utf-8"))
        except (UnicodeDecodeError, json.JSONDecodeError):
            return None
        if not isinstance(response, dict):
            return None

        mac = response.get("mac")
        uptime_seconds = response.get("uptime_seconds")
        if (
            not isinstance(mac, str)
            or isinstance(uptime_seconds, bool)
            or not isinstance(uptime_seconds, int)
        ):
            return None
        if uptime_seconds < 0 or not _is_mac_address(mac):
            return None
        return mac.lower(), uptime_seconds


def _is_mac_address(value: str) -> bool:
    octets = value.split(":")
    return len(octets) == 6 and all(
        len(octet) == 2 and all(char in "0123456789abcdefABCDEF" for char in octet)
        for octet in octets
    )
