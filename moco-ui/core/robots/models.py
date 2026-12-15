"""Robot identity and observable runtime state."""

from dataclasses import dataclass


@dataclass(frozen=True)
class Robot:
    """Stable identity for a robot; runtime data is managed separately."""

    ip: str
    name: str = ""


@dataclass(frozen=True)
class RobotRuntimeState:
    """Live connection and battery information for one managed robot."""

    connection: str = "connecting"
    message: str = "Conectando a SangamIO..."
    battery_level: int | None = None
    battery_voltage: float | None = None
    is_charging: bool | None = None
