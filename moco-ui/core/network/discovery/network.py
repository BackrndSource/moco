"""Shared local IPv4/subnet detection for all discovery protocols."""

import ipaddress
import logging
import socket

import psutil

logger = logging.getLogger(__name__)


def detect_local_network() -> tuple[str, ipaddress.IPv4Network]:
    """Return the routed local IPv4 address and its interface subnet."""
    logger.debug("Detecting the routed IPv4 address and subnet")
    try:
        with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as route_socket:
            route_socket.connect(("10.255.255.255", 1))
            local_ip = route_socket.getsockname()[0]
        interfaces = psutil.net_if_addrs()
    except (OSError, psutil.Error) as error:
        logger.debug("Could not inspect local IPv4 interfaces: %s", error)
        raise OSError(f"No se pudo detectar la red local: {error}") from error

    for name, addresses in interfaces.items():
        for address in addresses:
            if (
                address.family == socket.AF_INET
                and address.address == local_ip
                and address.netmask
            ):
                try:
                    network = ipaddress.ip_network(
                        f"{local_ip}/{address.netmask}", strict=False
                    )
                except ValueError as error:
                    logger.debug(
                        "Ignoring invalid netmask %r on interface %s: %s",
                        address.netmask,
                        name,
                        error,
                    )
                    continue
                logger.debug(
                    "Detected local network: ip=%s subnet=%s interface=%s",
                    local_ip,
                    network,
                    name,
                )
                return local_ip, network

    logger.debug("No IPv4 netmask found for routed address %s", local_ip)
    raise OSError(f"No se encontró la máscara de red para la interfaz IPv4 {local_ip}")


def limit_scan_network(
    local_ip: str,
    network: ipaddress.IPv4Network,
    max_hosts: int,
) -> ipaddress.IPv4Network:
    """Bound a LAN scan while keeping its subnet aligned to the local address."""
    if max_hosts < 2:
        raise ValueError("max_hosts debe ser al menos 2")
    if network.num_addresses <= max_hosts:
        return network

    # Preserve the existing LAN scanner's /24 upper scan bound while honoring
    # smaller configured limits.
    host_bits = min(8, max_hosts.bit_length() - 1)
    prefix = 32 - host_bits
    limited = ipaddress.ip_network(f"{local_ip}/{prefix}", strict=False)
    logger.debug(
        "Limiting LAN scan subnet from %s to %s (maximum %d addresses)",
        network,
        limited,
        max_hosts,
    )
    return limited
