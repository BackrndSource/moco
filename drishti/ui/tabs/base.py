"""Shared composition for Drishti tab pages."""

from PyQt5.QtWidgets import QVBoxLayout, QWidget

from ui.widgets.common.status_bar import StatusBar
from ui.widgets.common.theme import DARK_WIDGET_STYLESHEET


class BaseTab(QWidget):
    """Provide the common content area and footer used by application tabs."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setStyleSheet(DARK_WIDGET_STYLESHEET)

        self.layout = QVBoxLayout(self)
        self.layout.setContentsMargins(0, 0, 0, 0)
        self.layout.setSpacing(0)

        self.content = QWidget(self)
        self.content_layout = QVBoxLayout(self.content)
        self.content_layout.setContentsMargins(22, 18, 22, 10)
        self.content_layout.setSpacing(10)
        self.layout.addWidget(self.content, 1)

        self.status_bar = StatusBar(self)
        self.status_label = self.status_bar.status_label
        self.layout.addWidget(self.status_bar)
