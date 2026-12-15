"""Coordinate Sangam UDP scans, periodic discovery, and optional auto-add."""

import logging
import math
import time
from collections.abc import Callable

from PyQt5.QtCore import QObject, QTimer, pyqtSignal

from core.network.discovery.sangam_scanner import SangamDiscoveryWorker
from core.robots.manager import RobotManager
from core.robots.models import Robot
from core.settings.model import DEFAULT_SETTINGS

logger = logging.getLogger(__name__)


class SangamDiscoveryService(QObject):
    """Own discovery scheduling and network work outside the UI layer."""

    scan_started = pyqtSignal(str, int, float)
    scan_completed = pyqtSignal(list, int)
    scan_failed = pyqtSignal(str)
    scanning_changed = pyqtSignal(bool)
    countdown_changed = pyqtSignal(int)

    def __init__(
        self,
        robot_manager: RobotManager | None,
        settings_manager,
        broadcast_provider: Callable[[], str | list[str]],
        parent=None,
    ):
        super().__init__(parent)
        self.robot_manager = robot_manager
        self.settings_manager = settings_manager
        self.broadcast_provider = broadcast_provider
        self._auto_enabled = self._get_setting(
            "sangam_auto_discovery_robots",
            DEFAULT_SETTINGS.sangam_auto_discovery_robots,
        )
        self._ready = False
        self._stopping = False
        self._worker = None
        self._next_scan_at = None

        self._interval_timer = QTimer(self)
        self._interval_timer.timeout.connect(self._start_periodic_scan)
        self._countdown_timer = QTimer(self)
        self._countdown_timer.timeout.connect(self._publish_countdown)

        if settings_manager is not None:
            settings_manager.setting_changed.connect(self._on_setting_changed)

    @property
    def scanning(self) -> bool:
        return self._worker is not None

    def initialize(self):
        """Start configured background discovery after the UI is assembled."""
        self._ready = True
        if self._auto_enabled:
            self._schedule_next_scan()
            self.request_scan()
        else:
            self.countdown_changed.emit(-1)

    def request_scan(self) -> bool:
        """Start one scan using the latest selected broadcast and app settings."""
        if self._stopping or self.scanning:
            return False

        try:
            broadcasts = self.broadcast_provider()
            if isinstance(broadcasts, str):
                broadcasts = [broadcasts]
            broadcasts = list(dict.fromkeys(broadcasts))
            port = self._get_setting(
                "sangam_discovery_port", DEFAULT_SETTINGS.sangam_discovery_port
            )
            timeout = self._get_setting(
                "sangam_discovery_timeout", DEFAULT_SETTINGS.sangam_discovery_timeout
            )
        except (OSError, ValueError) as error:
            logger.exception("Could not prepare Sangam discovery")
            self.scan_failed.emit(str(error))
            return False

        logger.debug(
            "Starting Sangam scan: broadcasts=%s port=%d timeout=%.2fs",
            broadcasts,
            port,
            timeout,
        )
        worker = SangamDiscoveryWorker(
            broadcasts, port=port, timeout=timeout, parent=self
        )
        self._worker = worker
        self.scanning_changed.emit(True)
        self.scan_started.emit(", ".join(broadcasts), port, timeout)
        worker.scan_finished.connect(self._on_scan_completed)
        worker.scan_failed.connect(self._on_scan_failed)
        worker.finished.connect(lambda current=worker: self._on_worker_finished(current))
        worker.start()
        return True

    def set_auto_discovery_enabled(self, enabled: bool):
        """Enable or disable scheduled scans and automatic robot registration."""
        enabled = bool(enabled)
        if enabled == self._auto_enabled:
            return
        self._auto_enabled = enabled
        if not self._ready:
            return
        if enabled:
            self._schedule_next_scan()
            self.request_scan()
        else:
            self._stop_periodic_discovery()

    def _start_periodic_scan(self):
        if not self._auto_enabled or self._stopping:
            return
        self._schedule_next_scan()
        self.request_scan()

    def _schedule_next_scan(self):
        interval = self._get_setting(
            "sangam_auto_discovery_interval",
            DEFAULT_SETTINGS.sangam_auto_discovery_interval,
        )
        self._interval_timer.start(interval * 1000)
        self._next_scan_at = time.monotonic() + interval
        if not self._countdown_timer.isActive():
            self._countdown_timer.start(1000)
        self._publish_countdown()

    def _publish_countdown(self):
        if self._next_scan_at is None:
            self.countdown_changed.emit(-1)
            return
        remaining = max(0, math.ceil(self._next_scan_at - time.monotonic()))
        self.countdown_changed.emit(remaining)

    def _on_setting_changed(self, key: str, value):
        if key == "sangam_auto_discovery_robots":
            self.set_auto_discovery_enabled(value)
        elif key == "sangam_auto_discovery_interval" and self._auto_enabled:
            self._schedule_next_scan()

    def _on_scan_completed(self, results: list):
        added = self._auto_add_devices(
            address for address, _mac, _uptime in results
        )
        logger.debug(
            "Sangam scan completed: devices=%d auto_added=%d",
            len(results),
            added,
        )
        self.scan_completed.emit(results, added)

    def _on_scan_failed(self, message: str):
        logger.debug("Sangam scan failed: %s", message)
        self.scan_failed.emit(message)

    def _auto_add_devices(self, addresses) -> int:
        if self.robot_manager is None or not self._auto_enabled:
            return 0
        added = 0
        for address in addresses:
            if self.robot_manager.get(address) is not None:
                continue
            try:
                self.robot_manager.add(Robot(ip=address))
            except (TypeError, ValueError):
                logger.exception("Could not add discovered Sangam robot %s", address)
                continue
            logger.debug("Automatically added Sangam robot %s", address)
            added += 1
        return added

    def _on_worker_finished(self, worker):
        if worker is not self._worker:
            return
        self._worker = None
        worker.deleteLater()
        self.scanning_changed.emit(False)

    def _stop_periodic_discovery(self):
        self._interval_timer.stop()
        self._countdown_timer.stop()
        self._next_scan_at = None
        self._publish_countdown()

    def _get_setting(self, key: str, default):
        if self.settings_manager is None:
            return default
        return self.settings_manager.get(key)

    def stop(self):
        """Stop timers and wait for the active worker during app shutdown."""
        self._stopping = True
        self._stop_periodic_discovery()
        worker = self._worker
        if worker is None:
            return
        worker.requestInterruption()
        worker.wait()
        self._worker = None
        worker.deleteLater()
        self.scanning_changed.emit(False)
