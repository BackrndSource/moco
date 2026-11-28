"""User interface for discovering and configuring input controllers."""

import json
from pathlib import Path

from PyQt5.QtCore import QEvent, QSize, QTimer, Qt, pyqtSignal, pyqtSlot
from PyQt5.QtGui import (
    QColor,
    QIcon,
    QKeySequence,
    QPainter,
    QPainterPath,
    QPen,
    QPixmap,
)
from PyQt5.QtWidgets import (
    QApplication,
    QCheckBox,
    QComboBox,
    QDoubleSpinBox,
    QFormLayout,
    QGroupBox,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QPushButton,
    QScrollArea,
    QSpinBox,
    QSizePolicy,
    QVBoxLayout,
    QWidget,
)

from core.controllers.manager import ControllerManager
from core.controllers.motion_ramp import (
    MotionCurve,
    MotionRampConfig,
    curve_progress,
)
from core.controllers.models import (
    CONTROLLER_ACTION_LABELS,
    ControllerAction,
    ControllerType,
    JoystickControl,
    JoystickController,
    KeyboardController,
)
from ui.widgets.controls.normalized_value_slider import NormalizedValueSlider
from ui.widgets.cards.abstract_card_list import CardSelectionMode
from ui.widgets.cards.controller_cards import (
    ControllerCardItem,
    ControllerCardList,
)
from ui.tabs.base import BaseTab
from ui.theme import set_button_variant, set_status_state, set_visual_state
from ui.theme.palette import PALETTE
from ui.theme.layouts import (
    ALIGN_HCENTER,
    ALIGN_LEFT_CENTER,
    ALIGN_VCENTER,
    configure_layout,
)
from ui.theme.metrics import (
    CONTROLLER_DEVICE_PANEL_MARGINS,
    CONTROLLER_LIST_MIN_WIDTH,
    ICON_BUTTON_SIZE,
    JOYSTICK_PREVIEW_SIZE,
    SPACE_MD,
    SPACE_SM,
    SPACE_TIGHT,
    SPACE_XS,
    SPACE_XL,
    ZERO_MARGINS,
)
from ui.widgets.controls.velocity_joystick import VelocityJoystick
from .binding_widgets import (
    ActionBindingCaptureEdit,
    WheelSafeComboBox,
    format_controller_image_name,
    format_joystick_binding,
    format_joystick_control,
)

JOYSTICK_AXIS_LABELS = {f"axis_{index}": f"Eje {index}" for index in range(32)}
CONTROLLER_IMAGE_DIR = Path(__file__).resolve().parents[2] / "assets"












class ControllerSettingsTab(BaseTab):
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
        content_layout = self.content_layout

        content = QHBoxLayout()
        content.setSpacing(SPACE_MD)
        left_panel = QWidget()
        left_layout = QVBoxLayout(left_panel)
        configure_layout(left_layout, margins=ZERO_MARGINS, spacing=SPACE_MD)
        devices_group = QGroupBox("Controladores detectados")
        devices_layout = QVBoxLayout(devices_group)
        configure_layout(
            devices_layout,
            margins=CONTROLLER_DEVICE_PANEL_MARGINS,
            spacing=SPACE_MD,
        )
        self.controller_cards = ControllerCardList(
            "No se detectaron controladores.",
            selection_mode=CardSelectionMode.SINGLE,
        )
        self.controller_cards.setMinimumWidth(CONTROLLER_LIST_MIN_WIDTH)
        self.controller_cards.selection_changed.connect(
            self._on_controller_cards_selection_changed
        )
        devices_layout.addWidget(self.controller_cards)
        left_layout.addWidget(devices_group, 1)
        content.addWidget(left_panel, 1)

        self.details_content = QWidget()
        details_content_layout = QVBoxLayout(self.details_content)
        configure_layout(details_content_layout, margins=ZERO_MARGINS, spacing=SPACE_SM)
        self.empty_detail_label = QLabel("Selecciona un controlador.")
        self.empty_detail_label.setWordWrap(True)
        details_content_layout.addWidget(self.empty_detail_label)

        self.controller_name_group = QGroupBox("General")
        general_layout = QVBoxLayout(self.controller_name_group)
        name_layout = QHBoxLayout()
        name_layout.setSpacing(SPACE_XL)
        name_layout.addWidget(QLabel("Nombre"))
        self.controller_name_edit = QLineEdit()
        self.controller_name_edit.setToolTip(
            "Déjalo vacío para usar el nombre original del dispositivo."
        )
        self.controller_name_edit.editingFinished.connect(
            self._save_controller_custom_name
        )
        name_layout.addWidget(self.controller_name_edit, 1)
        general_layout.addLayout(name_layout)

        details_content_layout.addWidget(self.controller_name_group)

        ramp_row = QHBoxLayout()
        ramp_row.setSpacing(SPACE_SM)
        self._motion_sections = {}
        self.linear_ramp_group = self._create_ramp_group(
            "Avance y retroceso", "linear"
        )
        self.angular_ramp_group = self._create_ramp_group("Giro", "angular")
        ramp_row.addWidget(self.linear_ramp_group, 1)
        ramp_row.addWidget(self.angular_ramp_group, 1)
        details_content_layout.addLayout(ramp_row)

        self.joystick_group = self._create_joystick_group()
        details_content_layout.addWidget(self.joystick_group)

        self.action_group = self._create_action_group()
        details_content_layout.addWidget(self.action_group)
        self.reset_controller_button = QPushButton(
            "Restaurar valores predeterminados"
        )
        set_button_variant(self.reset_controller_button, "secondary")
        self.reset_controller_button.clicked.connect(
            self._reset_selected_controller
        )
        details_content_layout.addWidget(
            self.reset_controller_button, 0, ALIGN_LEFT_CENTER
        )
        details_content_layout.addStretch()

        details_scroll = QScrollArea()
        details_scroll.setWidgetResizable(True)
        details_scroll.setWidget(self.details_content)
        details_group = QGroupBox("Configuración del controlador")
        details_group_layout = QVBoxLayout(details_group)
        details_group_layout.addWidget(details_scroll)
        content.addWidget(details_group, 2)
        content_layout.addLayout(content, 1)

    def _create_ramp_group(self, title: str, axis: str) -> QGroupBox:
        group = QGroupBox(title)
        layout = QVBoxLayout(group)

        enabled = QCheckBox("Suavizar arranque")
        enabled.setToolTip("Aumenta la velocidad gradualmente al iniciar el movimiento.")

        options = QHBoxLayout()
        curve = WheelSafeComboBox()
        curve.setIconSize(QSize(52, 30))
        for value, label in (
            (MotionCurve.LINEAR, "Lineal"),
            (MotionCurve.EXPONENTIAL, "Exponencial"),
            (MotionCurve.INVERSE_EXPONENTIAL, "Exponencial inversa"),
        ):
            curve.addItem(self._curve_icon(value), label, value)
        curve.setToolTip("Forma visual de la aceleración desde 0 % hasta 100 %.")
        options.addWidget(curve, 1)

        duration = QSpinBox()
        duration.setRange(50, 5000)
        duration.setSingleStep(50)
        duration.setSuffix(" ms")
        duration.setToolTip("Tiempo que tarda la velocidad en llegar al 100 %.")
        options.addWidget(duration)

        velocity_row = QHBoxLayout()
        velocity_row.addWidget(
            QLabel(
                "Velocidad lineal máxima"
                if axis == "linear"
                else "Velocidad angular máxima"
            )
        )
        velocity = QDoubleSpinBox()
        velocity.setRange(0.1, 50.0)
        velocity.setDecimals(1)
        velocity.setSingleStep(0.1)
        velocity.setSuffix(" m/s" if axis == "linear" else " rad/s")
        velocity.setToolTip(
            "Límite lineal de este controlador."
            if axis == "linear"
            else "Límite angular de este controlador."
        )
        velocity_row.addWidget(velocity, 1)
        layout.addLayout(velocity_row)

        layout.addWidget(enabled)
        layout.addLayout(options)

        self._motion_sections[axis] = {
            "group": group,
            "enabled": enabled,
            "curve": curve,
            "duration": duration,
            "velocity": velocity,
        }
        enabled.toggled.connect(
            lambda checked, selected_axis=axis: self._set_ramp_options_enabled(
                selected_axis, checked
            )
        )
        enabled.toggled.connect(self._save_controller_motion_ramps)
        curve.currentIndexChanged.connect(self._save_controller_motion_ramps)
        duration.valueChanged.connect(self._save_controller_motion_ramps)
        velocity.valueChanged.connect(self._save_controller_velocity_limits)
        return group

    @staticmethod
    def _curve_icon(curve: MotionCurve) -> QIcon:
        pixmap = QPixmap(56, 34)
        pixmap.fill(Qt.transparent)
        painter = QPainter(pixmap)
        painter.setRenderHint(QPainter.Antialiasing)
        painter.setPen(QPen(QColor(PALETTE["border"]), 1))
        painter.drawLine(3, 30, 53, 30)
        painter.drawLine(3, 3, 3, 30)

        path = QPainterPath()
        path.moveTo(4, 29)
        for step in range(1, 33):
            progress = step / 32.0
            value = curve_progress(curve, progress)
            path.lineTo(4 + 48 * progress, 29 - 24 * value)
        painter.setPen(QPen(QColor(PALETTE["accent"]), 2))
        painter.drawPath(path)
        painter.end()
        return QIcon(pixmap)

    def _set_ramp_options_enabled(self, axis: str, enabled: bool):
        controls = self._motion_sections[axis]
        controls["curve"].setEnabled(enabled)
        controls["duration"].setEnabled(enabled)

    def _load_motion_profile(self, controller):
        for axis, config in (
            ("linear", controller.linear_ramp),
            ("angular", controller.angular_ramp),
        ):
            controls = self._motion_sections[axis]
            controls["enabled"].blockSignals(True)
            controls["curve"].blockSignals(True)
            controls["duration"].blockSignals(True)
            controls["velocity"].blockSignals(True)
            controls["enabled"].setChecked(config.enabled)
            controls["curve"].setCurrentIndex(
                controls["curve"].findData(config.curve)
            )
            controls["duration"].setValue(config.duration_ms)
            controls["velocity"].setValue(
                controller.max_linear_velocity
                if axis == "linear"
                else controller.max_angular_velocity
            )
            controls["enabled"].blockSignals(False)
            controls["curve"].blockSignals(False)
            controls["duration"].blockSignals(False)
            controls["velocity"].blockSignals(False)
            self._set_ramp_options_enabled(axis, config.enabled)

    def _save_controller_motion_ramps(self, _value=None):
        if self._selected_controller_id is None:
            return
        configs = {}
        for axis, controls in self._motion_sections.items():
            configs[axis] = MotionRampConfig(
                enabled=controls["enabled"].isChecked(),
                curve=controls["curve"].currentData(),
                duration_ms=controls["duration"].value(),
            )
        self.controller_manager.set_controller_motion_ramps(
            self._selected_controller_id,
            configs["linear"],
            configs["angular"],
        )

    def _create_action_group(self) -> QGroupBox:
        group = QGroupBox("Asignación de acciones")
        layout = QVBoxLayout(group)

        form = QFormLayout()
        form.setLabelAlignment(ALIGN_LEFT_CENTER)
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
            configure_layout(row_layout, margins=ZERO_MARGINS, spacing=SPACE_XS)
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
                button.setFixedSize(ICON_BUTTON_SIZE, ICON_BUTTON_SIZE)
                button.setProperty("iconButton", "true")
                set_button_variant(button, "secondary", compact=True)
            set_button_variant(confirm_button, "primary", compact=True)
            set_button_variant(clear_button, "danger", compact=True)
            confirm_button.hide()
            cancel_button.hide()
            row_layout.addWidget(confirm_button, 0, ALIGN_VCENTER)
            row_layout.addWidget(cancel_button, 0, ALIGN_VCENTER)
            row_layout.addWidget(clear_button, 0, ALIGN_VCENTER)
            self._action_capture_buttons[action] = (
                confirm_button,
                cancel_button,
                clear_button,
            )
            field_label = QLabel(label)
            field_label.setAlignment(ALIGN_LEFT_CENTER)
            label_container = QWidget()
            label_container.setSizePolicy(QSizePolicy.Preferred, QSizePolicy.Expanding)
            label_layout = QVBoxLayout(label_container)
            configure_layout(label_layout, margins=ZERO_MARGINS)
            label_layout.addStretch()
            label_layout.addWidget(field_label)
            label_layout.addStretch()
            form.addRow(label_container, row)
        layout.addLayout(form)
        group.hide()
        return group

    @staticmethod
    def _parse_key_binding(binding: str) -> tuple[str, ...]:
        try:
            keys = json.loads(binding)
        except json.JSONDecodeError:
            return ()
        if not isinstance(keys, list) or any(not isinstance(key, str) for key in keys):
            return ()

        normalized = []
        for key in keys:
            sequence = QKeySequence(key, QKeySequence.PortableText)
            if sequence.count() != 1:
                return ()
            portable_key = sequence.toString(QKeySequence.PortableText)
            if portable_key and portable_key not in normalized:
                normalized.append(portable_key)
            if len(normalized) > 4:
                return ()
        return tuple(normalized)

    @classmethod
    def _normalize_key_binding(cls, binding: str) -> str:
        return " / ".join(cls._parse_key_binding(binding))

    @classmethod
    def _key_binding_keys(cls, binding: str) -> list[str]:
        return list(cls._parse_key_binding(binding))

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
                "Pulsa una o más teclas alternativas; todas ejecutarán la misma acción."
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
            else "Pulsa una o m\u00e1s teclas alternativas..."
        )
        set_visual_state(editor, "captureActive", "true")
        editor.setToolTip(
            "Capturando controles. Pulsa varios y confirma para guardarlos."
            if joystick_capture
            else "Cada tecla capturada ejecutará esta acción; pulsa confirmar para guardar."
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
            editor.setToolTip(f"{key} ya está añadida; se omite.")
            self._set_capture_status(
                f"{key} ya está añadida; se omite.", error=True
            )
            return
        if len(self._keyboard_capture_candidate) >= 4:
            editor.setToolTip("Puedes asignar hasta cuatro teclas alternativas.")
            self._set_capture_status(
                "Puedes asignar hasta cuatro teclas alternativas.", error=True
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
        editor.setText(" / ".join(self._keyboard_capture_candidate))
        editor.setToolTip("Capturando teclas alternativas; Esc cancela.")
        self._set_capture_status(
            f"Tecla {key} añadida. Puedes agregar otra alternativa o confirmar."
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
                    action,
                    json.dumps(self._keyboard_capture_candidate, ensure_ascii=False),
                )
            else:
                editor.setText(self._capture_original)
        else:
            editor.setText(self._capture_original)

        set_visual_state(editor, "captureActive", "false")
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
            self.controller_manager.set_keyboard_binding(action, "[]")
        self._action_editors[action].clear()

    def _set_capture_status(self, message: str, error: bool = False):
        set_status_state(self.status_label, "error" if error else "success")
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
        configure_layout(layout, margins=ZERO_MARGINS)
        axis_group = QGroupBox("Asignación de ejes")
        axis_layout = QVBoxLayout(axis_group)
        self.axis_availability_label = QLabel(
            "No se pudieron detectar los ejes de este joystick."
        )
        self.axis_availability_label.setWordWrap(True)
        axis_layout.addWidget(self.axis_availability_label)
        form = QFormLayout()
        form.setLabelAlignment(ALIGN_LEFT_CENTER)

        for action, label in (
            ("forward", "Avance / retroceso"),
            ("turn", "Giro"),
            ("speed", "Velocidad"),
        ):
            row = QWidget()
            row_layout = QHBoxLayout(row)
            configure_layout(row_layout, margins=ZERO_MARGINS)
            selector = WheelSafeComboBox()
            selector.view().setSpacing(SPACE_TIGHT)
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
                secondary_selector.view().setSpacing(SPACE_TIGHT)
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
            field_label.setAlignment(ALIGN_LEFT_CENTER)
            label_container = QWidget()
            label_container.setSizePolicy(QSizePolicy.Preferred, QSizePolicy.Expanding)
            label_layout = QVBoxLayout(label_container)
            configure_layout(label_layout, margins=ZERO_MARGINS)
            label_layout.addStretch()
            label_layout.addWidget(field_label)
            label_layout.addStretch()
            form.addRow(label_container, row)
        axis_layout.addLayout(form)
        layout.addWidget(axis_group, 1)

        preview_group = QGroupBox("Prueba del joystick")
        preview_layout = QVBoxLayout(preview_group)
        self.preview_joystick = VelocityJoystick(
            size=JOYSTICK_PREVIEW_SIZE,
            mouse_enabled=False,
        )
        preview_layout.addWidget(self.preview_joystick, 0, ALIGN_HCENTER)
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
        selected_controller = next(
            (controller for controller in controllers if controller.id == selected_id),
            controllers[0] if controllers else None,
        )
        selected_keys = (
            (selected_controller.id,) if selected_controller is not None else ()
        )
        self.controller_cards.set_items(
            [self._controller_card_item(controller) for controller in controllers],
            selected_keys=selected_keys,
        )
        if selected_controller is not None:
            self._selected_controller_id = selected_controller.id
            self._show_controller(selected_controller)
        else:
            self._selected_controller_id = None
            self._show_controller(None)
        self._emit_preview_controller_changed()

    def _controller_card_item(self, controller) -> ControllerCardItem:
        is_keyboard = controller.controller_type is ControllerType.KEYBOARD
        device_type = "Teclado" if is_keyboard else "Joystick"
        device_id = (
            f"{controller.vendor_id:04X}:{controller.product_id:04X}"
            if controller.vendor_id is not None and controller.product_id is not None
            else "ID no disponible"
        )
        return ControllerCardItem(
            key=controller.id,
            title=controller.display_name,
            subtitle=controller.name,
            image_path=self._controller_image_path(controller),
            details=(device_type, device_id),
            status="Conectado" if controller.connected else "Desconectado",
            status_tone="success" if controller.connected else "neutral",
            tooltip=controller.id,
            detail_tooltips=("", "VID:PID" if controller.vendor_id is not None else ""),
        )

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

    def _on_controller_cards_selection_changed(self, selected_keys: tuple[str, ...]):
        controller_id = selected_keys[0] if selected_keys else None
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
        self.controller_name_group.setVisible(controller is not None)
        self.linear_ramp_group.setVisible(controller is not None)
        self.angular_ramp_group.setVisible(controller is not None)
        self.action_group.setVisible(is_keyboard or is_joystick)
        self.joystick_group.setVisible(is_joystick)
        self.reset_controller_button.setVisible(controller is not None)
        if controller is not None:
            self._load_motion_profile(controller)
            self.controller_name_edit.setPlaceholderText(controller.name)
            if not self.controller_name_edit.hasFocus():
                self.controller_name_edit.setText(controller.custom_name or "")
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

    def _save_controller_custom_name(self):
        if self._selected_controller_id is None:
            return
        self.controller_manager.set_controller_custom_name(
            self._selected_controller_id,
            self.controller_name_edit.text(),
        )

    def _reset_selected_controller(self):
        if self._selected_controller_id is None:
            return
        if self._active_action_editor is not None:
            self._finish_action_capture(commit=False)
        if self.controller_manager.reset_controller_to_defaults(
            self._selected_controller_id
        ):
            set_status_state(self.status_label, "success")
            self.status_label.setText(
                "Configuración del controlador restaurada."
            )

    def _save_controller_velocity_limits(self, _value=None):
        if self._selected_controller_id is None:
            return
        self.controller_manager.set_controller_velocity_limits(
            self._selected_controller_id,
            self._motion_sections["linear"]["velocity"].value(),
            self._motion_sections["angular"]["velocity"].value(),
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
        set_status_state(self.status_label, "error")
        self.status_label.setText(
            f"No se pudo cargar o guardar la configuración: {message}"
        )

    @pyqtSlot(str)
    def show_input_error(self, message: str):
        set_status_state(self.status_label, "error")
        self.status_label.setText(f"No se pudo iniciar SDL2: {message}")
