"""Robot identity, persistence, and runtime management."""

from .manager import RobotManager
from .models import Robot, RobotRuntimeState

__all__ = ["Robot", "RobotManager", "RobotRuntimeState"]
