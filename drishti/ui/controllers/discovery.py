"""Pluggable discovery backends for physical input controllers."""

from abc import ABC, abstractmethod
from dataclasses import dataclass

import hid

from .models import ControllerType


@dataclass(frozen=True)
class DiscoveredController:
    controller_id: str
    controller_type: ControllerType
    name: str
    vendor_id: int | None
    product_id: int | None
    available_axes: tuple[str, ...] = ()
    input_id: str | None = None


class ControllerScanner(ABC):
    """Backend contract for discovering connected physical controllers."""

    @abstractmethod
    def scan(self) -> tuple[DiscoveredController, ...]:
        raise NotImplementedError


class SystemKeyboardScanner(ControllerScanner):
    """Expose the focused application's shared keyboard input as a source."""

    CONTROLLER_ID = "system:keyboard"

    def scan(self) -> tuple[DiscoveredController, ...]:
        return (
            DiscoveredController(
                self.CONTROLLER_ID,
                ControllerType.KEYBOARD,
                "Teclado del sistema",
                None,
                None,
            ),
        )


class HIDControllerScanner(ControllerScanner):
    """Discover HID keyboards and game controllers through HIDAPI."""

    def scan(self) -> tuple[DiscoveredController, ...]:
        devices = []
        for device in hid.enumerate():
            controller_type = self._controller_type(
                device.get("usage_page"), device.get("usage")
            )
            if controller_type is None:
                continue
            devices.append(
                DiscoveredController(
                    self._controller_id(device),
                    controller_type,
                    self._device_name(device),
                    device.get("vendor_id"),
                    device.get("product_id"),
                )
            )
        return tuple(devices)

    @staticmethod
    def _controller_type(usage_page, usage) -> ControllerType | None:
        if usage_page != 0x01:
            return None
        if usage == 0x06:
            return ControllerType.KEYBOARD
        if usage in (0x04, 0x05, 0x08):
            return ControllerType.JOYSTICK
        return None

    @staticmethod
    def _controller_id(device: dict) -> str:
        vendor_id = device.get("vendor_id") or 0
        product_id = device.get("product_id") or 0
        serial = device.get("serial_number")
        path = device.get("path")
        if serial:
            identity = str(serial)
            interface_identity = ""
        else:
            identity = path.hex() if isinstance(path, bytes) else str(path or "")
            interface_identity = (
                f":interface-{device.get('interface_number', 0)}"
            )
        if not identity:
            identity = str(device.get("interface_number", "0"))
        return f"hid:{vendor_id:04x}:{product_id:04x}:{identity}{interface_identity}"

    @staticmethod
    def _device_name(device: dict) -> str:
        name = device.get("product_string") or device.get("manufacturer_string")
        if isinstance(name, bytes):
            return name.decode(errors="replace").strip() or "Dispositivo HID"
        return name.strip() if name else "Dispositivo HID"
