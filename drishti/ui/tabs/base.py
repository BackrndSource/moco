"""Shared composition for Drishti tab pages."""

from PyQt5.QtWidgets import QVBoxLayout, QWidget

from ui.theme.layouts import configure_layout
from ui.theme.metrics import CONTENT_MARGINS, SPACE_MD, SPACE_NONE, ZERO_MARGINS
from ui.widgets.common.status_bar import StatusBar


class BaseTab(QWidget):
    """Provide the common content area and footer used by application tabs."""

    def __init__(self, parent=None):
        super().__init__(parent)

        self.layout = QVBoxLayout(self)
        configure_layout(self.layout, margins=ZERO_MARGINS, spacing=SPACE_NONE)

        self.content = QWidget(self)
        self.content_layout = QVBoxLayout(self.content)
        configure_layout(
            self.content_layout,
            margins=CONTENT_MARGINS,
            spacing=SPACE_MD,
        )
        self.layout.addWidget(self.content, 1)

        self.status_bar = StatusBar(self)
        self.status_label = self.status_bar.status_label
        self.layout.addWidget(self.status_bar)
