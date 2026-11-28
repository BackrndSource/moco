"""Reusable widgets and formatting helpers for input binding configuration."""

import re
import unicodedata

from PyQt5.QtCore import Qt, pyqtSignal
from PyQt5.QtGui import QKeyEvent, QKeySequence
from PyQt5.QtWidgets import QComboBox, QLineEdit

from core.controllers.models import (
    JoystickControl,
    JoystickControlKind,
    JoystickHatDirection,
)

JOYSTICK_HAT_DIRECTION_LABELS = {
    JoystickHatDirection.UP: "arriba",
    JoystickHatDirection.UP_RIGHT: "arriba + derecha",
    JoystickHatDirection.RIGHT: "derecha",
    JoystickHatDirection.DOWN_RIGHT: "abajo + derecha",
    JoystickHatDirection.DOWN: "abajo",
    JoystickHatDirection.DOWN_LEFT: "abajo + izquierda",
    JoystickHatDirection.LEFT: "izquierda",
    JoystickHatDirection.UP_LEFT: "arriba + izquierda",
}


def format_joystick_control(control: JoystickControl) -> str:
    if control.kind is JoystickControlKind.BUTTON:
        return f"Bot\u00f3n {control.index + 1}"
    direction = JOYSTICK_HAT_DIRECTION_LABELS[control.direction]
    return f"Cruceta {control.index + 1}: {direction}"


def format_joystick_binding(controls: tuple[JoystickControl, ...]) -> str:
    return ", ".join(format_joystick_control(control) for control in controls)


class WheelSafeComboBox(QComboBox):
    """Keep page scrolling from changing a selector under the pointer."""

    def wheelEvent(self, event):
        event.ignore()


def format_controller_image_name(name: str) -> str:
    """Convert an SDL device name into its matching image filename stem."""
    normalized = unicodedata.normalize("NFKD", name)
    ascii_name = "".join(char for char in normalized if not unicodedata.combining(char))
    return re.sub(r"[^A-Za-z0-9]+", "_", ascii_name).strip("_")


class ActionBindingCaptureEdit(QLineEdit):
    capture_started = pyqtSignal(object)
    key_captured = pyqtSignal(object, str)
    capture_cancelled = pyqtSignal(object)
    capture_confirmed = pyqtSignal(object)
    capture_message = pyqtSignal(object, str)

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setReadOnly(True)
        self.joystick_capture = False
        self.capturing = False
        self.setPlaceholderText("Haz clic para asignar una tecla")

    def focusInEvent(self, event):
        super().focusInEvent(event)
        self.capture_started.emit(self)

    def mousePressEvent(self, event):
        was_focused = self.hasFocus()
        super().mousePressEvent(event)
        if was_focused and not self.capturing:
            self.capture_started.emit(self)

    def keyPressEvent(self, event: QKeyEvent):
        if event.isAutoRepeat():
            event.accept()
            return
        if self.capturing and event.key() in (Qt.Key_Tab, Qt.Key_Backtab):
            super().keyPressEvent(event)
            return
        if self.joystick_capture:
            if event.key() == Qt.Key_Escape:
                self.capture_cancelled.emit(self)
            elif event.key() in (Qt.Key_Return, Qt.Key_Enter):
                self.capture_confirmed.emit(self)
            event.accept()
            return
        if event.key() == Qt.Key_Escape:
            self.capture_cancelled.emit(self)
            event.accept()
            return
        if event.key() in (Qt.Key_Return, Qt.Key_Enter):
            self.capture_confirmed.emit(self)
            event.accept()
            return
        if event.key() in (
            Qt.Key_Shift,
            Qt.Key_Control,
            Qt.Key_Alt,
            Qt.Key_Meta,
            Qt.Key_AltGr,
        ):
            self.capture_message.emit(self, "Asigna una sola tecla, sin modificadores.")
            event.accept()
            return
        forbidden_modifiers = (
            Qt.ShiftModifier | Qt.ControlModifier | Qt.AltModifier | Qt.MetaModifier
        )
        if event.modifiers() & forbidden_modifiers:
            self.capture_message.emit(
                self, "No se permiten combinaciones; pulsa las teclas por separado."
            )
            event.accept()
            return
        if event.key() == Qt.Key_unknown:
            self.capture_message.emit(self, "No se pudo identificar esa tecla.")
            event.accept()
            return

        key = QKeySequence(event.key()).toString(QKeySequence.PortableText)
        if key:
            self.key_captured.emit(self, key)
        else:
            self.capture_message.emit(self, "No se pudo identificar esa tecla.")
        event.accept()
