"""Controller metadata reported by SDL2."""

from dataclasses import dataclass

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
