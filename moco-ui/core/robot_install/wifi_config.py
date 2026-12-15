"""Parse and serialize the supported WPA-PSK network entries."""

from __future__ import annotations

import json
import re


class WifiConfigError(ValueError):
    """Invalid Wi-Fi input or unsupported network configuration."""


def parse_networks(contents: str) -> list[dict[str, str | int]]:
    """Read WPA-PSK entries while ignoring networks the UI cannot manage."""
    networks = []
    for match in re.finditer(r"network\s*=\s*\{(.*?)\}", contents, re.DOTALL):
        block = match.group(1)
        ssid = _value(block, "ssid")
        password = _value(block, "psk")
        priority_match = re.search(
            r"^\s*priority\s*=\s*(-?\d+)\s*$", block, re.MULTILINE
        )
        if ssid is None or password is None:
            continue
        networks.append({
            "ssid": ssid,
            "password": password,
            "priority": int(priority_match.group(1)) if priority_match else 0,
        })
    return networks


def serialize_networks(
    networks: list[dict], header: str
) -> str:
    """Build the fixed-format supplicant file from UI-managed network fields."""
    blocks = []
    for network in networks:
        ssid = json.dumps(str(network["ssid"]), ensure_ascii=False)
        password = str(network["password"])
        if not re.fullmatch(r"[0-9a-fA-F]{64}", password):
            password = json.dumps(password, ensure_ascii=False)
        blocks.append(
            "network={\n"
            f"    ssid={ssid}\n"
            "    scan_ssid=1\n"
            f"    psk={password}\n"
            "    key_mgmt=WPA-PSK\n"
            f"    priority={int(network['priority'])}\n"
            "}"
        )
    return header.rstrip() + "\n\n" + "\n\n".join(blocks) + "\n"


def validate_network(ssid: str, password: str) -> tuple[str, str]:
    """Validate the credential form accepted by wpa_supplicant."""
    ssid = ssid.strip()
    if not ssid or len(ssid.encode("utf-8")) > 32:
        raise WifiConfigError("El ESSID debe tener entre 1 y 32 bytes.")
    if not (8 <= len(password) <= 63 or re.fullmatch(r"[0-9a-fA-F]{64}", password)):
        raise WifiConfigError(
            "La contraseña debe tener entre 8 y 63 caracteres, "
            "o ser una clave hexadecimal de 64 dígitos."
        )
    return ssid, password


def _value(block: str, key: str) -> str | None:
    match = re.search(rf"^\s*{re.escape(key)}\s*=\s*(.*?)\s*$", block, re.MULTILINE)
    if not match:
        return None
    value = match.group(1)
    if len(value) >= 2 and value[0] == value[-1] == '"':
        try:
            decoded = json.loads(value)
            return decoded if isinstance(decoded, str) else None
        except json.JSONDecodeError:
            return value[1:-1].replace('\\"', '"').replace('\\\\', '\\')
    return value
