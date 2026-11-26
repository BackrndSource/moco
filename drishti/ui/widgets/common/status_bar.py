"""Reusable bottom status bar for views."""

from PyQt5.QtCore import Qt
from PyQt5.QtWidgets import QHBoxLayout, QLabel, QWidget


class StatusBar(QWidget):
    """Dark horizontal footer shared by discovery and settings views."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setObjectName("statusBar")
        self.setAttribute(Qt.WA_StyledBackground, True)
        self.setStyleSheet("background-color: #222526; color: #e6e8e8; border: none;")
        self.content_layout = QHBoxLayout(self)
        self.content_layout.setContentsMargins(22, 4, 22, 4)
        self.content_layout.setSpacing(16)
        self.status_label = QLabel(self)
        self.status_label.setWordWrap(True)
        self.content_layout.addWidget(self.status_label, 1)
