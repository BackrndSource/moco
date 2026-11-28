"""Track telemetry inactivity for one robot independently from its TCP socket."""

import logging
import time

from PyQt5.QtCore import QObject, QTimer, pyqtSignal

from core.settings.model import DEFAULT_SETTINGS

logger = logging.getLogger(__name__)


class TelemetryWatchdog(QObject):
    """Report UDP silence and request a reconnect after its configured grace."""

    state_changed = pyqtSignal(str, str)
    disconnect_requested = pyqtSignal(str)

    CHECK_INTERVAL_MS = 100

    def __init__(
        self, host, last_packet_received_at, parent=None, settings_manager=None
    ):
        super().__init__(parent)
        self.host = host
        self._last_packet_received_at = last_packet_received_at
        self._timeout = (
            settings_manager.get("telemetry_missing_timeout")
            if settings_manager is not None
            else DEFAULT_SETTINGS.telemetry_missing_timeout
        )
        self._disconnect_delay = (
            settings_manager.get("telemetry_disconnect_delay")
            if settings_manager is not None
            else DEFAULT_SETTINGS.telemetry_disconnect_delay
        )
        if settings_manager is not None:
            settings_manager.setting_changed.connect(self._on_setting_changed)

        self._timer = QTimer(self)
        self._timer.setInterval(self.CHECK_INTERVAL_MS)
        self._timer.timeout.connect(self._check)
        self._active = False
        self._initialized = False
        self._last_packet_at = 0.0
        self._state = "waiting"
        self._missing_since = None

    def start(self):
        """Start checks when the TCP connection becomes active."""
        latest_packet = self._last_packet_received_at(self.host)
        if not self._initialized:
            self._last_packet_at = latest_packet or time.monotonic()
            self._initialized = True
        elif latest_packet is not None and latest_packet > self._last_packet_at:
            self._record_recovery(latest_packet)
        elif self._state == "disconnecting":
            self._state = "no_telemetry"
            self._missing_since = time.monotonic() - self._disconnect_delay
        if self._state == "waiting":
            self._state = "receiving"
        self._active = True
        if not self._timer.isActive():
            self._timer.start()
        logger.debug(
            "UDP liveness monitoring started for %s (timeout %.2f s, reconnect grace %.2f s)",
            self.host,
            self._timeout,
            self._disconnect_delay,
        )

    def pause(self):
        """Pause checks while TCP is disconnected, retaining the UDP history."""
        self._active = False
        self._timer.stop()

    def stop(self):
        """Stop the watchdog permanently for this session."""
        self.pause()

    def _check(self):
        if not self._active:
            return

        now = time.monotonic()
        latest_packet = self._last_packet_received_at(self.host)
        if latest_packet is not None and latest_packet > self._last_packet_at:
            self._record_recovery(latest_packet)

        if self._state == "receiving" and now - self._last_packet_at >= self._timeout:
            self._state = "no_telemetry"
            self._missing_since = now
            logger.warning(
                "No UDP telemetry from %s for %.2f s; reconnect grace %.2f s started",
                self.host,
                now - self._last_packet_at,
                self._disconnect_delay,
            )
            self.state_changed.emit(
                "no_telemetry",
                f"Sin telemetría UDP durante {now - self._last_packet_at:.1f} s",
            )

        if (
            self._state == "no_telemetry"
            and self._missing_since is not None
            and now - self._missing_since >= self._disconnect_delay
        ):
            self._state = "disconnecting"
            logger.warning(
                "UDP telemetry timeout for %s; requesting TCP socket reconnect after %.2f s grace",
                self.host,
                now - self._missing_since,
            )
            self.disconnect_requested.emit(f"UDP telemetry timeout for {self.host}")

    def _record_recovery(self, received_at):
        self._last_packet_at = received_at
        if self._state in {"no_telemetry", "disconnecting"}:
            previous_state = self._state
            missing_duration = (
                time.monotonic() - self._missing_since
                if self._missing_since is not None
                else 0.0
            )
            self._state = "receiving"
            self._missing_since = None
            logger.debug(
                "UDP telemetry resumed from %s after %.2f s for %s",
                previous_state,
                missing_duration,
                self.host,
            )
            self.state_changed.emit("receiving", "Telemetría UDP activa")
        elif self._state == "waiting":
            self._state = "receiving"
            self.state_changed.emit("receiving", "Telemetría UDP activa")

    def _on_setting_changed(self, key, value):
        if key == "telemetry_missing_timeout":
            self._timeout = value
        elif key == "telemetry_disconnect_delay":
            self._disconnect_delay = value
