"""Slider for positive scale factors with deferred change commits."""

from PyQt5.QtCore import Qt, QTimer, pyqtSignal
from PyQt5.QtWidgets import QHBoxLayout, QLabel, QSlider, QWidget

from ui.theme.metrics import SPACE_SM


class ScaleSlider(QWidget):
    """Edit a scale factor and commit after a pause or slider release."""

    value_committed = pyqtSignal(float)
    VALUES = tuple(range(25, 96, 10)) + (100,) + tuple(range(110, 300, 10)) + (300,)

    def __init__(self, value: float, parent=None):
        super().__init__(parent)
        layout = QHBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(SPACE_SM)
        self.slider = QSlider(Qt.Horizontal)
        self.slider.setProperty("visualRole", "valueSlider")
        self.slider.setRange(0, len(self.VALUES) - 1)
        self.value_label = QLabel()
        self.value_label.setMinimumWidth(48)
        self.value_label.setAlignment(Qt.AlignRight | Qt.AlignVCenter)
        layout.addWidget(self.slider, 1)
        layout.addWidget(self.value_label)

        self._commit_timer = QTimer(self)
        self._commit_timer.setSingleShot(True)
        self._commit_timer.setInterval(250)
        self._commit_timer.timeout.connect(self._commit_value)
        self.slider.valueChanged.connect(self._on_value_changed)
        self.slider.sliderReleased.connect(self._commit_now)
        self.setValue(value)

    def value(self) -> float:
        return self.VALUES[self.slider.value()] / 100

    def setValue(self, value: float):
        cents = round(float(value) * 100)
        index = min(
            range(len(self.VALUES)),
            key=lambda item: abs(self.VALUES[item] - cents),
        )
        self.slider.blockSignals(True)
        self.slider.setValue(index)
        self.slider.blockSignals(False)
        self._update_label()

    def _on_value_changed(self, _index: int):
        self._update_label()
        self._commit_timer.start()

    def _update_label(self):
        self.value_label.setText(f"{self.value():.2f}×")

    def _commit_now(self):
        self._commit_timer.stop()
        self._commit_value()

    def _commit_value(self):
        if self.slider.isSliderDown():
            self._commit_timer.start()
            return
        self.value_committed.emit(self.value())
