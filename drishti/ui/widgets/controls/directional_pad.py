"""Reusable four direction control pad with press and release signals."""

from PyQt5.QtCore import Qt, pyqtSignal
from PyQt5.QtWidgets import QGridLayout, QPushButton, QSizePolicy, QWidget


class DirectionalPad(QWidget):
    """Four-button directional pad that emits controller action names."""

    action_changed = pyqtSignal(str, bool)

    DIRECTIONS = {
        "forward": ("\u25b2", "move_forward", 0, 1),
        "left": ("\u25c0", "turn_left", 1, 0),
        "backward": ("\u25bc", "move_backward", 1, 1),
        "right": ("\u25b6", "turn_right", 1, 2),
    }
    GRID_SPACING = 5

    def __init__(self, parent=None):
        super().__init__(parent)
        self._buttons: dict[str, QPushButton] = {}
        self.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Expanding)
        self._setup_ui()

    def _setup_ui(self):
        layout = QGridLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(self.GRID_SPACING)
        layout.setAlignment(Qt.AlignCenter)
        style = """
            QPushButton {
                background-color: #252a2b;
                color: #d7dede;
                border: 1px solid #41494b;
                border-radius: 5px;
            }
            QPushButton:hover {
                background-color: #2d3435;
                border-color: #53605f;
            }
            QPushButton:pressed, QPushButton[controllerActive="true"] {
                background-color: #285d56;
                border-color: #329586;
                color: #ffffff;
            }
        """

        for direction, (glyph, action, row, column) in self.DIRECTIONS.items():
            button = QPushButton(glyph, self)
            button_size = max(button.sizeHint().width(), button.sizeHint().height())
            button.setFixedSize(button_size, button_size)
            button.setStyleSheet(style)
            button.pressed.connect(
                lambda action=action: self.action_changed.emit(action, True)
            )
            button.released.connect(
                lambda action=action: self.action_changed.emit(action, False)
            )
            layout.addWidget(button, row, column, Qt.AlignCenter)
            self._buttons[direction] = button

    def resizeEvent(self, event):
        super().resizeEvent(event)
        spacing = self.GRID_SPACING
        button_size = int(max(0, min(
            (self.width() - 2 * spacing) / 3,
            (self.height() - spacing) / 2,
        )))
        if button_size > 0:
            for button in self._buttons.values():
                button.setFixedSize(button_size, button_size)

    def set_direction_active(self, direction: str, active: bool):
        button = self._buttons.get(direction)
        if button is not None:
            button.setDown(active)
