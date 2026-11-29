"""Background LAN scanner for devices exposing SangamIO or SSH TCP ports."""

import asyncio
import ipaddress
import logging
import time
from typing import List, Optional, Tuple

from PyQt5.QtCore import QThread, pyqtSignal
from core.settings.model import DEFAULT_SETTINGS
from core.network.discovery.network import (
    detect_local_network as _detect_local_network,
    limit_scan_network,
)

logger = logging.getLogger(__name__)


def detect_local_network(max_hosts: int | None = None):
    """Backward-compatible LAN detector; shared subnet logic lives in network.py."""
    local_ip, network = _detect_local_network()
    max_hosts = max_hosts or DEFAULT_SETTINGS.lan_max_hosts
    return local_ip, limit_scan_network(local_ip, network, max_hosts)


class _HostProbePacer:
    """Space out host probes while still allowing their connections to overlap."""

    def __init__(self, interval: float):
        self._interval = interval
        self._lock = asyncio.Lock()
        self._next_at = 0.0

    async def wait_turn(self, interrupted) -> bool:
        loop = asyncio.get_running_loop()
        async with self._lock:
            now = loop.time()
            probe_at = max(now, self._next_at)
            self._next_at = probe_at + self._interval

        while not interrupted():
            delay = probe_at - loop.time()
            if delay <= 0:
                return True
            await asyncio.sleep(min(delay, 0.05))
        return False


class LanDiscoveryWorker(QThread):
    """Scan a bounded private IPv4 network for SangamIO or SSH."""

    scan_finished = pyqtSignal(list)
    scan_failed = pyqtSignal(str)

    def __init__(
        self,
        network: ipaddress.IPv4Network,
        local_ip: str,
        port: int | None = None,
        timeout: float | None = None,
        parent=None,
        excluded_ips=(),
        max_hosts: int | None = None,
        max_concurrency: int | None = None,
        probe_interval: float | None = None,
    ):
        super().__init__(parent)
        self.network = network
        self.local_ip = local_ip
        self.port = port if port is not None else DEFAULT_SETTINGS.sangamio_port
        self.timeout = timeout if timeout is not None else DEFAULT_SETTINGS.lan_scan_timeout
        self.max_hosts = max_hosts if max_hosts is not None else DEFAULT_SETTINGS.lan_max_hosts
        self.max_concurrency = max_concurrency if max_concurrency is not None else DEFAULT_SETTINGS.lan_max_concurrency
        self.probe_interval = probe_interval if probe_interval is not None else DEFAULT_SETTINGS.lan_probe_interval_ms / 1000
        self.excluded_ips = {str(ipaddress.IPv4Address(ip)) for ip in excluded_ips}

    def run(self):
        started_at = time.monotonic()
        logger.debug(
            "Starting LAN discovery: network=%s local_ip=%s ports=%s,%s",
            self.network,
            self.local_ip,
            self.port,
            22,
        )
        try:
            results = asyncio.run(self._scan())
        except Exception as error:
            logger.exception("LAN discovery failed")
            self.scan_failed.emit(str(error))
            return
        if self.isInterruptionRequested():
            logger.debug(
                "LAN discovery interrupted after %.2f seconds; results discarded",
                time.monotonic() - started_at,
            )
            return
        logger.debug(
            "LAN discovery completed in %.2f seconds: %d device(s) found",
            time.monotonic() - started_at,
            len(results),
        )
        self.scan_finished.emit(results)

    async def _check_port(
        self,
        address: ipaddress.IPv4Address,
        port: int,
        semaphore: asyncio.Semaphore,
    ) -> bool:
        if self.isInterruptionRequested():
            return False

        async with semaphore:
            if self.isInterruptionRequested():
                return False

            writer = None
            try:
                _, writer = await asyncio.wait_for(
                    asyncio.open_connection(str(address), port),
                    timeout=self.timeout,
                )
                return True
            except (OSError, asyncio.TimeoutError):
                return False
            finally:
                if writer is not None:
                    writer.close()
                    try:
                        await writer.wait_closed()
                    except OSError:
                        logger.debug(
                            "Error closing probe connection to %s:%s", address, port
                        )

    async def _check_host(
        self,
        address: ipaddress.IPv4Address,
        semaphore: asyncio.Semaphore,
        pacer: _HostProbePacer,
    ) -> Optional[Tuple[str, bool, bool]]:
        if self.isInterruptionRequested():
            return None
        if not await pacer.wait_turn(self.isInterruptionRequested):
            return None

        sangamio_open, ssh_open = await asyncio.gather(
            self._check_port(address, self.port, semaphore),
            self._check_port(address, 22, semaphore),
        )
        if not sangamio_open and not ssh_open:
            return None
        logger.debug(
            "Discovered %s: TCP %s=%s, TCP 22=%s",
            address,
            self.port,
            "open" if sangamio_open else "closed",
            "open" if ssh_open else "closed",
        )
        return str(address), sangamio_open, ssh_open

    async def _scan(self) -> List[Tuple[str, bool, bool]]:
        hosts = [
            address
            for address in self.network.hosts()
            if str(address) != self.local_ip and str(address) not in self.excluded_ips
        ]
        if len(hosts) > self.max_hosts:
            raise ValueError(f"La red supera el límite de {self.max_hosts} direcciones")

        logger.debug("Scanning %d host(s) on %s", len(hosts), self.network)
        semaphore = asyncio.Semaphore(self.max_concurrency)
        pacer = _HostProbePacer(self.probe_interval)
        found = await asyncio.gather(
            *(self._check_host(address, semaphore, pacer) for address in hosts)
        )
        return sorted(
            (result for result in found if result is not None),
            key=lambda result: tuple(int(part) for part in result[0].split(".")),
        )
