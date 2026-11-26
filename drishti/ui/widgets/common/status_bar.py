"""Reusable bottom status bar for views."""

from PyQt5.QtCore import Qt
from PyQt5.QtWidgets import QHBoxLayout, QLabel, QWidget

from ui.theme.layouts import configure_layout
from ui.theme.metrics import STATUS_BAR_MARGINS, STATUS_BAR_SPACING


class StatusBar(QWidget):
    """Dark horizontal footer shared by discovery and settings views."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setObjectName("statusBar")
        self.setAttribute(Qt.WA_StyledBackground, True)
        self.content_layout = QHBoxLayout(self)
        configure_layout(
            self.content_layout,
            margins=STATUS_BAR_MARGINS,
            spacing=STATUS_BAR_SPACING,
        )
        self.status_label = QLabel(self)
        self.status_label.setProperty("visualRole", "statusBar")
        self.status_label.setWordWrap(True)
        self.content_layout.addWidget(self.status_label, 1)
