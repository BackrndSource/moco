"""Background LAN scanner for devices exposing SangamIO or SSH TCP ports."""

import asyncio
import ipaddress
import logging
import socket
import time
from typing import List, Optional, Tuple

import psutil
from PyQt5.QtCore import QThread, pyqtSignal

logger = logging.getLogger(__name__)

MAX_HOSTS = 1024
MAX_CONCURRENCY = 128


def detect_local_network() -> Tuple[str, ipaddress.IPv4Network]:
    """Return the routed local IPv4 address and its likely subnet."""
    logger.debug("Detecting the local IPv4 address and subnet")
    route_socket = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    try:
        route_socket.connect(("10.255.255.255", 1))
        local_ip = route_socket.getsockname()[0]
    finally:
        route_socket.close()
    logger.debug("Selected routed local IPv4 address: %s", local_ip)

    network = None
    interface_name = None
    for name, addresses in psutil.net_if_addrs().items():
        for address in addresses:
            if (
                address.family == socket.AF_INET
                and address.address == local_ip
                and address.netmask
            ):
                network = ipaddress.ip_network(
                    f"{local_ip}/{address.netmask}", strict=False
                )
                interface_name = name
                break
        if network is not None:
            break

    if network is None:
        logger.debug("No IPv4 netmask found for local address %s", local_ip)
        raise OSError(
            f"No se encontró la máscara de red para la interfaz IPv4 {local_ip}"
        )
    logger.debug(
        "Found subnet %s on interface %s", network, interface_name
    )

    if network.num_addresses > MAX_HOSTS:
        logger.debug(
            "Subnet %s exceeds %d addresses; limiting discovery to a /24",
            network,
            MAX_HOSTS,
        )
        network = ipaddress.ip_network(f"{local_ip}/24", strict=False)

    logger.debug("Using local network %s", network)
    return local_ip, network


class DiscoveryThread(QThread):
    """Scan a bounded private IPv4 network for SangamIO or SSH."""

    scan_finished = pyqtSignal(list)
    scan_failed = pyqtSignal(str)

    def __init__(
        self,
        network: ipaddress.IPv4Network,
        local_ip: str,
        port: int = 5555,
        timeout: float = 0.6,
        parent=None,
    ):
        super().__init__(parent)
        self.network = network
        self.local_ip = local_ip
        self.port = port
        self.timeout = timeout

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
        self, address: ipaddress.IPv4Address, semaphore: asyncio.Semaphore
    ) -> Optional[Tuple[str, bool, bool]]:
        if self.isInterruptionRequested():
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
            address for address in self.network.hosts() if str(address) != self.local_ip
        ]
        if len(hosts) > MAX_HOSTS:
            raise ValueError(f"La red supera el límite de {MAX_HOSTS} direcciones")

        logger.debug("Scanning %d host(s) on %s", len(hosts), self.network)
        semaphore = asyncio.Semaphore(MAX_CONCURRENCY)
        found = await asyncio.gather(
            *(self._check_host(address, semaphore) for address in hosts)
        )
        return sorted(
            (result for result in found if result is not None),
            key=lambda result: tuple(int(part) for part in result[0].split(".")),
        )
