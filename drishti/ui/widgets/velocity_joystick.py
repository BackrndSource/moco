"""Reusable two-axis joystick widget."""

from PyQt5.QtCore import QPointF, Qt, QTimer, pyqtSignal
from PyQt5.QtGui import QColor, QPainter
from PyQt5.QtWidgets import QWidget


class VelocityJoystick(QWidget):
    """Two-axis joystick that emits normalized linear and angular input."""

    position_changed = pyqtSignal(float, float)
    TRACK_EDGE_GAP = 1.0
    THUMB_RADIUS = 9.0

    def __init__(
        self, parent=None, size: int = 136, mouse_enabled: bool = True
    ):
        if size < 42:
            raise ValueError("size must be at least 42 pixels")
        super().__init__(parent)
        self._x = 0.0
        self._y = 0.0
        self._dragging = False
        self._mouse_enabled = mouse_enabled
        self.setFixedSize(size, size)
        self.setToolTip("Drag up/down for linear velocity and left/right to turn")

        self._update_timer = QTimer(self)
        self._update_timer.setInterval(50)
        self._update_timer.timeout.connect(self._emit_position)

    def paintEvent(self, event):
        painter = QPainter(self)
        painter.setRenderHint(QPainter.Antialiasing)
        painter.setOpacity(1.0 if self.isEnabled() else 0.45)

        center = QPointF(self.width() / 2.0, self.height() / 2.0)
        track_radius = self._track_radius()
        travel_radius = self._travel_radius()

        painter.setPen(QColor("#777"))
        painter.setBrush(QColor("#333"))
        painter.drawEllipse(center, track_radius, track_radius)
        painter.setPen(QColor("#555"))
        painter.drawLine(
            QPointF(center.x() - track_radius, center.y()),
            QPointF(center.x() + track_radius, center.y()),
        )
        painter.drawLine(
            QPointF(center.x(), center.y() - track_radius),
            QPointF(center.x(), center.y() + track_radius),
        )

        thumb = QPointF(
            center.x() + self._x * travel_radius,
            center.y() - self._y * travel_radius,
        )
        painter.setPen(QColor("#81C784"))
        painter.setBrush(QColor("#4CAF50"))
        painter.drawEllipse(thumb, self.THUMB_RADIUS, self.THUMB_RADIUS)

    def mousePressEvent(self, event):
        if not self._mouse_enabled:
            event.ignore()
            return
        if event.button() == Qt.LeftButton:
            self._dragging = True
            self._set_position(event.localPos())
            self._emit_position()
            self._update_timer.start()
            event.accept()
            return
        super().mousePressEvent(event)

    def mouseMoveEvent(self, event):
        if not self._mouse_enabled:
            event.ignore()
            return
        if self._dragging:
            self._set_position(event.localPos())
            event.accept()
            return
        super().mouseMoveEvent(event)

    def mouseReleaseEvent(self, event):
        if not self._mouse_enabled:
            event.ignore()
            return
        if event.button() == Qt.LeftButton and self._dragging:
            self.reset()
            self.position_changed.emit(0.0, 0.0)
            event.accept()
            return
        super().mouseReleaseEvent(event)

    def _set_position(self, position: QPointF):
        center_x = self.width() / 2.0
        center_y = self.height() / 2.0
        radius = self._travel_radius()
        dx = position.x() - center_x
        dy = position.y() - center_y
        distance = (dx * dx + dy * dy) ** 0.5

        if distance > radius:
            scale = radius / distance
            dx *= scale
            dy *= scale

        self._x = dx / radius
        self._y = -dy / radius
        self.update()

    def _track_radius(self) -> float:
        return min(self.width(), self.height()) / 2.0 - self.TRACK_EDGE_GAP

    def _travel_radius(self) -> float:
        return max(1.0, self._track_radius() - self.THUMB_RADIUS)

    def _emit_position(self):
        self.position_changed.emit(self._x, self._y)

    def set_position(self, x: float, y: float):
        """Set the displayed position, clamped to the unit circle."""
        distance = (x * x + y * y) ** 0.5
        if distance > 1.0:
            x /= distance
            y /= distance
        self._x = x
        self._y = y
        self.update()

    def reset(self):
        """Stop dragging and return the joystick to its center."""
        self._update_timer.stop()
        self._dragging = False
        self._x = 0.0
        self._y = 0.0
        self.update()

    def set_mouse_enabled(self, enabled: bool):
        """Enable or disable changing the joystick position with the mouse."""
        self._mouse_enabled = enabled
        if not enabled:
            self.reset()
