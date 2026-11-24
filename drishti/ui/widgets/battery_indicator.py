"""Reusable compact battery level, voltage, and charging indicator."""

from PyQt5.QtCore import Qt
from PyQt5.QtGui import QColor, QLinearGradient, QPainter
from PyQt5.QtWidgets import (
    QHBoxLayout,
    QLabel,
    QLayout,
    QSizePolicy,
    QVBoxLayout,
    QWidget,
)


class BatteryBar(QWidget):
    """Compact painted battery level bar with a charging animation."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setFixedHeight(8)
        self._level = 0
        self._charging = False
        self._animation_phase = 0

    def set_level(self, level: int):
        self._level = max(0, min(100, int(level)))
        self.update()

    def set_charging(self, charging: bool):
        self._charging = bool(charging)
        self.update()

    def advance_animation(self):
        self._animation_phase = (self._animation_phase + 1) % 4
        if self._charging:
            self.update()

    def paintEvent(self, event):
        painter = QPainter(self)
        painter.setRenderHint(QPainter.Antialiasing)
        width = self.width()
        height = self.height()
        painter.setBrush(QColor(60, 60, 60))
        painter.setPen(QColor(80, 80, 80))
        painter.drawRoundedRect(0, 0, width, height, 3, 3)

        fill_width = int((width - 4) * self._level / 100)
        if fill_width > 0:
            if self._level > 50:
                color = QColor(76, 175, 80)
            elif self._level > 20:
                color = QColor(255, 193, 7)
            else:
                color = QColor(244, 67, 54)

            if self._charging:
                gradient = QLinearGradient(2, 0, 2 + fill_width, 0)
                offset = self._animation_phase * 0.25
                gradient.setColorAt(0, color.darker(120))
                gradient.setColorAt((0.5 + offset) % 1.0, color.lighter(130))
                gradient.setColorAt(1, color.darker(120))
                painter.setBrush(gradient)
            else:
                painter.setBrush(color)
            painter.setPen(Qt.NoPen)
            painter.drawRoundedRect(2, 2, fill_width, height - 4, 2, 2)
        painter.end()


class BatteryIndicator(QWidget):
    """Compact battery indicator suitable for overlays and standalone panels."""

    def __init__(self, parent=None, compact: bool = False):
        super().__init__(parent)
        self._animation_phase = 0
        self._charging = False
        self.compact = bool(compact)
        if self.compact:
            self.setFixedHeight(26)
            self.setSizePolicy(QSizePolicy.Fixed, QSizePolicy.Fixed)
        else:
            self.setFixedSize(130, 48)
        self.setStyleSheet(
            "background-color: rgba(45, 45, 45, 180); border-radius: 7px;"
        )

        if self.compact:
            layout = QHBoxLayout(self)
            layout.setContentsMargins(6, 3, 6, 3)
            layout.setSpacing(4)
        else:
            layout = QVBoxLayout(self)
            layout.setContentsMargins(8, 5, 8, 5)
            layout.setSpacing(3)

        info_layout = QHBoxLayout() if not self.compact else layout
        if not self.compact:
            info_layout.setContentsMargins(0, 0, 0, 0)
            info_layout.setSpacing(4)

        self.percent_label = QLabel("0%")
        self.percent_label.setStyleSheet(
            "color: #F44336; font-size: 12px; font-weight: bold; background: transparent;"
            if self.compact
            else "color: #F44336; font-size: 18px; font-weight: bold; background: transparent;"
        )
        info_layout.addWidget(self.percent_label)
        if not self.compact:
            info_layout.addStretch()

        self.charging_indicator = QLabel("")
        self.charging_indicator.setFixedWidth(14)
        self.charging_indicator.setAlignment(Qt.AlignCenter)
        self.charging_indicator.setStyleSheet(
            "color: #4CAF50; font-size: 14px; background: transparent;"
        )
        info_layout.addWidget(self.charging_indicator)

        self.voltage_label = QLabel("0.0V")
        self.voltage_label.setStyleSheet(
            "color: #ccc; font-size: 11px; background: transparent;"
        )
        self.voltage_label.setAlignment(Qt.AlignRight | Qt.AlignVCenter)
        if self.compact:
            self.voltage_label.hide()
        else:
            info_layout.addWidget(self.voltage_label)
        if not self.compact:
            layout.addLayout(info_layout)

        self.bar = BatteryBar()
        if self.compact:
            self.bar.setFixedWidth(30)
            layout.insertWidget(1, self.bar)
            layout.setSizeConstraint(QLayout.SetFixedSize)
        else:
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
            color = "#aeb8b8"
        elif level > 50:
            color = "#4CAF50"
        elif level > 20:
            color = "#FFC107"
        else:
            color = "#F44336"
        self.percent_label.setStyleSheet(
            f"color: {color}; font-size: {12 if self.compact else 18}px; "
            "font-weight: bold; background: transparent;"
        )
        self.voltage_label.setText(f"{voltage:.1f}V" if voltage is not None else "--V")
        self.bar.set_level(level if level is not None else 0)
        self.bar.set_charging(self._charging)
        self._update_charging_indicator(self._charging)

    def advance_animation(self):
        self._animation_phase = (self._animation_phase + 1) % 4
        self.bar.advance_animation()
        if self._charging:
            self._update_charging_indicator(True)

    def _update_charging_indicator(self, charging: bool):
        if not charging:
            self.charging_indicator.clear()
            return
        colors = ("#4CAF50", "#8BC34A", "#CDDC39", "#FFEB3B")
        self.charging_indicator.setText("⚡")
        self.charging_indicator.setStyleSheet(
            f"color: {colors[self._animation_phase]}; "
            f"font-size: {11 if self.compact else 14}px; background: transparent;"
        )
