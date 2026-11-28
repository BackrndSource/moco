"""Per-controller digital movement ramp settings and curve functions."""

from dataclasses import dataclass
from enum import Enum
import math


class MotionCurve(str, Enum):
    LINEAR = "linear"
    EXPONENTIAL = "exponential"
    INVERSE_EXPONENTIAL = "inverse_exponential"


def curve_progress(curve: MotionCurve, progress: float) -> float:
    """Map normalized time to normalized velocity, preserving 0 and 1."""
    progress = max(0.0, min(1.0, float(progress)))
    if curve is MotionCurve.EXPONENTIAL:
        strength = 4.0
        return math.expm1(strength * progress) / math.expm1(strength)
    if curve is MotionCurve.INVERSE_EXPONENTIAL:
        strength = 4.0
        exponential_tail = math.expm1(strength * (1.0 - progress)) / math.expm1(
            strength
        )
        return 1.0 - exponential_tail
    return progress


@dataclass(frozen=True)
class MotionRampConfig:
    """One digital movement axis ramp profile."""

    enabled: bool = True
    curve: MotionCurve = MotionCurve.LINEAR
    duration_ms: int = 500

    def __post_init__(self):
        if not isinstance(self.enabled, bool):
            raise ValueError("Motion ramp enabled must be a boolean")
        if not isinstance(self.curve, MotionCurve):
            raise ValueError("Unknown motion ramp curve")
        if (
            not isinstance(self.duration_ms, int)
            or isinstance(self.duration_ms, bool)
            or not 50 <= self.duration_ms <= 5000
        ):
            raise ValueError("Motion ramp duration must be between 50 and 5000 ms")

    def value_at(self, elapsed_ms: float) -> float:
        if not self.enabled:
            return 1.0
        fraction = max(0.0, min(1.0, float(elapsed_ms) / self.duration_ms))
        return curve_progress(self.curve, fraction)

    def to_config(self) -> dict:
        return {
            "enabled": self.enabled,
            "curve": self.curve.value,
            "duration_ms": self.duration_ms,
        }

    @classmethod
    def from_config(cls, value: dict | None) -> "MotionRampConfig":
        if value is None:
            return cls()
        if not isinstance(value, dict):
            raise ValueError("Motion ramp configuration must be an object")
        try:
            curve_value = value["curve"]
            if curve_value == "logarithmic":
                curve_value = MotionCurve.INVERSE_EXPONENTIAL.value
            return cls(
                enabled=value["enabled"],
                curve=MotionCurve(curve_value),
                duration_ms=value["duration_ms"],
            )
        except (KeyError, TypeError, ValueError) as error:
            raise ValueError("Invalid motion ramp configuration") from error


DEFAULT_MOTION_RAMP = MotionRampConfig()
