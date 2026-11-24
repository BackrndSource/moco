"""Shared storage for robots discovered by Drishti."""

from dataclasses import dataclass

from PyQt5.QtCore import QObject, pyqtSignal


@dataclass(frozen=True)
class Robot:
    """A known robot; discovery methods may leave some metadata unknown."""

    ip: str
    device_id: int | None = None
    timestamp: int | None = None
    open_ports: frozenset[int] | None = None


class RobotManager(QObject):
    """Application-wide robot registry shared by discovery and UI views."""

    robots_changed = pyqtSignal(object)

    def __init__(self, parent=None):
        super().__init__(parent)
        self._robots: dict[str, Robot] = {}

    @property
    def robots(self) -> tuple[Robot, ...]:
        return tuple(self._robots.values())

    def get(self, ip: str) -> Robot | None:
        return self._robots.get(ip)

    def add(self, robot: Robot) -> Robot:
        """Add or enrich a robot record without discarding known metadata."""
        current = self._robots.get(robot.ip)
        if current is not None:
            robot = Robot(
                ip=robot.ip,
                device_id=(
                    robot.device_id
                    if robot.device_id is not None
                    else current.device_id
                ),
                timestamp=(
                    robot.timestamp
                    if robot.timestamp is not None
                    else current.timestamp
                ),
                open_ports=(
                    robot.open_ports
                    if robot.open_ports is not None
                    else current.open_ports
                ),
            )
        self._robots[robot.ip] = robot
        self._emit_changed()
        return robot

    def remove(self, ip: str) -> bool:
        """Remove a robot by IP, returning whether a record was present."""
        if ip not in self._robots:
            return False
        del self._robots[ip]
        self._emit_changed()
        return True

    def _emit_changed(self):
        self.robots_changed.emit(self.robots)
