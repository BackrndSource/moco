"""Horizontal actuator rows built from the shared value slider."""

from PyQt5.QtCore import pyqtSignal
from PyQt5.QtWidgets import QHBoxLayout, QLabel, QPushButton, QVBoxLayout, QWidget

from ui.theme import set_button_variant
from ui.widgets.controls.value_slider import ValueSlider
from ui.theme.metrics import (
    ACTUATOR_LABEL_WIDTH,
    ACTUATOR_SLIDER_MIN_WIDTH,
    ACTUATOR_TOGGLE_WIDTH,
    SPACE_CARD,
    SPACE_SM,
    ZERO_MARGINS,
)


class MiniActuator(QWidget):
    """Control one cleaning actuator with an enable button and speed slider."""

    command_changed = pyqtSignal(str, int)

    def __init__(self, actuator_id: str, label: str, parent=None):
        super().__init__(parent)
        self.actuator_id = actuator_id
        self._enabled = False
        self._speed = 0
        self._setup_ui(label)

    def _setup_ui(self, label: str):
        layout = QHBoxLayout(self)
        layout.setContentsMargins(*ZERO_MARGINS)
        layout.setSpacing(SPACE_CARD)

        self._label = QLabel(label)
        self._label.setMinimumWidth(ACTUATOR_LABEL_WIDTH)
        layout.addWidget(self._label)

        self._toggle_button = QPushButton("OFF")
        self._toggle_button.setCheckable(True)
        self._toggle_button.setFixedWidth(ACTUATOR_TOGGLE_WIDTH)
        self._toggle_button.clicked.connect(self._on_toggle)
        layout.addWidget(self._toggle_button)

        self._speed_slider = ValueSlider(
            minimum=0,
            maximum=100,
            initial_value=0,
            step=1,
            page_step=10,
            tick_interval=0,
            suffix="%",
        )
        self._speed_slider.setMinimumWidth(ACTUATOR_SLIDER_MIN_WIDTH)
        self._speed_slider.value_changed.connect(self._on_speed_changed)
        layout.addWidget(self._speed_slider, 1)
        self._update_toggle_style()

    def _on_toggle(self, enabled: bool):
        if enabled and self._speed_slider.value() == 0:
            self._set_slider_value_silently(100)
        elif not enabled:
            self._set_slider_value_silently(0)

        self._enabled = enabled
        self._speed = self._speed_slider.value() if enabled else 0
        self._update_toggle_style()
        self.command_changed.emit(self.actuator_id, self._speed)

    def _on_speed_changed(self, speed: int):
        self._speed = speed
        self._enabled = speed > 0
        self._toggle_button.setChecked(self._enabled)
        self._update_toggle_style()
        self.command_changed.emit(self.actuator_id, self._speed)

    def _set_slider_value_silently(self, value: int):
        signals_blocked = self._speed_slider.blockSignals(True)
        self._speed_slider.set_value(value)
        self._speed_slider.blockSignals(signals_blocked)

    def _update_toggle_style(self):
        self._toggle_button.setText("ON" if self._enabled else "OFF")
        set_button_variant(
            self._toggle_button,
            "active" if self._enabled else "secondary",
            compact=True,
        )

    def set_state(self, enabled: bool, speed: int = 100):
        """Update the displayed state without emitting a command."""
        speed = max(0, min(100, int(speed)))
        self._enabled = bool(enabled)
        self._speed = speed if self._enabled else 0
        self._set_slider_value_silently(self._speed)
        self._toggle_button.setChecked(self._enabled)
        self._update_toggle_style()

    def is_enabled(self) -> bool:
        return self._enabled

    def get_speed(self) -> int:
        return self._speed


class CompactActuatorRow(QWidget):
    """Stack compact horizontal controls for vacuum and brushes."""

    command_changed = pyqtSignal(str, int)

    def __init__(self, parent=None):
        super().__init__(parent)
        self._setup_ui()

    def _setup_ui(self):
        layout = QVBoxLayout(self)
        layout.setContentsMargins(*ZERO_MARGINS)
        layout.setSpacing(SPACE_SM)

        self.vacuum = MiniActuator("vacuum", "Aspirador")
        self.side_brush = MiniActuator("side_brush", "Cepillo lateral")
        self.main_brush = MiniActuator("main_brush", "Cepillo principal")
        for actuator in (self.vacuum, self.side_brush, self.main_brush):
            actuator.command_changed.connect(self.command_changed)
            layout.addWidget(actuator)

    def set_actuator_state(self, actuator_id: str, enabled: bool, speed: int = 100):
        """Set one actuator's visible state without sending a command."""
        actuators = {
            "vacuum": self.vacuum,
            "side_brush": self.side_brush,
            "main_brush": self.main_brush,
            "brush": self.main_brush,
        }
        actuator = actuators.get(actuator_id)
        if actuator is not None:
            actuator.set_state(enabled, speed)
