"""Reusable compact battery level, voltage, and charging indicator."""

from PyQt5.QtCore import Qt
from PyQt5.QtGui import QColor, QPainter
from PyQt5.QtWidgets import (
    QHBoxLayout,
    QLabel,
    QLayout,
    QSizePolicy,
    QVBoxLayout,
    QWidget,
)

from ui.theme import PALETTE, set_visual_state
from ui.theme.layouts import ALIGN_CENTER, ALIGN_RIGHT_CENTER, configure_layout
from ui.theme.metrics import (
    BATTERY_BAR_HEIGHT,
    BATTERY_CHARGING_LABEL_WIDTH,
    BATTERY_COMPACT_BAR_WIDTH,
    BATTERY_COMPACT_HEIGHT,
    BATTERY_COMPACT_MARGINS,
    BATTERY_COMPACT_SPACING,
    BATTERY_REGULAR_MARGINS,
    BATTERY_REGULAR_SIZE,
    BATTERY_REGULAR_SPACING,
    ZERO_MARGINS,
)


class BatteryBar(QWidget):
    """Paint a battery level bar."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setFixedHeight(BATTERY_BAR_HEIGHT)
        self._level = 0
        self._charging = False

    def set_level(self, level: int):
        self._level = max(0, min(100, int(level)))
        self.update()

    def set_charging(self, charging: bool):
        self._charging = bool(charging)
        self.update()

    def set_overlay_label(self, percent_label: QLabel):
        self._percent_label = percent_label
        percent_label.setParent(self)
        self._position_overlay_labels()

    def resizeEvent(self, event):
        super().resizeEvent(event)
        self._position_overlay_labels()

    def _position_overlay_labels(self):
        percent_label = getattr(self, "_percent_label", None)
        if percent_label is None:
            return
        percent_size = percent_label.sizeHint()
        percent_x = (self.width() - percent_size.width()) // 2
        percent_y = (self.height() - percent_size.height()) // 2
        percent_label.setGeometry(
            percent_x, percent_y, percent_size.width(), percent_size.height()
        )

    def paintEvent(self, event):
        painter = QPainter(self)
        painter.setRenderHint(QPainter.Antialiasing)
        width = self.width()
        height = self.height()
        painter.setBrush(QColor(PALETTE["battery_track"]))
        painter.setPen(QColor(PALETTE["battery_track_border"]))
        painter.drawRoundedRect(0, 0, width, height, 3, 3)

        fill_width = int((width - 4) * self._level / 100)
        if fill_width > 0:
            if self._charging:
                color = QColor(PALETTE["battery_charging"])
            elif self._level > 50:
                color = QColor(PALETTE["battery_high"])
            elif self._level > 20:
                color = QColor(PALETTE["battery_medium"])
            else:
                color = QColor(PALETTE["battery_low"])

            painter.setBrush(color)
            painter.setPen(Qt.NoPen)
            painter.drawRoundedRect(2, 2, fill_width, height - 4, 2, 2)
        painter.end()


class BatteryIndicator(QWidget):
    """Compact battery indicator suitable for overlays and standalone panels."""

    def __init__(self, parent=None, compact: bool = False):
        super().__init__(parent)
        self._charging = False
        self.compact = bool(compact)
        density = "compact" if self.compact else "regular"
        self.setObjectName("batteryIndicator")
        self.setProperty("density", density)
        if self.compact:
            self.setSizePolicy(QSizePolicy.Fixed, QSizePolicy.Fixed)
            layout = QHBoxLayout(self)
            configure_layout(
                layout,
                margins=BATTERY_COMPACT_MARGINS,
                spacing=BATTERY_COMPACT_SPACING,
            )
        else:
            self.setFixedSize(*BATTERY_REGULAR_SIZE)
            layout = QVBoxLayout(self)
            layout.setContentsMargins(*BATTERY_REGULAR_MARGINS)
            layout.setSpacing(BATTERY_REGULAR_SPACING)

        self.percent_label = QLabel("0%")
        self.percent_label.setProperty("visualRole", "batteryPercent")
        self.percent_label.setProperty("density", density)
        self.percent_label.setProperty("batteryLevel", "unknown")

        self.charging_indicator = QLabel("")
        self.charging_indicator.setFixedWidth(BATTERY_CHARGING_LABEL_WIDTH)
        self.charging_indicator.setAlignment(ALIGN_CENTER)
        self.charging_indicator.setProperty("visualRole", "chargingIndicator")
        self.charging_indicator.setProperty("density", density)
        self.charging_indicator.setProperty("charging", "false")

        self.voltage_label = QLabel("0.0V")
        self.voltage_label.setProperty("visualRole", "batteryVoltage")
        self.voltage_label.setAlignment(ALIGN_RIGHT_CENTER)

        self.bar = BatteryBar()
        if self.compact:
            self.voltage_label.hide()
            self.bar.setFixedWidth(BATTERY_COMPACT_BAR_WIDTH)
            self.percent_label.setAlignment(ALIGN_CENTER)
            self.bar.set_overlay_label(self.percent_label)
            layout.addWidget(self.charging_indicator, 0, ALIGN_CENTER)
            layout.addWidget(self.bar)

            layout.setSizeConstraint(QLayout.SetFixedSize)
            self.setFixedHeight(BATTERY_COMPACT_HEIGHT)
        else:
            info_layout = QHBoxLayout()
            configure_layout(
                info_layout,
                margins=ZERO_MARGINS,
                spacing=BATTERY_REGULAR_SPACING,
            )
            info_layout.addWidget(self.percent_label)
            info_layout.addStretch()
            info_layout.addWidget(self.charging_indicator)
            info_layout.addWidget(self.voltage_label)
            layout.addLayout(info_layout)
            layout.addWidget(self.bar)

    def set_battery(
        self,
        level: int | None,
        voltage: float | None,
        charging: bool | None,
    ):
        level = max(0, min(100, int(level))) if level is not None else None
        self._charging = bool(charging)
        self.percent_label.setText(f"{level}%" if level is not None else "--")
        if level is None:
            battery_level = "unknown"
        elif level > 50:
            battery_level = "high"
        elif level > 20:
            battery_level = "medium"
        else:
            battery_level = "low"
        set_visual_state(self.percent_label, "batteryLevel", battery_level)
        self.bar._position_overlay_labels()
        self.voltage_label.setText(f"{voltage:.1f}V" if voltage is not None else "--V")
        self.bar.set_level(level if level is not None else 0)
        self.bar.set_charging(self._charging)
        self._update_charging_indicator(self._charging)

    def _update_charging_indicator(self, charging: bool):
        set_visual_state(
            self.charging_indicator,
            "charging",
            "true" if charging else "false",
        )
        if not charging:
            self.charging_indicator.clear()
            return
        self.charging_indicator.setText("\u26a1")
