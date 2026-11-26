"""Value slider that maps an input range to a configurable integer range."""

import math

from .value_slider import ValueSlider


class NormalizedValueSlider(ValueSlider):
    """Map input values to an integer output range for display."""

    def __init__(
        self,
        label: str = "",
        parent=None,
        input_minimum: float = -1.0,
        input_maximum: float = 1.0,
        output_minimum: int = 0,
        output_maximum: int = 100,
        output_suffix: str = "%",
    ):
        if not math.isfinite(input_minimum) or not math.isfinite(input_maximum):
            raise ValueError("input range limits must be finite")
        if input_minimum >= input_maximum:
            raise ValueError("input_minimum must be less than input_maximum")
        if output_minimum > output_maximum:
            raise ValueError("output_minimum must not be greater than output_maximum")

        self._input_minimum = input_minimum
        self._input_maximum = input_maximum
        self._output_minimum = output_minimum
        self._output_maximum = output_maximum
        super().__init__(
            label=label,
            minimum=output_minimum,
            maximum=output_maximum,
            initial_value=round((output_minimum + output_maximum) / 2),
            suffix=output_suffix,
            parent=parent,
        )

    def set_input_value(self, value: float):
        """Map an input value to the configured output range, clamping at bounds."""
        if not math.isfinite(value):
            raise ValueError("input value must be finite")
        clamped_value = max(self._input_minimum, min(self._input_maximum, value))
        input_fraction = (clamped_value - self._input_minimum) / (
            self._input_maximum - self._input_minimum
        )
        output_value = self._output_minimum + input_fraction * (
            self._output_maximum - self._output_minimum
        )
        self.set_value(round(output_value))
