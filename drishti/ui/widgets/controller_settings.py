"""User interface for discovering and configuring input controllers."""

import math
import time

from PyQt5.QtCore import QEvent, QTimer, Qt, pyqtSignal, pyqtSlot
from PyQt5.QtGui import QKeyEvent, QKeySequence
from PyQt5.QtWidgets import (
    QApplication,
    QCheckBox,
    QComboBox,
    QFormLayout,
    QHeaderView,
    QGroupBox,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QPushButton,
    QScrollArea,
    QSizePolicy,
    QSpinBox,
    QTableWidget,
    QTableWidgetItem,
    QVBoxLayout,
    QWidget,
)

from ui.controllers.manager import ControllerManager
from ui.controllers.models import (
    CONTROLLER_ACTION_LABELS,
    ControllerAction,
    ControllerType,
    JoystickController,
    KeyboardController,
)
from ui.widgets.normalized_value_slider import NormalizedValueSlider
from ui.widgets.status_bar import StatusBar
from ui.widgets.theme import DARK_WIDGET_STYLESHEET
from ui.widgets.velocity_joystick import VelocityJoystick

JOYSTICK_AXIS_LABELS = {f"axis_{index}": f"Eje {index}" for index in range(32)}


class KeySequenceCaptureEdit(QLineEdit):
    capture_started = pyqtSignal(object)
    key_captured = pyqtSignal(object, str)
    capture_cancelled = pyqtSignal(object)
    capture_confirmed = pyqtSignal(object)
    focus_left = pyqtSignal(object)
    capture_message = pyqtSignal(object, str)

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setReadOnly(True)
        self.setPlaceholderText("Haz clic para asignar una tecla")
        self.setPlaceholderText("Pulsa una o más teclas...")

    def focusInEvent(self, event):
        super().focusInEvent(event)
        self.capture_started.emit(self)

    def focusOutEvent(self, event):
        super().focusOutEvent(event)
        QTimer.singleShot(0, lambda: self.focus_left.emit(self))

    def keyPressEvent(self, event: QKeyEvent):
        if event.isAutoRepeat():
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
        self._key_editors: dict[ControllerAction, KeySequenceCaptureEdit] = {}
        self._axis_selectors: dict[str, QComboBox] = {}
        self._axis_inverters: dict[str, QCheckBox] = {}
        self._turn_secondary_selector: QComboBox | None = None
        self._selected_controller_id = None
        self._preview_controller_id = None
        self._preview_axes: dict[str, float] = {}
        self._active_key_editor: KeySequenceCaptureEdit | None = None
        self._active_key_action: ControllerAction | None = None
        self._key_capture_original = ""
        self._key_capture_candidate: list[str] = []
        self._key_capture_buttons: dict[
            ControllerAction, tuple[QPushButton, QPushButton, QPushButton]
        ] = {}
        self._next_scan_at = controller_manager.next_scan_at
        self._countdown_timer = QTimer(self)
        self._countdown_timer.setInterval(1000)
        self._countdown_timer.timeout.connect(self._update_scan_countdown)
        self._setup_ui()
        self.controller_manager.controllers_changed.connect(self._refresh_devices)
        self.controller_manager.scan_started.connect(self._on_scan_started)
        self.controller_manager.scan_interval_changed.connect(
            self._on_scan_interval_changed
        )
        self.controller_manager.automatic_scan_changed.connect(
            self._on_automatic_scan_changed
        )
        self.controller_manager.scan_failed.connect(self._show_scan_error)
        self.controller_manager.scan_completed.connect(self._show_scan_result)
        self.controller_manager.configuration_failed.connect(
            self._show_configuration_error
        )
        self._refresh_devices()
        if self.controller_manager.scan_error:
            self._show_scan_error(self.controller_manager.scan_error)
        else:
            self._show_scan_result(
                sum(
                    controller.connected
                    for controller in self.controller_manager.controllers
                )
            )
        if self.controller_manager.configuration_error:
            self._show_configuration_error(self.controller_manager.configuration_error)
        self._countdown_timer.start()
        self._update_scan_countdown()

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
        scan_group = QGroupBox("Escaneo de controladores")
        scan_layout = QHBoxLayout(scan_group)
        self.refresh_button = QPushButton("Escanear")
        self.refresh_button.setFixedWidth(120)
        self.refresh_button.clicked.connect(self._start_scan)
        scan_layout.addWidget(self.refresh_button)
        self.auto_scan_checkbox = QCheckBox("Auto")
        self.auto_scan_checkbox.setToolTip(
            "Activar el escaneo periódico de controladores"
        )
        self.auto_scan_checkbox.setChecked(
            self.controller_manager.automatic_scan_enabled
        )
        self.auto_scan_checkbox.toggled.connect(
            self.controller_manager.set_automatic_scan_enabled
        )
        scan_layout.addWidget(self.auto_scan_checkbox)
        self.interval_spinbox = QSpinBox()
        self.interval_spinbox.setRange(1, 3600)
        self.interval_spinbox.setValue(
            max(1, self.controller_manager.scan_interval_ms // 1000)
        )
        self.interval_spinbox.setPrefix("cada ")
        self.interval_spinbox.setSuffix(" s")
        self.interval_spinbox.setToolTip("Intervalo entre 1 y 3600 segundos")
        self.interval_spinbox.valueChanged.connect(self._update_scan_interval)
        scan_layout.addWidget(self.interval_spinbox)
        scan_layout.addStretch()
        left_layout.addWidget(scan_group)

        devices_group = QGroupBox("Controladores detectados")
        devices_layout = QVBoxLayout(devices_group)
        devices_layout.setSpacing(10)
        self.devices_table = QTableWidget(0, 4)
        self.devices_table.setHorizontalHeaderLabels(
            ["Controlador", "Tipo", "VID:PID", "Estado"]
        )
        header = self.devices_table.horizontalHeader()
        header.setSectionResizeMode(0, QHeaderView.Stretch)
        for column in range(1, self.devices_table.columnCount()):
            header.setSectionResizeMode(column, QHeaderView.ResizeToContents)
        self.devices_table.setSelectionBehavior(QTableWidget.SelectRows)
        self.devices_table.setSelectionMode(QTableWidget.SingleSelection)
        self.devices_table.setEditTriggers(QTableWidget.NoEditTriggers)
        self.devices_table.setAlternatingRowColors(True)
        self.devices_table.verticalHeader().setVisible(False)
        self.devices_table.itemSelectionChanged.connect(
            self._on_device_selection_changed
        )
        devices_layout.addWidget(self.devices_table)
        left_layout.addWidget(devices_group, 1)
        content.addWidget(left_panel, 1)

        self.details_content = QWidget()
        details_content_layout = QVBoxLayout(self.details_content)
        details_content_layout.setContentsMargins(0, 0, 0, 0)
        self.empty_detail_label = QLabel("Selecciona un controlador.")
        self.empty_detail_label.setWordWrap(True)
        details_content_layout.addWidget(self.empty_detail_label)

        self.keyboard_group = self._create_keyboard_group()
        details_content_layout.addWidget(self.keyboard_group)

        self.joystick_group = self._create_joystick_group()
        details_content_layout.addWidget(self.joystick_group)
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
        self.scan_countdown_label = QLabel()
        self.status_bar.content_layout.addWidget(self.scan_countdown_label)
        self.status_label = QLabel("La detección automática se actualiza cada segundo.")
        self.status_label.setWordWrap(True)
        self.status_bar.content_layout.addWidget(self.status_label, 1)
        root.addWidget(self.status_bar)

    def _create_keyboard_group(self) -> QGroupBox:
        group = QGroupBox("Asignacion de teclas")
        layout = QVBoxLayout(group)

        form = QFormLayout()
        form.setLabelAlignment(Qt.AlignLeft | Qt.AlignVCenter)
        for action, label in CONTROLLER_ACTION_LABELS.items():
            editor = KeySequenceCaptureEdit()
            editor.setText(
                self._normalize_key_binding(
                    self.controller_manager.keyboard_bindings[action]
                )
            )
            editor.capture_started.connect(self._start_key_capture)
            editor.key_captured.connect(self._on_key_captured)
            editor.capture_cancelled.connect(self._cancel_key_capture)
            editor.capture_confirmed.connect(self._confirm_key_capture)
            editor.focus_left.connect(self._on_key_capture_focus_left)
            editor.capture_message.connect(self._show_key_capture_message)
            self._key_editors[action] = editor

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
                    self._confirm_key_capture(selected_editor)
                )
            )
            cancel_button = QPushButton("×")
            cancel_button.setToolTip("Cancelar captura")
            cancel_button.setFocusPolicy(Qt.NoFocus)
            cancel_button.clicked.connect(
                lambda _, selected_editor=editor: (
                    self._cancel_key_capture(selected_editor)
                )
            )
            clear_button = QPushButton("⌫")
            clear_button.setToolTip("Borrar asignación")
            clear_button.setFocusPolicy(Qt.NoFocus)
            clear_button.clicked.connect(
                lambda _, selected_action=action: (
                    self._clear_key_binding(selected_action)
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
            for button in (confirm_button, cancel_button):
                button.hide()
                row_layout.addWidget(button, 0, Qt.AlignVCenter)
            row_layout.addWidget(clear_button, 0, Qt.AlignVCenter)
            self._key_capture_buttons[action] = (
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

    def _start_key_capture(self, editor: KeySequenceCaptureEdit):
        if self._active_key_editor is editor:
            return
        if self._active_key_editor is not None:
            self._finish_key_capture(commit=True)

        self._active_key_editor = editor
        self._active_key_action = next(
            action for action, field in self._key_editors.items() if field is editor
        )
        self._key_capture_original = editor.text()
        self._key_capture_candidate = []
        editor.clear()
        editor.setPlaceholderText("Esperando que pulses una tecla...")
        editor.setStyleSheet("border: 2px solid #4CAF50; padding: 6px;")
        editor.setToolTip("Capturando teclas sucesivas; ✓ guarda, × cancela.")
        self._set_keyboard_capture_status(
            "Esperando teclas para registrarlas. Pulsa una o más, una por una."
        )
        buttons = self._key_capture_buttons[self._active_key_action]
        buttons[0].show()
        buttons[1].show()
        application = QApplication.instance()
        if application is not None:
            application.installEventFilter(self)

    def _on_key_captured(self, editor: KeySequenceCaptureEdit, key: str):
        if editor is not self._active_key_editor:
            return
        if key in self._key_capture_candidate:
            editor.setToolTip(f"{key} ya está en esta secuencia; se omite.")
            self._set_keyboard_capture_status(
                f"{key} ya está en esta secuencia; se omite.", error=True
            )
            return
        if len(self._key_capture_candidate) >= 4:
            editor.setToolTip("La secuencia admite hasta cuatro teclas.")
            self._set_keyboard_capture_status(
                "La secuencia admite hasta cuatro teclas.", error=True
            )
            return
        bindings = self.controller_manager.keyboard_bindings
        duplicate_action = next(
            (
                action
                for action, binding in bindings.items()
                if action != self._active_key_action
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
            self._set_keyboard_capture_status(message, error=True)
            return
        self._key_capture_candidate.append(key)
        editor.setText(", ".join(self._key_capture_candidate))
        editor.setToolTip("Capturando teclas sucesivas; ✓ guarda, × cancela.")
        self._set_keyboard_capture_status(
            f"Tecla {key} registrada. Puedes pulsar otra o confirmar."
        )

    def _show_key_capture_message(self, editor: KeySequenceCaptureEdit, message: str):
        if editor is not self._active_key_editor:
            return
        editor.setToolTip(message)
        self._set_keyboard_capture_status(message, error=True)

    def _confirm_key_capture(self, editor: KeySequenceCaptureEdit):
        if editor is self._active_key_editor:
            self._finish_key_capture(commit=True)

    def _cancel_key_capture(self, editor: KeySequenceCaptureEdit):
        if editor is self._active_key_editor:
            self._finish_key_capture(commit=False)

    def _on_key_capture_focus_left(self, editor: KeySequenceCaptureEdit):
        if editor is not self._active_key_editor:
            return
        buttons = self._key_capture_buttons[self._active_key_action]
        if QApplication.focusWidget() in buttons:
            return
        self._finish_key_capture(commit=True)

    def _finish_key_capture(self, commit: bool):
        editor = self._active_key_editor
        action = self._active_key_action
        if editor is None or action is None:
            return

        if commit and self._key_capture_candidate:
            self.controller_manager.set_keyboard_binding(
                action, ", ".join(self._key_capture_candidate)
            )
        else:
            editor.setText(self._key_capture_original)

        editor.setStyleSheet("")
        editor.setToolTip("")
        editor.setPlaceholderText("Pulsa una o más teclas...")
        self._active_key_editor = None
        self._active_key_action = None
        self._key_capture_candidate = []
        buttons = self._key_capture_buttons[action]
        buttons[0].hide()
        buttons[1].hide()
        application = QApplication.instance()
        if application is not None:
            application.removeEventFilter(self)
        editor.deselect()
        self._restore_status_bar_after_key_capture()

    def _clear_key_binding(self, action: ControllerAction):
        if action == self._active_key_action:
            self._finish_key_capture(commit=False)
        self.controller_manager.set_keyboard_binding(action, "")
        self._key_editors[action].clear()

    def _set_keyboard_capture_status(self, message: str, error: bool = False):
        self.status_label.setStyleSheet(
            "color: #f44336;" if error else "color: #81C784;"
        )
        self.status_label.setText(message)

    def _restore_status_bar_after_key_capture(self):
        if self.controller_manager.configuration_error:
            self._show_configuration_error(self.controller_manager.configuration_error)
        elif self.controller_manager.scan_error:
            self._show_scan_error(self.controller_manager.scan_error)
        else:
            self._show_scan_result(
                sum(
                    controller.connected
                    for controller in self.controller_manager.controllers
                )
            )

    def eventFilter(self, watched, event):
        editor = self._active_key_editor
        buttons = (
            self._key_capture_buttons[self._active_key_action]
            if self._active_key_action is not None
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
            self._finish_key_capture(commit=True)
        return super().eventFilter(watched, event)

    def _create_joystick_group(self) -> QGroupBox:
        group = QGroupBox("Asignación de ejes")
        layout = QVBoxLayout(group)
        self.axis_availability_label = QLabel(
            "No se pudieron detectar los ejes de este joystick."
        )
        self.axis_availability_label.setWordWrap(True)
        layout.addWidget(self.axis_availability_label)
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
            selector = QComboBox()
            selector.view().setSpacing(2)
            selector.currentIndexChanged.connect(self._save_joystick_settings)
            self._axis_selectors[action] = selector
            row_layout.addWidget(selector, 1)

            if action == "turn":
                primary_invert = QCheckBox("Inv.")
                primary_invert.setToolTip("Invertir el eje principal de giro")
                primary_invert.toggled.connect(self._save_joystick_settings)
                self._axis_inverters[action] = primary_invert
                row_layout.addWidget(primary_invert)

                row_layout.addWidget(QLabel("/"))
                secondary_selector = QComboBox()
                secondary_selector.view().setSpacing(2)
                secondary_selector.addItem("", None)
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
            label_container.setSizePolicy(
                QSizePolicy.Preferred, QSizePolicy.Expanding
            )
            label_layout = QVBoxLayout(label_container)
            label_layout.setContentsMargins(0, 0, 0, 0)
            label_layout.addStretch()
            label_layout.addWidget(field_label)
            label_layout.addStretch()
            form.addRow(label_container, row)
        layout.addLayout(form)

        preview_group = QGroupBox("Prueba del joystick")
        preview_layout = QHBoxLayout(preview_group)
        self.preview_joystick = VelocityJoystick(size=120, mouse_enabled=False)
        preview_layout.addWidget(self.preview_joystick)
        preview_details = QVBoxLayout()
        self.preview_status_label = QLabel(
            "Mueve el joystick físico para ver la respuesta. "
            "Esta prueba no controla el robot."
        )
        self.preview_status_label.setWordWrap(True)
        preview_details.addWidget(self.preview_status_label)
        self.preview_buttons_label = QLabel("Botones pulsados: ninguno")
        self.preview_buttons_label.setWordWrap(True)
        preview_details.addWidget(self.preview_buttons_label)
        self.preview_speed_slider = NormalizedValueSlider("Velocidad")
        self.preview_speed_slider.set_read_only()
        preview_details.addWidget(self.preview_speed_slider)
        preview_details.addStretch()
        preview_layout.addLayout(preview_details, 1)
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
        self.devices_table.blockSignals(True)
        self.devices_table.setRowCount(len(controllers))
        selected_row = -1
        for row, controller in enumerate(controllers):
            name_item = QTableWidgetItem(controller.name)
            name_item.setData(Qt.UserRole, controller.id)
            name_item.setToolTip(controller.id)
            type_text = (
                "Teclado"
                if controller.controller_type is ControllerType.KEYBOARD
                else "Joystick / HID"
            )
            device_id_text = (
                f"{controller.vendor_id:04X}:{controller.product_id:04X}"
                if controller.vendor_id is not None
                and controller.product_id is not None
                else "--"
            )
            for column, item in enumerate(
                (
                    name_item,
                    QTableWidgetItem(type_text),
                    QTableWidgetItem(device_id_text),
                    QTableWidgetItem(
                        "Conectado" if controller.connected else "Desconectado"
                    ),
                )
            ):
                self.devices_table.setItem(row, column, item)
            if controller.id == selected_id:
                selected_row = row
        if selected_row >= 0:
            self.devices_table.selectRow(selected_row)
            self._selected_controller_id = selected_id
            self._show_controller(self.controller_manager.get_controller(selected_id))
        elif controllers:
            self.devices_table.selectRow(0)
            self._selected_controller_id = controllers[0].id
            self._show_controller(controllers[0])
        else:
            self._selected_controller_id = None
            self._show_controller(None)
        self.devices_table.blockSignals(False)
        self._emit_preview_controller_changed()

    def _on_device_selection_changed(self):
        row = self.devices_table.currentRow()
        if row < 0:
            self._selected_controller_id = None
            self._show_controller(None)
            self._emit_preview_controller_changed()
            return
        item = self.devices_table.item(row, 0)
        if item is None:
            return
        controller_id = item.data(Qt.UserRole)
        self._selected_controller_id = controller_id
        controller = self.controller_manager.get_controller(controller_id)
        self._show_controller(controller)
        self._emit_preview_controller_changed()

    def _emit_preview_controller_changed(self):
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
        self.preview_buttons_label.setText("Botones pulsados: ninguno")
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
        self.keyboard_group.setVisible(is_keyboard)
        self.joystick_group.setVisible(is_joystick)
        if is_joystick:
            self._load_joystick_settings(controller)
        else:
            self.preview_joystick.reset()

    def _load_joystick_settings(self, controller: JoystickController):
        axes_available = bool(controller.available_axes)
        self.axis_availability_label.setVisible(not axes_available)
        for action, selector in self._axis_selectors.items():
            selector.blockSignals(True)
            selector.clear()
            for axis in controller.available_axes:
                selector.addItem(JOYSTICK_AXIS_LABELS[axis], axis)
            index = selector.findData(controller.axis_mapping.get(action))
            if index >= 0:
                selector.setCurrentIndex(index)
            selector.setEnabled(axes_available)
            selector.blockSignals(False)
            if action == "turn":
                secondary_selector = self._turn_secondary_selector
                if secondary_selector is not None:
                    secondary_selector.blockSignals(True)
                    secondary_selector.clear()
                    secondary_selector.addItem("", None)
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
            self._axis_inverters[action].setEnabled(axes_available)
            self._axis_inverters[action].blockSignals(True)
            self._axis_inverters[action].setChecked(action in controller.inverted_axes)
            self._axis_inverters[action].blockSignals(False)
        self._apply_joystick_preview(controller)

    @pyqtSlot(str, object)
    def update_joystick_preview(self, controller_id: str, axes: dict):
        self._preview_controller_id = controller_id or None
        self._preview_axes = {
            axis: float(value)
            for axis, value in axes.items()
            if axis in JOYSTICK_AXIS_LABELS
        }
        controller = self.controller_manager.get_controller(
            self._selected_controller_id
        )
        if not isinstance(controller, JoystickController):
            return
        if (
            self._preview_controller_id is None
            or controller.id != self._preview_controller_id
        ):
            self.preview_joystick.reset()
            if self._preview_controller_id:
                self.preview_status_label.setText(
                    f"Entrada activa: {controller.name}. "
                    "Selecciona ese controlador para probar su asignación."
                )
            return
        self._apply_joystick_preview(controller)

    @pyqtSlot(str)
    def set_joystick_preview_status(self, message: str):
        self.preview_status_label.setText(message)
        if not message.startswith("Joystick conectado:"):
            self.preview_joystick.reset()
            self.preview_buttons_label.setText("Botones pulsados: ninguno")
            self.preview_speed_slider.set_input_value(0.0)

    @pyqtSlot(str, str, str)
    def update_joystick_status(self, controller_id: str, message: str, state: str):
        if controller_id != self._preview_controller_id:
            return
        if state == "connected":
            self.set_joystick_preview_status(f"Joystick conectado: {message}")
        else:
            self.set_joystick_preview_status(f"Joystick: {message}")

    @pyqtSlot(str, object)
    def update_joystick_buttons(self, controller_id: str, buttons):
        if controller_id != self._preview_controller_id:
            return
        pressed = ", ".join(str(button + 1) for button in buttons)
        self.preview_buttons_label.setText(f"Botones pulsados: {pressed or 'ninguno'}")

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

    def _start_scan(self):
        self.refresh_button.setEnabled(False)
        QTimer.singleShot(0, self.controller_manager.scan)

    def _on_scan_started(self):
        self.refresh_button.setEnabled(False)
        self.status_label.setStyleSheet("")
        self.status_label.setText("Buscando controladores...")

    def _show_scan_error(self, message: str):
        self.refresh_button.setEnabled(True)
        self._next_scan_at = self.controller_manager.next_scan_at
        self.status_label.setStyleSheet("color: #f44336;")
        self.status_label.setText(f"Error al detectar controladores: {message}")
        self._update_scan_countdown()

    def _show_scan_result(self, count: int):
        self.refresh_button.setEnabled(True)
        self._next_scan_at = self.controller_manager.next_scan_at
        if self.controller_manager.configuration_error:
            self._show_configuration_error(self.controller_manager.configuration_error)
            self._update_scan_countdown()
            return
        self.status_label.setStyleSheet("")
        status = f"{count} controlador(es) conectado(s)."
        if self.controller_manager.automatic_scan_enabled:
            status += (
                f" Detección automática cada " f"{self.interval_spinbox.value()} s."
            )
        else:
            status += " Escaneo periódico desactivado."
        self.status_label.setText(status)
        self._update_scan_countdown()

    def _show_configuration_error(self, message: str):
        self.status_label.setStyleSheet("color: #f44336;")
        self.status_label.setText(
            f"No se pudo cargar o guardar la configuración: {message}"
        )

    def _update_scan_interval(self, seconds: int):
        self.controller_manager.set_scan_interval(seconds * 1000)
        self._next_scan_at = self.controller_manager.next_scan_at
        self.status_label.setStyleSheet("")
        if self.controller_manager.automatic_scan_enabled:
            self.status_label.setText(f"Detección automática cada {seconds} s.")
        else:
            self.status_label.setText("Escaneo periódico desactivado.")
        self._update_scan_countdown()

    def _on_scan_interval_changed(self, interval_ms: int):
        seconds = max(1, interval_ms // 1000)
        self.interval_spinbox.blockSignals(True)
        self.interval_spinbox.setValue(seconds)
        self.interval_spinbox.blockSignals(False)
        self._next_scan_at = self.controller_manager.next_scan_at
        self._update_scan_countdown()

    def _on_automatic_scan_changed(self, enabled: bool):
        self.auto_scan_checkbox.blockSignals(True)
        self.auto_scan_checkbox.setChecked(enabled)
        self.auto_scan_checkbox.blockSignals(False)
        self._next_scan_at = self.controller_manager.next_scan_at
        if not enabled:
            self.status_label.setStyleSheet("")
            self.status_label.setText("Escaneo periódico desactivado.")
        self._update_scan_countdown()

    def _update_scan_countdown(self):
        self._next_scan_at = self.controller_manager.next_scan_at
        if self._next_scan_at is None:
            self.scan_countdown_label.setText("Escaneo automático: desactivado")
            return
        remaining = max(0, math.ceil(self._next_scan_at - time.monotonic()))
        self.scan_countdown_label.setText(f"Próximo escaneo: {remaining} s")
