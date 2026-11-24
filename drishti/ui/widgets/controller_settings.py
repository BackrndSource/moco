"""User interface for discovering and configuring input controllers."""

import re
import unicodedata
from pathlib import Path

from PyQt5.QtCore import QEvent, QTimer, Qt, pyqtSignal, pyqtSlot
from PyQt5.QtGui import QKeyEvent, QKeySequence, QPixmap
from PyQt5.QtWidgets import (
    QApplication,
    QButtonGroup,
    QCheckBox,
    QComboBox,
    QFormLayout,
    QGroupBox,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QPushButton,
    QScrollArea,
    QSizePolicy,
    QVBoxLayout,
    QWidget,
)

from ui.controllers.manager import ControllerManager
from ui.controllers.models import (
    CONTROLLER_ACTION_LABELS,
    ControllerAction,
    ControllerType,
    JoystickControl,
    JoystickControlKind,
    JoystickHatDirection,
    JoystickController,
    KeyboardController,
)
from ui.widgets.normalized_value_slider import NormalizedValueSlider
from ui.widgets.status_bar import StatusBar
from ui.widgets.theme import DARK_WIDGET_STYLESHEET
from ui.widgets.velocity_joystick import VelocityJoystick

JOYSTICK_AXIS_LABELS = {f"axis_{index}": f"Eje {index}" for index in range(32)}
CONTROLLER_IMAGE_DIR = Path(__file__).resolve().parents[1] / "img"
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


class ControllerSettingsWidget(QWidget):
    """Display the shared controller registry and edit its input mappings."""

    preview_controller_changed = pyqtSignal(str)

    def __init__(self, controller_manager: ControllerManager, parent=None):
        super().__init__(parent)
        self.controller_manager = controller_manager
        self._action_editors: dict[ControllerAction, ActionBindingCaptureEdit] = {}
        self._axis_selectors: dict[str, QComboBox] = {}
        self._axis_inverters: dict[str, QCheckBox] = {}
        self._turn_secondary_selector: QComboBox | None = None
        self._capture_controls: set[JoystickControl] = set()
        self._joystick_capture_candidate: list[JoystickControl] = []
        self._selected_controller_id = None
        self._preview_controller_id = None
        self._preview_axes: dict[str, float] = {}
        self._active_action_editor: ActionBindingCaptureEdit | None = None
        self._active_action: ControllerAction | None = None
        self._active_capture_controller_id: str | None = None
        self._active_capture_type: ControllerType | None = None
        self._capture_original = ""
        self._keyboard_capture_candidate: list[str] = []
        self._action_capture_buttons: dict[
            ControllerAction, tuple[QPushButton, QPushButton, QPushButton]
        ] = {}
        self._setup_ui()
        self.controller_manager.controllers_changed.connect(self._refresh_devices)
        self.controller_manager.configuration_failed.connect(
            self._show_configuration_error
        )
        self._refresh_devices()
        if self.controller_manager.configuration_error:
            self._show_configuration_error(self.controller_manager.configuration_error)

    def _setup_ui(self):
        self.setStyleSheet(DARK_WIDGET_STYLESHEET)

        root = QVBoxLayout(self)
        root.setContentsMargins(0, 0, 0, 0)
        root.setSpacing(0)

        content_widget = QWidget()
        content_layout = QVBoxLayout(content_widget)
        content_layout.setContentsMargins(22, 18, 22, 10)
        content_layout.setSpacing(10)

        content = QHBoxLayout()
        content.setSpacing(10)
        left_panel = QWidget()
        left_layout = QVBoxLayout(left_panel)
        left_layout.setContentsMargins(0, 0, 0, 0)
        left_layout.setSpacing(10)
        devices_group = QGroupBox("Controladores detectados")
        devices_layout = QVBoxLayout(devices_group)
        devices_layout.setContentsMargins(5, 8, 5, 8)
        devices_layout.setSpacing(10)
        self.device_card_group = QButtonGroup(self)
        self.device_card_group.setExclusive(True)
        self.device_card_buttons = {}

        self.devices_scroll = QScrollArea()
        self.devices_scroll.setWidgetResizable(True)
        self.devices_scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        self.devices_scroll.setMinimumWidth(300)
        self.devices_scroll.setStyleSheet("QScrollArea { border: none; }")
        self.devices_card_container = QWidget()
        self.devices_cards_layout = QVBoxLayout(self.devices_card_container)
        self.devices_cards_layout.setContentsMargins(0, 2, 0, 2)
        self.devices_cards_layout.setSpacing(8)
        self.devices_empty_label = QLabel("No se detectaron controladores.")
        self.devices_empty_label.setWordWrap(True)
        self.devices_scroll.setWidget(self.devices_card_container)
        devices_layout.addWidget(self.devices_scroll)
        left_layout.addWidget(devices_group, 1)
        content.addWidget(left_panel, 1)

        self.details_content = QWidget()
        details_content_layout = QVBoxLayout(self.details_content)
        details_content_layout.setContentsMargins(0, 0, 0, 0)
        self.empty_detail_label = QLabel("Selecciona un controlador.")
        self.empty_detail_label.setWordWrap(True)
        details_content_layout.addWidget(self.empty_detail_label)

        self.joystick_group = self._create_joystick_group()
        details_content_layout.addWidget(self.joystick_group)

        self.action_group = self._create_action_group()
        details_content_layout.addWidget(self.action_group)
        details_content_layout.addStretch()

        details_scroll = QScrollArea()
        details_scroll.setWidgetResizable(True)
        details_scroll.setWidget(self.details_content)
        details_group = QGroupBox("Configuración del controlador")
        details_group_layout = QVBoxLayout(details_group)
        details_group_layout.addWidget(details_scroll)
        content.addWidget(details_group, 2)
        content_layout.addLayout(content, 1)
        root.addWidget(content_widget, 1)

        self.status_bar = StatusBar()
        self.status_label = QLabel("")
        self.status_label.setWordWrap(True)
        self.status_bar.content_layout.addWidget(self.status_label, 1)
        root.addWidget(self.status_bar)

    def _create_action_group(self) -> QGroupBox:
        group = QGroupBox("Asignación de acciones")
        layout = QVBoxLayout(group)

        form = QFormLayout()
        form.setLabelAlignment(Qt.AlignLeft | Qt.AlignVCenter)
        for action, label in CONTROLLER_ACTION_LABELS.items():
            editor = ActionBindingCaptureEdit()
            editor.setText(
                self._normalize_key_binding(
                    self.controller_manager.keyboard_bindings[action]
                )
            )
            editor.capture_started.connect(self._start_action_capture)
            editor.key_captured.connect(self._on_key_captured)
            editor.capture_cancelled.connect(self._cancel_action_capture)
            editor.capture_confirmed.connect(
                lambda selected_editor: self._confirm_action_capture(
                    selected_editor, advance=True
                )
            )
            editor.capture_message.connect(self._show_key_capture_message)
            self._action_editors[action] = editor

            row = QWidget()
            row_layout = QHBoxLayout(row)
            row_layout.setContentsMargins(0, 0, 0, 0)
            row_layout.setSpacing(4)
            row_layout.addWidget(editor, 1)

            confirm_button = QPushButton("✓")
            confirm_button.setToolTip("Guardar asignación")
            confirm_button.setFocusPolicy(Qt.NoFocus)
            confirm_button.clicked.connect(
                lambda _, selected_editor=editor: (
                    self._confirm_action_capture(selected_editor)
                )
            )
            cancel_button = QPushButton("×")
            cancel_button.setToolTip("Cancelar captura")
            cancel_button.setFocusPolicy(Qt.NoFocus)
            cancel_button.clicked.connect(
                lambda _, selected_editor=editor: (
                    self._cancel_action_capture(selected_editor)
                )
            )
            clear_button = QPushButton("🗑")
            clear_button.setToolTip("Borrar asignación")
            clear_button.setFocusPolicy(Qt.NoFocus)
            clear_button.clicked.connect(
                lambda _, selected_action=action: (
                    self._clear_action_binding(selected_action)
                )
            )
            for button in (confirm_button, cancel_button, clear_button):
                button.setFixedSize(32, 32)
                button.setStyleSheet(
                    "padding: 0px; font-size: 14px; font-weight: bold;"
                )
            cancel_button.setStyleSheet(
                "padding: 0px; font-size: 14px; font-weight: bold;"
                "background-color: #55595c; border-color: #707578;"
                "color: #f0f0f0;"
            )
            clear_button.setStyleSheet(
                "padding: 0px; font-size: 14px; font-weight: bold;"
                "background-color: #a83232; border-color: #c34848;"
                "color: #ffffff;"
            )
            confirm_button.hide()
            cancel_button.hide()
            row_layout.addWidget(confirm_button, 0, Qt.AlignVCenter)
            row_layout.addWidget(cancel_button, 0, Qt.AlignVCenter)
            row_layout.addWidget(clear_button, 0, Qt.AlignVCenter)
            self._action_capture_buttons[action] = (
                confirm_button,
                cancel_button,
                clear_button,
            )
            field_label = QLabel(label)
            field_label.setAlignment(Qt.AlignLeft | Qt.AlignVCenter)
            label_container = QWidget()
            label_container.setSizePolicy(QSizePolicy.Preferred, QSizePolicy.Expanding)
            label_layout = QVBoxLayout(label_container)
            label_layout.setContentsMargins(0, 0, 0, 0)
            label_layout.addStretch()
            label_layout.addWidget(field_label)
            label_layout.addStretch()
            form.addRow(label_container, row)
        layout.addLayout(form)
        group.hide()
        return group

    @staticmethod
    def _normalize_key_binding(binding: str) -> str:
        sequence = QKeySequence(binding, QKeySequence.PortableText)
        if not 1 <= sequence.count() <= 4 or any(
            sequence[index] & int(Qt.SHIFT | Qt.CTRL | Qt.ALT | Qt.META)
            for index in range(sequence.count())
        ):
            return ""
        return sequence.toString(QKeySequence.PortableText)

    @classmethod
    def _key_binding_keys(cls, binding: str) -> list[str]:
        normalized = cls._normalize_key_binding(binding)
        if not normalized:
            return []
        sequence = QKeySequence(normalized, QKeySequence.PortableText)
        return [
            QKeySequence(sequence[index]).toString(QKeySequence.PortableText)
            for index in range(sequence.count())
        ]

    def _start_action_capture(self, editor: ActionBindingCaptureEdit):
        if self._active_action_editor is editor:
            return
        if self._active_action_editor is not None:
            self._finish_action_capture(commit=True)

        controller = self.controller_manager.get_controller(
            self._selected_controller_id
        )
        if not isinstance(controller, (KeyboardController, JoystickController)):
            return
        if (
            isinstance(controller, JoystickController)
            and not self.preview_controller_id
        ):
            self._set_capture_status(
                "Conecta el joystick para asignar sus controles.", error=True
            )
            return

        self._begin_action_capture(editor, controller)
        if isinstance(controller, JoystickController):
            self._set_capture_status(
                f"Pulsa uno o varios botones o direcciones de cruceta para "
                f"{CONTROLLER_ACTION_LABELS[self._active_action]}."
            )
        else:
            self._set_capture_status(
                "Esperando teclas para registrarlas. Pulsa una o m\u00e1s, una por una."
            )

    def _begin_action_capture(
        self,
        editor: ActionBindingCaptureEdit,
        controller: KeyboardController | JoystickController,
    ):
        action = next(
            action for action, field in self._action_editors.items() if field is editor
        )
        self._active_action_editor = editor
        self._active_action = action
        self._active_capture_controller_id = controller.id
        self._active_capture_type = controller.controller_type
        self._capture_original = editor.text()
        self._keyboard_capture_candidate = []
        self._joystick_capture_candidate = []

        joystick_capture = controller.controller_type is ControllerType.JOYSTICK
        editor.joystick_capture = joystick_capture
        editor.capturing = True
        editor.clear()
        editor.setPlaceholderText(
            "Pulsa controles de cruceta o botones; puedes a\u00f1adir varios..."
            if joystick_capture
            else "Esperando que pulses una tecla..."
        )
        editor.setStyleSheet("border: 2px solid #4CAF50; padding: 6px;")
        editor.setToolTip(
            "Capturando controles. Pulsa varios y confirma para guardarlos."
            if joystick_capture
            else "Capturando teclas sucesivas; pulsa confirmar para guardar."
        )

        buttons = self._action_capture_buttons[action]
        buttons[0].show()
        buttons[1].show()
        application = QApplication.instance()
        if application is not None:
            application.installEventFilter(self)

    def _on_key_captured(self, editor: ActionBindingCaptureEdit, key: str):
        if (
            editor is not self._active_action_editor
            or self._active_capture_type is not ControllerType.KEYBOARD
        ):
            return
        if key in self._keyboard_capture_candidate:
            editor.setToolTip(f"{key} ya está en esta secuencia; se omite.")
            self._set_capture_status(
                f"{key} ya está en esta secuencia; se omite.", error=True
            )
            return
        if len(self._keyboard_capture_candidate) >= 4:
            editor.setToolTip("La secuencia admite hasta cuatro teclas.")
            self._set_capture_status(
                "La secuencia admite hasta cuatro teclas.", error=True
            )
            return
        bindings = self.controller_manager.keyboard_bindings
        duplicate_action = next(
            (
                action
                for action, binding in bindings.items()
                if action != self._active_action
                and key in self._key_binding_keys(binding)
            ),
            None,
        )
        if duplicate_action is not None:
            message = (
                f"{key} ya está asignada a "
                f"{CONTROLLER_ACTION_LABELS[duplicate_action]}; no se permite."
            )
            editor.setToolTip(message)
            self._set_capture_status(message, error=True)
            return
        self._keyboard_capture_candidate.append(key)
        editor.setText(", ".join(self._keyboard_capture_candidate))
        editor.setToolTip("Capturando teclas sucesivas; Esc cancela.")
        self._set_capture_status(
            f"Tecla {key} registrada. Puedes pulsar otra o confirmar."
        )

    def _show_key_capture_message(self, editor: ActionBindingCaptureEdit, message: str):
        if editor is not self._active_action_editor:
            return
        editor.setToolTip(message)
        self._set_capture_status(message, error=True)

    def _confirm_action_capture(
        self, editor: ActionBindingCaptureEdit, advance: bool = False
    ):
        if editor is self._active_action_editor:
            self._finish_action_capture(commit=True)
            if advance:
                actions = list(self._action_editors.values())
                current_index = actions.index(editor)
                if current_index + 1 < len(actions):
                    QTimer.singleShot(0, actions[current_index + 1].setFocus)

    def _cancel_action_capture(self, editor: ActionBindingCaptureEdit):
        if editor is self._active_action_editor:
            self._finish_action_capture(commit=False)

    def _finish_action_capture(self, commit: bool):
        editor = self._active_action_editor
        action = self._active_action
        if editor is None or action is None:
            return

        controller = self.controller_manager.get_controller(
            self._active_capture_controller_id
        )
        capture_type = self._active_capture_type
        if capture_type is ControllerType.JOYSTICK:
            if (
                commit
                and isinstance(controller, JoystickController)
                and self._joystick_capture_candidate
            ):
                self.controller_manager.set_joystick_action_binding(
                    controller.id,
                    action,
                    tuple(self._joystick_capture_candidate),
                )
            else:
                editor.setText(self._capture_original)
        elif capture_type is ControllerType.KEYBOARD:
            if commit and self._keyboard_capture_candidate:
                self.controller_manager.set_keyboard_binding(
                    action, ", ".join(self._keyboard_capture_candidate)
                )
            else:
                editor.setText(self._capture_original)
        else:
            editor.setText(self._capture_original)

        editor.setStyleSheet("")
        editor.setToolTip("")
        editor.setPlaceholderText(
            "Haz clic para asignar botones o direcciones de cruceta"
            if capture_type is ControllerType.JOYSTICK
            else "Haz clic para asignar una tecla"
        )
        editor.joystick_capture = False
        editor.capturing = False
        self._active_action_editor = None
        self._active_action = None
        self._active_capture_controller_id = None
        self._active_capture_type = None
        self._keyboard_capture_candidate = []
        self._joystick_capture_candidate = []
        buttons = self._action_capture_buttons[action]
        buttons[0].hide()
        buttons[1].hide()
        application = QApplication.instance()
        if application is not None:
            application.removeEventFilter(self)
        editor.deselect()
        self._restore_status_after_capture()

    def _clear_action_binding(self, action: ControllerAction):
        if action == self._active_action:
            self._finish_action_capture(commit=False)
        controller = self.controller_manager.get_controller(
            self._selected_controller_id
        )
        if isinstance(controller, JoystickController):
            self.controller_manager.set_joystick_action_binding(
                controller.id, action, None
            )
        elif isinstance(controller, KeyboardController):
            self.controller_manager.set_keyboard_binding(action, "")
        self._action_editors[action].clear()

    def _set_capture_status(self, message: str, error: bool = False):
        self.status_label.setStyleSheet(
            "color: #f44336;" if error else "color: #81C784;"
        )
        self.status_label.setText(message)

    def _restore_status_after_capture(self):
        if self.controller_manager.configuration_error:
            self._show_configuration_error(self.controller_manager.configuration_error)

    def eventFilter(self, watched, event):
        editor = self._active_action_editor
        buttons = (
            self._action_capture_buttons[self._active_action]
            if self._active_action is not None
            else ()
        )
        if (
            editor is not None
            and isinstance(watched, QWidget)
            and event.type() == QEvent.MouseButtonPress
            and watched is not editor
            and watched not in buttons
            and not editor.isAncestorOf(watched)
        ):
            self._finish_action_capture(commit=True)
        return super().eventFilter(watched, event)

    def _create_joystick_group(self) -> QWidget:
        group = QWidget()
        layout = QHBoxLayout(group)
        layout.setContentsMargins(0, 0, 0, 0)
        axis_group = QGroupBox("Asignación de ejes")
        axis_layout = QVBoxLayout(axis_group)
        self.axis_availability_label = QLabel(
            "No se pudieron detectar los ejes de este joystick."
        )
        self.axis_availability_label.setWordWrap(True)
        axis_layout.addWidget(self.axis_availability_label)
        form = QFormLayout()
        form.setLabelAlignment(Qt.AlignLeft | Qt.AlignVCenter)

        for action, label in (
            ("forward", "Avance / retroceso"),
            ("turn", "Giro"),
            ("speed", "Velocidad"),
        ):
            row = QWidget()
            row_layout = QHBoxLayout(row)
            row_layout.setContentsMargins(0, 0, 0, 0)
            selector = WheelSafeComboBox()
            selector.view().setSpacing(2)
            selector.currentIndexChanged.connect(
                lambda _, selected_action=action: self._on_axis_selector_changed(
                    selected_action
                )
            )
            self._axis_selectors[action] = selector
            row_layout.addWidget(selector, 1)

            if action == "turn":
                primary_invert = QCheckBox("Inv.")
                primary_invert.setToolTip("Invertir el eje principal de giro")
                primary_invert.toggled.connect(self._save_joystick_settings)
                self._axis_inverters[action] = primary_invert
                row_layout.addWidget(primary_invert)

                row_layout.addWidget(QLabel("/"))
                secondary_selector = WheelSafeComboBox()
                secondary_selector.view().setSpacing(2)
                secondary_selector.addItem("Ninguno", None)
                self._turn_secondary_selector = secondary_selector
                secondary_selector.currentIndexChanged.connect(
                    self._on_turn_secondary_axis_changed
                )
                row_layout.addWidget(secondary_selector, 1)
                secondary_invert = QCheckBox("Inv.")
                secondary_invert.setToolTip("Invertir el segundo eje de giro")
                secondary_invert.toggled.connect(self._save_joystick_settings)
                self._axis_inverters["turn_secondary"] = secondary_invert
                row_layout.addWidget(secondary_invert)
            else:
                invert = QCheckBox("Inv.")
                invert.setToolTip(f"Invertir {label.lower()}")
                invert.toggled.connect(self._save_joystick_settings)
                self._axis_inverters[action] = invert
                row_layout.addWidget(invert)

            field_label = QLabel(label)
            field_label.setAlignment(Qt.AlignLeft | Qt.AlignVCenter)
            label_container = QWidget()
            label_container.setSizePolicy(QSizePolicy.Preferred, QSizePolicy.Expanding)
            label_layout = QVBoxLayout(label_container)
            label_layout.setContentsMargins(0, 0, 0, 0)
            label_layout.addStretch()
            label_layout.addWidget(field_label)
            label_layout.addStretch()
            form.addRow(label_container, row)
        axis_layout.addLayout(form)
        layout.addWidget(axis_group, 1)

        preview_group = QGroupBox("Prueba del joystick")
        preview_layout = QVBoxLayout(preview_group)
        self.preview_joystick = VelocityJoystick(size=90, mouse_enabled=False)
        preview_layout.addWidget(self.preview_joystick, 0, Qt.AlignHCenter)
        self.preview_speed_slider = NormalizedValueSlider("Velocidad")
        self.preview_speed_slider.set_read_only()
        self.preview_speed_slider.setSizePolicy(
            QSizePolicy.Expanding, QSizePolicy.Fixed
        )
        preview_layout.addWidget(self.preview_speed_slider)
        preview_group.setMaximumWidth(320)
        preview_group.setSizePolicy(QSizePolicy.Preferred, QSizePolicy.Expanding)
        layout.addWidget(preview_group)
        group.hide()
        return group

    def _refresh_devices(self):
        selected_id = self._selected_controller_id
        controllers = sorted(
            self.controller_manager.controllers,
            key=lambda controller: (
                not controller.connected,
                controller.name.casefold(),
                controller.id,
            ),
        )
        while self.devices_cards_layout.count():
            item = self.devices_cards_layout.takeAt(0)
            card = item.widget()
            if card is not None:
                if card is self.devices_empty_label:
                    card.setParent(None)
                else:
                    self.device_card_group.removeButton(card)
                    card.deleteLater()

        self.device_card_buttons = {}
        for controller in controllers:
            card = self._create_device_card(controller)
            self.device_card_buttons[controller.id] = card
            self.devices_cards_layout.addWidget(card)
        self.devices_empty_label.setVisible(not controllers)
        if not controllers:
            self.devices_cards_layout.addWidget(self.devices_empty_label)
        self.devices_cards_layout.addStretch(1)

        selected_controller = next(
            (controller for controller in controllers if controller.id == selected_id),
            controllers[0] if controllers else None,
        )
        if selected_controller is not None:
            self._selected_controller_id = selected_controller.id
            self.device_card_buttons[selected_controller.id].setChecked(True)
            self._show_controller(selected_controller)
        else:
            self._selected_controller_id = None
            self._show_controller(None)
        self._emit_preview_controller_changed()

    def _create_device_card(self, controller):
        button = QPushButton()
        button.setObjectName("controllerCard")
        button.setCheckable(True)
        button.setMinimumHeight(84)
        button.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Fixed)
        button.setCursor(Qt.PointingHandCursor)
        button.setStyleSheet("""
            QPushButton#controllerCard {
                text-align: left;
                background-color: #202526;
                border: 1px solid #3a4042;
                border-radius: 9px;
                padding: 6px;
            }
            QPushButton#controllerCard:hover {
                background-color: #272e2f;
                border-color: #53605f;
            }
            QPushButton#controllerCard:checked {
                background-color: #203a36;
                border: 1px solid #329586;
            }
        """)
        card_layout = QHBoxLayout(button)
        card_layout.setContentsMargins(8, 4, 8, 4)
        card_layout.setSpacing(11)

        image = QLabel()
        image.setFixedSize(66, 66)
        image.setAlignment(Qt.AlignCenter)
        image.setStyleSheet(
            "background-color: #303738; border-radius: 6px; padding: 2px;"
        )
        image_path = self._controller_image_path(controller)
        pixmap = QPixmap(str(image_path))
        if not pixmap.isNull():
            image.setPixmap(
                pixmap.scaled(
                    62,
                    62,
                    Qt.KeepAspectRatio,
                    Qt.SmoothTransformation,
                )
            )
        card_layout.addWidget(image)

        details = QVBoxLayout()
        details.setContentsMargins(0, 0, 0, 0)
        details.setSpacing(5)
        heading = QHBoxLayout()
        heading.setSpacing(8)
        name = QLabel(controller.name)
        name.setStyleSheet("font-size: 13px; font-weight: 700; color: #f0f3f3;")
        name.setToolTip(controller.id)
        name.setMinimumWidth(0)
        name.setSizePolicy(QSizePolicy.Ignored, QSizePolicy.Fixed)
        heading.addWidget(name, 1)

        status = QLabel("Conectado" if controller.connected else "Desconectado")
        status_color = "#71d1a3" if controller.connected else "#a0a7a8"
        status.setStyleSheet(
            f"color: {status_color}; font-size: 10px; font-weight: 600;"
        )
        heading.addWidget(status, 0, Qt.AlignRight | Qt.AlignVCenter)
        details.addLayout(heading)

        metadata = QHBoxLayout()
        metadata.setSpacing(7)
        type_text = (
            "Teclado"
            if controller.controller_type is ControllerType.KEYBOARD
            else "Joystick"
        )
        type_label = QLabel(type_text)
        type_label.setStyleSheet("color: #8ed0c4; font-size: 11px;")
        metadata.addWidget(type_label)
        metadata.addWidget(self._card_separator())
        device_id = (
            f"{controller.vendor_id:04X}:{controller.product_id:04X}"
            if controller.vendor_id is not None and controller.product_id is not None
            else "ID no disponible"
        )
        id_label = QLabel(device_id)
        id_label.setStyleSheet("color: #a6afaf; font-size: 10px;")
        id_label.setToolTip("VID:PID" if controller.vendor_id is not None else "")
        metadata.addWidget(id_label)
        metadata.addStretch(1)
        details.addLayout(metadata)
        card_layout.addLayout(details, 1)

        self.device_card_group.addButton(button)
        button.clicked.connect(
            lambda _checked=False, controller_id=controller.id: self._on_device_card_selected(
                controller_id
            )
        )
        return button

    @staticmethod
    def _card_separator() -> QLabel:
        separator = QLabel("·")
        separator.setStyleSheet("color: #64706f; font-size: 12px;")
        return separator

    @staticmethod
    def _controller_image_path(controller) -> Path:
        if controller.controller_type is ControllerType.KEYBOARD:
            return CONTROLLER_IMAGE_DIR / "default_keyboard.png"

        image_stem = format_controller_image_name(controller.name)
        supported_extensions = {".png", ".jpg", ".jpeg", ".webp"}
        if CONTROLLER_IMAGE_DIR.is_dir():
            for image_path in CONTROLLER_IMAGE_DIR.iterdir():
                if (
                    image_path.is_file()
                    and image_path.suffix.casefold() in supported_extensions
                    and image_path.stem.casefold() == image_stem.casefold()
                ):
                    return image_path
        return CONTROLLER_IMAGE_DIR / "default_joystick.png"

    def _on_device_card_selected(self, controller_id: str):
        self._selected_controller_id = controller_id
        controller = self.controller_manager.get_controller(controller_id)
        self._show_controller(controller)
        self._emit_preview_controller_changed()

    def _emit_preview_controller_changed(self):
        if self._active_action_editor is not None:
            self._finish_action_capture(commit=False)
            self._show_controller(
                self.controller_manager.get_controller(self._selected_controller_id)
            )
        self._capture_controls.clear()
        self._joystick_capture_candidate = []
        controller = self.controller_manager.get_controller(
            self._selected_controller_id
        )
        controller_id = (
            controller.id
            if isinstance(controller, JoystickController)
            and controller.connected
            and controller.input_id
            else ""
        )
        self._preview_controller_id = controller_id or None
        self._preview_axes = {}
        self.preview_joystick.reset()
        self.preview_speed_slider.set_input_value(0.0)
        self.preview_controller_changed.emit(controller_id)

    @property
    def preview_controller_id(self) -> str | None:
        controller = self.controller_manager.get_controller(
            self._selected_controller_id
        )
        if (
            isinstance(controller, JoystickController)
            and controller.connected
            and controller.input_id
        ):
            return controller.id
        return None

    def _show_controller(self, controller):
        is_keyboard = isinstance(controller, KeyboardController)
        is_joystick = isinstance(controller, JoystickController)
        self.empty_detail_label.setVisible(controller is None)
        self.action_group.setVisible(is_keyboard or is_joystick)
        self.joystick_group.setVisible(is_joystick)
        if is_joystick:
            self._load_joystick_settings(controller)
        else:
            self.preview_joystick.reset()
            if is_keyboard:
                for action, editor in self._action_editors.items():
                    editor.setPlaceholderText("Haz clic para asignar una tecla")
                    editor.setText(
                        self._normalize_key_binding(
                            self.controller_manager.keyboard_bindings[action]
                        )
                    )

    def _load_joystick_settings(self, controller: JoystickController):
        axes_available = bool(controller.available_axes)
        self.axis_availability_label.setVisible(not axes_available)
        for action, selector in self._axis_selectors.items():
            selector.blockSignals(True)
            selector.clear()
            selector.addItem("Ninguno", None)
            for axis in controller.available_axes:
                selector.addItem(JOYSTICK_AXIS_LABELS[axis], axis)
            index = selector.findData(controller.axis_mapping.get(action))
            if index >= 0:
                selector.setCurrentIndex(index)
            selector.setEnabled(axes_available)
            selector.blockSignals(False)
            self._axis_inverters[action].setEnabled(
                axes_available and selector.currentData() is not None
            )
            if action == "turn":
                secondary_selector = self._turn_secondary_selector
                if secondary_selector is not None:
                    secondary_selector.blockSignals(True)
                    secondary_selector.clear()
                    secondary_selector.addItem("Ninguno", None)
                    for axis in controller.available_axes:
                        secondary_selector.addItem(JOYSTICK_AXIS_LABELS[axis], axis)
                    secondary_index = secondary_selector.findData(
                        controller.axis_mapping.get("turn_secondary")
                    )
                    if secondary_index >= 0:
                        secondary_selector.setCurrentIndex(secondary_index)
                    secondary_selector.setEnabled(axes_available)
                    secondary_selector.blockSignals(False)
                    secondary_inverter = self._axis_inverters["turn_secondary"]
                    secondary_inverter.setEnabled(
                        axes_available and secondary_selector.currentData() is not None
                    )
                    secondary_inverter.blockSignals(True)
                    secondary_inverter.setChecked(
                        "turn_secondary" in controller.inverted_axes
                    )
                    secondary_inverter.blockSignals(False)
            self._axis_inverters[action].blockSignals(True)
            self._axis_inverters[action].setChecked(action in controller.inverted_axes)
            self._axis_inverters[action].blockSignals(False)
        for action, editor in self._action_editors.items():
            control = controller.action_bindings.get(action)
            editor.setText(format_joystick_binding(control) if control else "")
            editor.setPlaceholderText(
                "Haz clic para asignar botones o direcciones de cruceta"
            )
        self._apply_joystick_preview(controller)

    @pyqtSlot(str, object)
    def update_joystick_preview(self, controller_id: str, axes: dict):
        if controller_id != self._preview_controller_id:
            return
        self._preview_axes = {
            axis: float(value)
            for axis, value in axes.items()
            if axis in JOYSTICK_AXIS_LABELS
        }
        controller = self.controller_manager.get_controller(
            self._selected_controller_id
        )
        if not isinstance(controller, JoystickController):
            self.preview_joystick.reset()
            return
        self._apply_joystick_preview(controller)

    @pyqtSlot(str, object)
    def update_joystick_controls(
        self, controller_id: str, controls: tuple[JoystickControl, ...]
    ):
        if controller_id != self._preview_controller_id:
            return

        pressed_controls = set(controls)
        controller = self.controller_manager.get_controller(controller_id)
        if (
            self._active_action_editor is not None
            and self._active_capture_type is ControllerType.JOYSTICK
            and self._active_capture_controller_id == controller_id
            and isinstance(controller, JoystickController)
        ):
            newly_pressed = sorted(
                pressed_controls - self._capture_controls,
                key=lambda control: (
                    control.kind.value,
                    control.index,
                    control.direction.value if control.direction else "",
                ),
            )
            for control in newly_pressed:
                if control in self._joystick_capture_candidate:
                    continue
                duplicate_action = next(
                    (
                        action
                        for action, bindings in controller.action_bindings.items()
                        if action != self._active_action and control in bindings
                    ),
                    None,
                )
                if duplicate_action is not None:
                    control_label = format_joystick_control(control)
                    self._set_capture_status(
                        f"{control_label} ya está asignado a "
                        f"{CONTROLLER_ACTION_LABELS[duplicate_action]}.",
                        error=True,
                    )
                    continue
                self._joystick_capture_candidate.append(control)
                self._active_action_editor.setText(
                    format_joystick_binding(tuple(self._joystick_capture_candidate))
                )
                self._set_capture_status(
                    f"{format_joystick_control(control)} añadido a la asignación."
                )

        self._capture_controls = pressed_controls

    def _apply_joystick_preview(self, controller: JoystickController):
        if not self._preview_axes or controller.id != self._preview_controller_id:
            self.preview_joystick.reset()
            self.preview_speed_slider.set_input_value(0.0)
            return

        def mapped_value(action: str) -> float:
            axis = controller.axis_mapping.get(action)
            if axis not in controller.available_axes:
                return 0.0
            value = max(-1.0, min(1.0, self._preview_axes.get(axis, 0.0)))
            if action in controller.inverted_axes:
                value = -value
            return value

        turn_values = [mapped_value("turn")]
        if controller.axis_mapping.get("turn_secondary") is not None:
            turn_values.append(mapped_value("turn_secondary"))
        turn = max(turn_values, key=abs)
        forward = mapped_value("forward")
        speed = mapped_value("speed")
        self.preview_joystick.set_position(turn, forward)
        self.preview_speed_slider.set_input_value(speed)

    def _on_axis_selector_changed(self, action: str):
        selector = self._axis_selectors[action]
        self._axis_inverters[action].setEnabled(
            selector.isEnabled() and selector.currentData() is not None
        )
        self._save_joystick_settings()

    def _on_turn_secondary_axis_changed(self):
        selector = self._turn_secondary_selector
        if selector is None:
            return
        self._axis_inverters["turn_secondary"].setEnabled(
            selector.isEnabled() and selector.currentData() is not None
        )
        self._save_joystick_settings()

    def _save_joystick_settings(self, _=None):
        controller = self.controller_manager.get_controller(
            self._selected_controller_id
        )
        if (
            not isinstance(controller, JoystickController)
            or not controller.available_axes
        ):
            return
        axis_mapping = {
            action: selector.currentData()
            for action, selector in self._axis_selectors.items()
        }
        secondary_selector = self._turn_secondary_selector
        axis_mapping["turn_secondary"] = (
            secondary_selector.currentData() if secondary_selector is not None else None
        )
        if any(
            axis is not None and axis not in controller.available_axes
            for axis in axis_mapping.values()
        ):
            return
        inverted_axes = {
            action
            for action, checkbox in self._axis_inverters.items()
            if checkbox.isChecked()
        }
        self.controller_manager.set_joystick_mapping(
            controller.id, axis_mapping, inverted_axes
        )
        self._apply_joystick_preview(controller)

    def _show_configuration_error(self, message: str):
        self.status_label.setStyleSheet("color: #f44336;")
        self.status_label.setText(
            f"No se pudo cargar o guardar la configuración: {message}"
        )

    @pyqtSlot(str)
    def show_input_error(self, message: str):
        self.status_label.setStyleSheet("color: #f44336;")
        self.status_label.setText(f"No se pudo iniciar SDL2: {message}")
