"""Reusable integer value slider widget."""

from PyQt5.QtCore import Qt, pyqtSignal
from PyQt5.QtWidgets import QHBoxLayout, QLabel, QSlider, QWidget

from ui.theme.metrics import SPACE_SM, VALUE_SLIDER_LABEL_EXTRA_WIDTH, ZERO_MARGINS


class ValueSlider(QWidget):
    """Horizontal integer slider with configurable range and increments."""

    value_changed = pyqtSignal(int)

    def __init__(
        self,
        label: str = "",
        minimum: int = 0,
        maximum: int = 100,
        initial_value: int = 0,
        step: int = 1,
        page_step: int = 1,
        tick_interval: int = 10,
        suffix: str = "",
        parent=None,
    ):
        if minimum > maximum:
            raise ValueError("minimum must not be greater than maximum")
        if step <= 0:
            raise ValueError("step must be greater than zero")
        if page_step <= 0:
            raise ValueError("page_step must be greater than zero")
        if tick_interval < 0:
            raise ValueError("tick_interval must not be negative")

        super().__init__(parent)
        self._suffix = suffix
        self._setup_ui(
            label,
            minimum,
            maximum,
            initial_value,
            step,
            page_step,
            tick_interval,
        )

    def _setup_ui(
        self,
        label: str,
        minimum: int,
        maximum: int,
        initial_value: int,
        step: int,
        page_step: int,
        tick_interval: int,
    ):
        layout = QHBoxLayout(self)
        layout.setContentsMargins(*ZERO_MARGINS)
        layout.setSpacing(SPACE_SM)

        if label:
            title = QLabel(label)
            title.setProperty("visualRole", "valueSliderTitle")
            layout.addWidget(title)

        self._slider = QSlider(Qt.Horizontal)
        self._slider.setProperty("visualRole", "valueSlider")
        self._slider.setRange(minimum, maximum)
        self._slider.setValue(max(minimum, min(maximum, initial_value)))
        self._slider.setTickPosition(QSlider.TicksBelow)
        self._slider.setTickInterval(tick_interval)
        self._slider.setSingleStep(step)
        self._slider.setPageStep(page_step)
        self._slider.setFocusPolicy(Qt.NoFocus)
        self._slider.valueChanged.connect(self._on_value_changed)
        layout.addWidget(self._slider)

        self._value_label = QLabel()
        self._value_label.setProperty("visualRole", "valueSliderValue")
        value_text_width = max(
            self._value_label.fontMetrics().horizontalAdvance(
                f"{value}{self._suffix}"
            )
            for value in (minimum, maximum)
        )
        self._value_label.setFixedWidth(
            value_text_width + VALUE_SLIDER_LABEL_EXTRA_WIDTH
        )
        layout.addWidget(self._value_label)
        self._update_value_label(self._slider.value())

    def value(self) -> int:
        """Return the current integer value."""
        return self._slider.value()

    def set_value(self, value: int):
        """Set the value, clamped to the configured range."""
        minimum, maximum = self._slider.minimum(), self._slider.maximum()
        self._slider.setValue(max(minimum, min(maximum, value)))

    def set_read_only(self, read_only: bool = True):
        """Prevent user interaction while keeping the slider value visible."""
        self._slider.setEnabled(not read_only)

    def _on_value_changed(self, value: int):
        self._update_value_label(value)
        self.value_changed.emit(value)

    def _update_value_label(self, value: int):
        self._value_label.setText(f"{value}{self._suffix}")
