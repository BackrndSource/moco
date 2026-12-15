"""Offline CRL-200S installer and rollback workflow."""

from PyQt5.QtWidgets import (
    QCheckBox,
    QFormLayout,
    QGridLayout,
    QGroupBox,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QMessageBox,
    QPlainTextEdit,
    QPushButton,
    QSpinBox,
    QVBoxLayout,
)
from PyQt5.QtCore import QTimer, Qt
from datetime import datetime

from ui.tabs.base import BaseTab
from ui.tabs.robot_install.worker import RobotInstallWorker, UsbPresenceWorker
from ui.theme import set_button_variant, set_status_state
from ui.theme.palette import PALETTE
from ui.widgets.common.action_progress import ActionProgressBar
from ui.widgets.cards.wifi_network_cards import WifiNetworkCardList, WifiNetworkItem


class RobotInstallTab(BaseTab):
    """Install or revert the local musl bundle through direct USB ADB."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self._worker = None
        self._usb_worker = None
        self._report = None
        self._component_state = {}
        self._set_wifi_networks([])
        self._adb_server_state = {"running": False, "adb_available": False}
        self._active_action = None
        self._active_component = ""
        self._component_action_changed = False
        self._pending_hash_retry = None
        self._blocked_by_adb_server = False
        self._usb_connection_seen = False

        connection_group = QGroupBox("Conexión USB")
        connection_form = QFormLayout(connection_group)
        self.connection_steps = QLabel(
            "Robot apagado, batería desconectada y USB fuera. Pulsa Obtener root; "
            "conecta el USB cuando la app indique que está esperando."
        )
        self.connection_steps.setWordWrap(True)
        connection_form.addRow(self.connection_steps)

        self.kill_server_button = QPushButton("Detener servidor ADB local")
        self.kill_server_button.setToolTip(
            "Detiene el servidor ADB local y desconecta temporalmente todos los dispositivos ADB del equipo."
        )
        self.kill_server_button.clicked.connect(self._kill_adb_server)
        self.kill_server_button.setEnabled(False)
        self.inspect_button = QPushButton("Obtener acceso ADB root")
        set_button_variant(self.inspect_button, "primary")
        self.inspect_button.clicked.connect(self._inspect)
        connection_buttons = QHBoxLayout()
        connection_buttons.addWidget(self.kill_server_button)
        connection_buttons.addWidget(self.inspect_button)
        connection_form.addRow(connection_buttons)
        self.force_root_checkbox = QCheckBox("Forzar acceso root temporal")
        self.force_root_checkbox.setToolTip(
            "Instala adb_shell y elimina S90robotManager para forzar el shell root. "
            "Déjala desmarcada si el firmware ya trae un shell root permanente."
        )
        connection_form.addRow(self.force_root_checkbox)

        self.content_layout.addWidget(connection_group)

        robot_info_group = QGroupBox("Información del robot")
        robot_info_form = QFormLayout(robot_info_group)
        self.robot_info_values = {}
        for key, title in (
            ("model", "Modelo"),
            ("firmware", "Firmware"),
            ("architecture", "Arquitectura"),
            ("root", "ADB root"),
            ("robot_manager", "robotManager"),
            ("gd32", "GD32 (/dev/ttyS3)"),
            ("lidar", "Lidar (/dev/ttyS1)"),
            ("auxctrl", "AuxCtrl/AuxCtrl.bak"),
            ("compatibility", "Compatibilidad"),
        ):
            value = QLabel("—")
            value.setWordWrap(True)
            self.robot_info_values[key] = value
            robot_info_form.addRow(f"{title}:", value)

        self.override_checkbox = QCheckBox(
            "Autorizo continuar pese a los bloqueos de compatibilidad"
        )
        self.override_checkbox.setToolTip(
            "Permite omitir bloqueos de modelo o hardware tras revisar la evidencia. "
            "ADB root sigue siendo necesario para modificar el robot."
        )
        self.override_checkbox.hide()
        self.override_checkbox.toggled.connect(self._refresh_actions)

        component_group = QGroupBox("Instalación por componentes")
        component_layout = QVBoxLayout(component_group)
        component_rows = QGridLayout()
        component_rows.setHorizontalSpacing(12)
        component_rows.setVerticalSpacing(10)
        component_rows.setColumnStretch(0, 2)
        component_rows.setColumnStretch(1, 2)
        component_rows.setColumnStretch(2, 1)
        component_rows.setColumnStretch(3, 1)
        self.component_status_labels = {}
        self.component_install_buttons = {}
        self.component_remove_buttons = {}
        for component, title in (
            ("sangam-discovery", "Sangam discovery"),
            ("sangam-io", "SangamIO"),
        ):
            row_index = component_rows.rowCount()
            component_rows.addWidget(QLabel(title), row_index, 0)
            state_label = QLabel("Sin comprobar")
            self.component_status_labels[component] = state_label
            component_rows.addWidget(state_label, row_index, 1)
            install_button = QPushButton("Instalar")
            set_button_variant(install_button, "primary")
            install_button.clicked.connect(
                lambda _checked=False, key=component: self._component_action(key, True)
            )
            self.component_install_buttons[component] = install_button
            component_rows.addWidget(install_button, row_index, 2)
            uninstall_button = QPushButton("Desinstalar")
            set_button_variant(uninstall_button, "danger")
            uninstall_button.clicked.connect(
                lambda _checked=False, key=component: self._component_action(key, False)
            )
            self.component_remove_buttons[component] = uninstall_button
            component_rows.addWidget(uninstall_button, row_index, 3)

        manager_row = component_rows.rowCount()
        component_rows.addWidget(QLabel("robotManager"), manager_row, 0)
        self.robot_manager_status_label = QLabel("Sin comprobar")
        self.robot_manager_status_label.setAlignment(Qt.AlignLeft | Qt.AlignVCenter)
        component_rows.addWidget(self.robot_manager_status_label, manager_row, 1)
        self.robot_manager_enable_button = QPushButton("Activar")
        set_button_variant(self.robot_manager_enable_button, "primary")
        self.robot_manager_enable_button.clicked.connect(
            lambda: self._robot_manager_action(True)
        )
        component_rows.addWidget(self.robot_manager_enable_button, manager_row, 2)
        self.robot_manager_disable_button = QPushButton("Desactivar")
        set_button_variant(self.robot_manager_disable_button, "danger")
        self.robot_manager_disable_button.clicked.connect(
            lambda: self._robot_manager_action(False)
        )
        component_rows.addWidget(self.robot_manager_disable_button, manager_row, 3)

        self.override_checkbox.setStyleSheet(
            f"color: {PALETTE['warning']}; font-weight: bold;"
        )
        checkbox_row = component_rows.rowCount()
        component_rows.addWidget(self.override_checkbox, checkbox_row, 0, 1, 4)
        component_rows.setRowStretch(checkbox_row + 1, 1)
        component_layout.addLayout(component_rows)

        main_sections = QHBoxLayout()
        main_sections.addWidget(robot_info_group, 2)
        main_sections.addWidget(component_group, 3)
        self.content_layout.addLayout(main_sections)

        self._wifi_network_rows = []
        wifi_sections = QHBoxLayout()
        wifi_sections.setSpacing(18)
        wifi_list_group = QGroupBox("Redes Wi-Fi del robot")
        wifi_list_layout = QVBoxLayout(wifi_list_group)
        self.wifi_cards = WifiNetworkCardList()
        self.wifi_cards.remove_requested.connect(self._wifi_remove)
        wifi_list_layout.addWidget(self.wifi_cards)
        wifi_sections.addWidget(wifi_list_group, 3)

        wifi_add_group = QGroupBox("Agregar red Wi-Fi")
        wifi_form_layout = QVBoxLayout(wifi_add_group)
        wifi_form = QFormLayout()
        self.wifi_ssid_input = QLineEdit()
        self.wifi_ssid_input.setMaxLength(32)
        wifi_form.addRow("ESSID:", self.wifi_ssid_input)
        self.wifi_password_input = QLineEdit()
        self.wifi_password_input.setEchoMode(QLineEdit.Password)
        wifi_form.addRow("Contraseña:", self.wifi_password_input)
        self.wifi_priority_input = QSpinBox()
        self.wifi_priority_input.setRange(-999, 999)
        wifi_form.addRow("Prioridad:", self.wifi_priority_input)
        wifi_form_layout.addLayout(wifi_form)
        self.wifi_add_button = QPushButton("Agregar red")
        self.wifi_add_button.clicked.connect(self._wifi_add)
        wifi_form_layout.addWidget(self.wifi_add_button)
        wifi_form_layout.addStretch(1)
        wifi_sections.addWidget(wifi_add_group, 2)
        self.content_layout.addLayout(wifi_sections)

        activity_group = QGroupBox("Actividad de instalación")
        activity_layout = QVBoxLayout(activity_group)
        self.action_progress = ActionProgressBar()
        activity_layout.addWidget(self.action_progress)
        self.cancel_button = QPushButton("Cancelar espera USB")
        self.cancel_button.clicked.connect(self._cancel_worker)
        self.cancel_button.setEnabled(False)
        activity_layout.addWidget(self.cancel_button)
        self.operation_log = QPlainTextEdit()
        self.operation_log.setReadOnly(True)
        self.operation_log.setMinimumHeight(105)
        self.operation_log.setPlaceholderText("El registro de acciones aparecerá aquí.")
        activity_layout.addWidget(self.operation_log)
        activity_layout.setStretchFactor(self.operation_log, 1)
        self.content_layout.addWidget(activity_group, 1)

        self.status_label.setText("Esperando conexión con el robot.")
        self._refresh_actions()
        self._start_worker("adb_server_status")
        self._usb_poll_timer = QTimer(self)
        self._usb_poll_timer.setInterval(1200)
        self._usb_poll_timer.timeout.connect(self._poll_usb_connection)
        self._usb_poll_timer.start()

    @property
    def has_active_operation(self) -> bool:
        return self._worker is not None and self._worker.isRunning()

    def _inspect(self):
        self._start_worker(
            "obtain_root",
            allow_incompatible=self.override_checkbox.isChecked(),
            force_root_access=self.force_root_checkbox.isChecked(),
        )

    def _kill_adb_server(self):
        state = self._adb_server_state
        if state.get("running") and state.get("adb_available"):
            self._start_worker("kill_adb_server")

    def _poll_usb_connection(self):
        if self.has_active_operation or (
            self._usb_worker is not None and self._usb_worker.isRunning()
        ):
            return
        worker = UsbPresenceWorker(self)
        worker.detected.connect(self._handle_usb_presence)
        worker.finished.connect(lambda: self._usb_presence_finished(worker))
        self._usb_worker = worker
        worker.start()

    def _usb_presence_finished(self, worker):
        worker.deleteLater()
        if self._usb_worker is worker:
            self._usb_worker = None

    def _handle_usb_presence(self, result):
        if result is None:
            return
        connected = bool(result)
        if connected:
            was_connected = self._usb_connection_seen
            self._usb_connection_seen = True
            if not was_connected and self._report is None:
                self.status_label.setText(
                    "Dispositivo ADB USB detectado. Pulsa Obtener acceso ADB root."
                )
                set_status_state(self.status_label, "warning")
            return
        if not self._usb_connection_seen:
            return
        self._usb_connection_seen = False
        self._report = None
        self._component_state = {}
        for value in self.robot_info_values.values():
            value.setText("—")
        self._set_wifi_networks([])
        self.override_checkbox.setChecked(False)
        self.override_checkbox.hide()
        for label in self.component_status_labels.values():
            label.setText("Sin comprobar")
        self.robot_manager_status_label.setText("Sin comprobar")
        self.operation_log.clear()
        self._log_action("USB desconectado; estado del robot limpiado.")
        self.status_label.setText(
            "Robot desconectado. Conecta el USB para empezar de nuevo."
        )
        set_status_state(self.status_label, "warning")
        self._refresh_actions()

    def _robot_manager_action(self, enabled: bool):
        self._start_worker(
            "robot_manager_enable" if enabled else "robot_manager_disable"
        )

    def _wifi_add(self):
        ssid = self.wifi_ssid_input.text().strip()
        password = self.wifi_password_input.text()
        if not ssid or not password:
            QMessageBox.warning(self, "Red Wi-Fi", "Indica el ESSID y la contraseña.")
            return
        self._start_worker(
            "wifi_add",
            wifi_network={
                "ssid": ssid,
                "password": password,
                "priority": self.wifi_priority_input.value(),
            },
        )

    def _wifi_remove(self, row: int):
        if row < 0 or row >= len(self._wifi_network_rows):
            return
        answer = QMessageBox.question(
            self,
            "Eliminar red Wi-Fi",
            f"¿Quieres eliminar la red {self._wifi_network_rows[row]['ssid']}?",
            QMessageBox.Yes | QMessageBox.No,
            QMessageBox.No,
        )
        if answer == QMessageBox.Yes:
            self._start_worker("wifi_remove", wifi_index=row)

    def _set_wifi_networks(self, networks):
        self._wifi_network_rows = list(networks)
        if not hasattr(self, "wifi_cards"):
            return
        self.wifi_cards.set_items([
            WifiNetworkItem(i, str(network["ssid"]), int(network["priority"]))
            for i, network in enumerate(self._wifi_network_rows)
        ])

    def _component_action(self, component: str, install: bool):
        if self._report is None or not self._report.is_root:
            QMessageBox.warning(
                self,
                "ADB root requerido",
                "Comprueba el robot y prepara una sesión ADB root antes de modificar componentes.",
            )
            return
        if not self._compatibility_accepted():
            QMessageBox.warning(
                self,
                "Aceptar bloqueos de compatibilidad",
                "Revisa la evidencia y marca la casilla de aceptación para continuar.",
            )
            return
        verb = "instalar" if install else "desinstalar"
        answer = QMessageBox.question(
            self,
            f"{verb.capitalize()} {component}",
            f"¿Quieres {verb} {component} en el robot?",
            QMessageBox.Yes | QMessageBox.No,
            QMessageBox.No,
        )
        if answer == QMessageBox.Yes:
            self._start_worker(
                "install_component" if install else "uninstall_component",
                allow_incompatible=self.override_checkbox.isChecked(),
                component=component,
            )

    def _start_worker(
        self,
        action: str,
        allow_incompatible: bool = False,
        allow_hash_mismatch: bool = False,
        component: str = "",
        wifi_network: dict | None = None,
        wifi_index: int = -1,
        force_root_access: bool = False,
    ):
        if self.has_active_operation:
            return
        self._active_action = action
        self._active_component = component
        self._active_force_root_access = force_root_access
        if action != "adb_server_status":
            self._set_busy(True)
        worker = RobotInstallWorker(
            action,
            allow_incompatible=allow_incompatible,
            allow_hash_mismatch=allow_hash_mismatch,
            component=component,
            wifi_network=wifi_network,
            wifi_index=wifi_index,
            force_root_access=force_root_access,
            parent=self,
        )
        worker.progress.connect(self._show_progress)
        worker.result_ready.connect(self._handle_result)
        worker.failed.connect(self._handle_error)
        worker.finished.connect(self._worker_finished)
        self._worker = worker
        worker.start()

    def _show_progress(self, message: str):
        self.action_progress.set_action(message)
        self._log_action(message)
        self.status_label.setText(message)

    def _log_action(self, message: str):
        timestamp = datetime.now().strftime("%H:%M:%S")
        self.operation_log.appendPlainText(f"{timestamp}  {message}")
        self.operation_log.ensureCursorVisible()

    def _handle_result(self, action: str, result):
        if isinstance(result, dict) and result.get("blocked_by_adb_server"):
            self._log_action("Operación bloqueada: hay un servidor ADB activo.")
            state = result.get("adb_state", {})
            devices = state.get("devices", [])
            self._adb_server_state = state
            if devices:
                device_summary = ", ".join(
                    f"{item.get('serial', '?')} ({item.get('state', '?')})"
                    for item in devices
                )
                self._log_action(f"Servidor ADB local activo: {device_summary}")
            else:
                self._log_action(
                    "Servidor ADB local activo; no hay dispositivos enumerados."
                )
            device_list = (
                "\n".join(
                    f"• {device.get('serial', 'desconocido')} ({device.get('state', 'estado desconocido')})"
                    for device in devices
                )
                or "Servidor activo (sin dispositivos enumerados)"
            )
            self._blocked_by_adb_server = True
            self._report = None
            self._component_state = {}
            self.robot_info_values["compatibility"].setText(
                "Bloqueado: servidor ADB activo"
            )
            self.status_label.setText("Accion bloqueada: detén el servidor ADB activo.")
            self._log_action(
                "Detén el servidor ADB y desconecta todos los dispositivos ADB antes de continuar."
            )
            self._log_action(device_list)
            return
        if action == "obtain_root":
            self._blocked_by_adb_server = False
            self._usb_connection_seen = True
            same_compatibility = bool(
                self._report
                and self._report.model_id == result.model_id
                and self._report.blockers == result.blockers
            )
            if not same_compatibility:
                self.override_checkbox.setChecked(False)
            self._report = result
            self._render_report(result)
            self.status_label.setText(
                "Modelo compatible; ADB root disponible."
                if result.compatible and result.is_root
                else "Comprobación completada; revisa los requisitos pendientes."
            )
            set_status_state(
                self.status_label,
                "success" if result.compatible and result.is_root else "warning",
            )
        elif action in {"robot_manager_enable", "robot_manager_disable"}:
            self._log_action(result)
            self.status_label.setText(result)
            set_status_state(self.status_label, "success")
        elif action == "status":
            self._usb_connection_seen = True
            self._component_state = result["components"]
            self._render_component_state()
            self._report = result["report"]
            self._render_report(self._report)
            self._set_wifi_networks(result.get("wifi_networks", []))
            self.status_label.setText("Estado de los componentes actualizado.")
            set_status_state(self.status_label, "neutral")
        elif action == "adb_server_status":
            self._adb_server_state = result
            devices = result.get("devices", [])
            self._blocked_by_adb_server = bool(result.get("running"))
            if result.get("running"):
                device_summary = ", ".join(
                    f"{item.get('serial', '?')} ({item.get('state', '?')})"
                    for item in devices
                )
                self._log_action(
                    "Servidor ADB local activo"
                    + (f": {device_summary}" if device_summary else ".")
                )
                self._log_action(
                    "Detén el servidor ADB y desconecta todos los dispositivos ADB antes de continuar."
                )
            if devices:
                self.status_label.setText(
                    "Desconecta todos los dispositivos ADB y pulsa «Detener servidor ADB local» antes de continuar."
                )
                set_status_state(self.status_label, "warning")
            elif result.get("running") and result.get("adb_available"):
                self.status_label.setText(
                    "Servidor ADB activo. Detenlo antes de usar las acciones del robot."
                )
                set_status_state(self.status_label, "warning")
            elif result.get("running"):
                self.status_label.setText(
                    "Servidor ADB activo. Cierralo antes de usar las acciones del robot."
                )
                set_status_state(self.status_label, "warning")
            else:
                self.status_label.setText(
                    "Servidor ADB detenido. Ya puedes obtener acceso root."
                )
                set_status_state(self.status_label, "success")
            self._refresh_actions()
        elif action in {"install_component", "uninstall_component"}:
            self._component_action_changed = result.get("changed", True)
            if not self._component_action_changed:
                self._component_state = result.get("component_status", {})
                self._render_component_state()
            message = result.get("action_result", "")
            self._log_action(message)
            self.status_label.setText(message)
            set_status_state(self.status_label, "success")
        elif action in {"wifi_add", "wifi_remove", "wifi_status"}:
            self._set_wifi_networks(result)
            self.wifi_password_input.clear()
            message = {
                "wifi_add": "Red Wi-Fi agregada.",
                "wifi_remove": "Red Wi-Fi eliminada.",
                "wifi_status": "Redes Wi-Fi actualizadas.",
            }[action]
            self._log_action(message)
            self.status_label.setText(message)
            set_status_state(self.status_label, "success")
        elif action == "kill_adb_server":
            self._log_action(result)
            self.status_label.setText(result)
            set_status_state(self.status_label, "warning")

    def _handle_error(self, message: str):
        if (
            message.startswith("SHA256_MISMATCH:")
            and self._active_action == "install_component"
        ):
            answer = QMessageBox.warning(
                self,
                "SHA-256 no coincidente",
                message.partition(": ")[2] + "\n\n¿Quieres instalar de todos modos?",
                QMessageBox.Yes | QMessageBox.No,
                QMessageBox.No,
            )
            if answer == QMessageBox.Yes:
                component = self._active_component
                if not component:
                    self._log_action(
                        "No se pudo reintentar: falta identificar el componente."
                    )
                    return
                self._pending_hash_retry = (
                    component,
                    self.override_checkbox.isChecked(),
                )
                return
            self._log_action("Instalación cancelada por SHA-256 no coincidente.")
            self.status_label.setText("Instalación cancelada: SHA-256 no coincidente.")
            set_status_state(self.status_label, "warning")
            return
        self._log_action(f"Error: {message}")
        self.status_label.setText("La operación no se completó; revisa el detalle.")
        set_status_state(self.status_label, "error")
        QMessageBox.critical(self, "Error de instalación", message)

    def _worker_finished(self):
        completed_action = self._active_action
        self._component_action_changed = False
        if self._worker is not None:
            self._worker.deleteLater()
            self._worker = None
        self._set_busy(False)
        self._active_action = None
        self._active_force_root_access = False
        self._refresh_actions()
        if self._pending_hash_retry is not None:
            component, allow_incompatible = self._pending_hash_retry
            self._pending_hash_retry = None
            self._start_worker(
                "install_component",
                allow_incompatible=allow_incompatible,
                allow_hash_mismatch=True,
                component=component,
            )
            return
        if completed_action in {"install_component", "uninstall_component"}:
            # Always re-read both component and robot state, including after a
            # no-op or a failed operation, so the UI never keeps stale results.
            self._start_worker("status")
        elif (
            completed_action in {"robot_manager_enable", "robot_manager_disable"}
            or (
                completed_action == "obtain_root"
                and self._report
                and self._report.is_root
            )
        ) and not self._blocked_by_adb_server:
            self._start_worker("status")
        elif completed_action == "kill_adb_server":
            self._start_worker("adb_server_status")

    def _set_busy(self, busy: bool):
        action_names = {
            "obtain_root": "Obteniendo acceso ADB root",
            "status": "Actualizando estado de componentes",
            "install_component": "Instalando componente",
            "uninstall_component": "Desinstalando componente",
            "wifi_add": "Agregando red Wi-Fi",
            "wifi_remove": "Eliminando red Wi-Fi",
            "wifi_status": "Consultando redes Wi-Fi",
            "robot_manager_enable": "Activando robotManager",
            "robot_manager_disable": "Desactivando robotManager",
            "kill_adb_server": "Deteniendo servidor ADB",
            "adb_server_status": "Consultando servidor ADB",
        }
        action_name = action_names.get(self._active_action, "Procesando")
        quiet_action = self._active_action == "adb_server_status"
        self.action_progress.set_busy(
            busy and not quiet_action,
            action_name if busy and not quiet_action else "",
        )
        if busy and not quiet_action:
            self._log_action(f"{action_name}…")
        self.inspect_button.setEnabled(
            not busy and not self._adb_server_state.get("running", False)
        )
        self.kill_server_button.setEnabled(
            not busy
            and self._adb_server_state.get("running", False)
            and self._adb_server_state.get("adb_available", False)
        )
        self.override_checkbox.setEnabled(
            not busy and not self._adb_server_state.get("running", False)
        )
        self.cancel_button.setEnabled(busy and self._active_action == "obtain_root")
        self._refresh_actions()

    def _cancel_worker(self):
        if self._worker is not None and self._worker.isRunning():
            self._worker.cancel()
            self.action_progress.set_action("Cancelando espera USB…")
            self._log_action("Cancelando espera USB…")

    def _render_report(self, report):
        present = lambda value: "Sí" if value else "No"
        compatibility = (
            "Compatible"
            if report.compatible
            else f"Revisar ({len(report.blockers)} bloqueos)"
        )
        self.robot_info_values["model"].setText(
            f"{report.model_name} ({report.model_id or 'ID no detectado'})"
        )
        self.robot_info_values["firmware"].setText(report.firmware)
        self.robot_info_values["architecture"].setText(report.architecture)
        self.robot_info_values["root"].setText(present(report.is_root))
        if report.model_id == "viomi.vacuum.v8":
            auxctrl_status = "No procede"
        else:
            auxctrl_status = (
                f"{present(report.auxctrl_present)}/"
                f"{present(report.auxctrl_backup_present)}"
            )
        self.robot_info_values["auxctrl"].setText(auxctrl_status)
        self.robot_info_values["robot_manager"].setText(
            present(report.robot_manager_present)
        )
        self.robot_info_values["gd32"].setText(present(report.gd32_present))
        self.robot_info_values["lidar"].setText(present(report.lidar_present))
        self.robot_info_values["compatibility"].setText(compatibility)
        notices = [*report.blockers, *report.warnings]
        self._log_action("Bloqueos y avisos:")
        if notices:
            for notice in notices:
                self._log_action(f"• {notice}")
        else:
            self._log_action("Sin bloqueos ni avisos.")
        self.override_checkbox.setVisible(bool(report.blockers))
        self._refresh_actions()

    def _refresh_actions(self):
        busy = self.has_active_operation
        compatible = self._compatibility_accepted()
        is_root = bool(self._report and self._report.is_root)
        no_adb_devices = not self._blocked_by_adb_server
        for component, button in self.component_install_buttons.items():
            state = self._component_state.get(component, {})
            button.setEnabled(
                not busy
                and no_adb_devices
                and compatible
                and is_root
                and (
                    not state.get("installed", False)
                    or not state.get("complete", False)
                )
            )
        for component, button in self.component_remove_buttons.items():
            state = self._component_state.get(component, {})
            button.setEnabled(
                not busy
                and no_adb_devices
                and compatible
                and is_root
                and state.get("installed", False)
            )
        self.robot_manager_enable_button.setEnabled(
            not busy
            and no_adb_devices
            and compatible
            and is_root
            and not self._component_state.get("robotManager", {}).get("enabled", False)
        )
        self.robot_manager_disable_button.setEnabled(
            not busy
            and no_adb_devices
            and compatible
            and is_root
            and self._component_state.get("robotManager", {}).get("enabled", False)
        )
        wifi_enabled = not busy and no_adb_devices and compatible and is_root
        self.wifi_ssid_input.setEnabled(wifi_enabled)
        self.wifi_password_input.setEnabled(wifi_enabled)
        self.wifi_priority_input.setEnabled(wifi_enabled)
        self.wifi_add_button.setEnabled(wifi_enabled)

    def _render_component_state(self):
        for component, label in self.component_status_labels.items():
            state = self._component_state.get(component, {})
            installed = state.get("installed", False)
            enabled = state.get("enabled", False)
            complete = state.get("complete", installed)
            label.setText(
                "Instalado y habilitado"
                if installed and complete and enabled
                else (
                    "Instalación parcial"
                    if installed and not complete
                    else "Instalado, falta habilitar" if installed else "No instalado"
                )
            )
        manager = self._component_state.get("robotManager", {})
        self.robot_manager_status_label.setText(
            "Habilitado" if manager.get("enabled") else "Deshabilitado"
        )
        self._refresh_actions()

    def _compatibility_accepted(self) -> bool:
        if self._report is None:
            return False
        return self._report.compatible or (
            bool(self._report.blockers) and self.override_checkbox.isChecked()
        )
