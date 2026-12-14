"""Compact, reusable progress bar with a centered action label."""

from PyQt5.QtCore import Qt
from PyQt5.QtWidgets import QGridLayout, QLabel, QProgressBar, QWidget

from ui.theme.palette import PALETTE


class ActionProgressBar(QWidget):
    """Keep a fixed-height progress indicator and overlay its current action."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setFixedHeight(24)

        layout = QGridLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(0)

        self.bar = QProgressBar(self)
        self.bar.setRange(0, 1)
        self.bar.setValue(0)
        self.bar.setTextVisible(False)
        self.bar.setFixedHeight(24)
        self.bar.setStyleSheet(
            "QProgressBar {"
            f"background-color: {PALETTE['surface_disabled']};"
            "border: none; border-radius: 5px;"
            "}"
            "QProgressBar::chunk {"
            f"background-color: {PALETTE['accent']};"
            "border-radius: 5px;"
            "}"
        )

        self.label = QLabel(self)
        self.label.setAlignment(Qt.AlignCenter)
        self.label.setStyleSheet(
            f"color: {PALETTE['text_on_accent']}; background: transparent; font-weight: bold;"
        )

        layout.addWidget(self.bar, 0, 0)
        layout.addWidget(self.label, 0, 0)

    def set_busy(self, busy: bool, action: str = "") -> None:
        if busy:
            self.bar.setRange(0, 0)
            self.label.setText(action)
            return
        self.bar.setRange(0, 1)
        self.bar.setValue(0)
        self.label.clear()

    def set_action(self, action: str) -> None:
        self.label.setText(action)
