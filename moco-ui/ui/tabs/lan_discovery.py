"""User interface for discovering SangamIO-compatible robots on the LAN."""

import ipaddress
import math
import time
from typing import List, Tuple

from PyQt5.QtCore import QTimer, pyqtSignal
from PyQt5.QtWidgets import (
    QCheckBox,
    QGroupBox,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QMessageBox,
    QPushButton,
    QSpinBox,
    QVBoxLayout,
)

from core.network.discovery.lan_scanner import (
    LanDiscoveryWorker,
    detect_local_network,
)
from core.robots.manager import RobotManager
from core.robots.models import Robot
from core.settings.model import DEFAULT_SETTINGS
from ui.widgets.cards.lan_device_cards import LanDeviceCardList, LanDeviceItem
from ui.tabs.base import BaseTab
from ui.theme.metrics import SPACE_MD


class LanDiscoveryTab(BaseTab):
    """Scan the current private subnet and select a robot for the Test tab."""

    device_selected = pyqtSignal(str)
    robots_tab_requested = pyqtSignal()

    def __init__(
        self, robot_manager: RobotManager | None = None, parent=None,
        settings_manager=None,
    ):
        super().__init__(parent)
        self.port = (
            settings_manager.get("sangamio_port")
            if settings_manager else DEFAULT_SETTINGS.sangamio_port
        )
        self.robot_manager = robot_manager
        self.settings_manager = settings_manager
        self._external_excluded_ips: set[str] = set()
        self._devices: dict[str, LanDeviceItem] = {}
        self.local_ip = ""
        self.discovery_thread = None
        self.scan_in_progress = False
        self.next_scan_at = None
        self.auto_scan_timer = QTimer(self)
        self.auto_scan_timer.timeout.connect(self._start_automatic_scan)
        self.countdown_timer = QTimer(self)
        self.countdown_timer.timeout.connect(self._update_scan_countdown)

        content_layout = self.content_layout

        # title = QLabel("Descubrimiento de robots")
        # layout.addWidget(title)

        # description = QLabel(
        #     f"Busca dispositivos de la red local con el puerto TCP {self.port}, "
        #     "usado por SangamIO."
        # )
        # description.setWordWrap(True)
        # layout.addWidget(description)

        settings_group = QGroupBox("Escaneo de red")
        settings_layout = QVBoxLayout(settings_group)
        settings_layout.setSpacing(SPACE_MD)
        self.network_info_label = QLabel("Detectando IP local y red...")
        self.network_info_label.setProperty("visualRole", "networkInfo")

        controls_layout = QHBoxLayout()
        controls_layout.addWidget(QLabel("Red IPv4:"))
        self.network_input = QLineEdit()
        self.network_input.setPlaceholderText("Detectar automáticamente")
        self.network_input.setReadOnly(True)
        controls_layout.addWidget(self.network_input, 1)
        self.scan_button = QPushButton("Escanear red")
        self.scan_button.clicked.connect(self._start_scan)
        controls_layout.addWidget(self.scan_button)
        self.auto_scan_checkbox = QCheckBox("Auto:")
        self.auto_scan_checkbox.toggled.connect(self._set_automatic_scan)
        controls_layout.addWidget(self.auto_scan_checkbox)
        # controls_layout.addWidget(QLabel("Intervalo:"))
        self.interval_spinbox = QSpinBox()
        self.interval_spinbox.setRange(1, 3600)
        self.interval_spinbox.setValue(
            settings_manager.get("lan_auto_scan_interval") if settings_manager else DEFAULT_SETTINGS.lan_auto_scan_interval
        )
        self.interval_spinbox.setSuffix(" s")
        self.interval_spinbox.setToolTip("Intervalo entre 1 y 3600 segundos")
        self.interval_spinbox.valueChanged.connect(self._update_scan_interval)
        self.interval_spinbox.valueChanged.connect(
            lambda value: settings_manager.set("lan_auto_scan_interval", value)
            if settings_manager else None
        )
        if settings_manager is not None:
            settings_manager.setting_changed.connect(self._apply_app_setting)
        controls_layout.addWidget(self.interval_spinbox)
        settings_layout.addLayout(controls_layout)
        content_layout.addWidget(settings_group)

        results_group = QGroupBox("Dispositivos encontrados")
        results_layout = QVBoxLayout(results_group)
        results_layout.setSpacing(SPACE_MD)
        self.status_label.setText("Preparando detección de red...")

        self.results_cards = LanDeviceCardList(self.port)
        self.results_cards.selection_changed.connect(self._update_selection_state)
        self.results_cards.device_activated.connect(self._on_card_activated)
        results_layout.addWidget(self.results_cards, 1)

        footer = QHBoxLayout()
        self.clear_button = QPushButton("Limpiar lista")
        self.clear_button.clicked.connect(self._clear_results)
        footer.addWidget(self.clear_button)
        footer.addStretch()
        self.use_button = QPushButton("Test")
        self.use_button.setEnabled(False)
        self.use_button.clicked.connect(self._select_robot)
        footer.addWidget(self.use_button)
        self.add_to_manager_button = QPushButton("Añadir al manager")
        self.add_to_manager_button.setEnabled(False)
        self.add_to_manager_button.clicked.connect(self._add_selected_to_manager)
        footer.addWidget(self.add_to_manager_button)
        results_layout.addLayout(footer)
        content_layout.addWidget(results_group, 1)
        status_layout = self.status_bar.content_layout
        self.scan_countdown_label = QLabel("Próximo escaneo: desactivado")
        status_layout.insertWidget(0, self.network_info_label)
        status_layout.insertWidget(1, self.scan_countdown_label)

    def _set_automatic_scan(self, enabled: bool):
        if enabled:
            self.resume_automatic_scan()
        else:
            self.pause_automatic_scan()

    def set_external_excluded_ips(self, ips):
        """Exclude IPs with temporary sessions owned by another tab."""
        self._external_excluded_ips = {
            str(ipaddress.IPv4Address(ip)) for ip in ips if ip
        }

    def pause_automatic_scan(self):
        self.auto_scan_timer.stop()
        self.countdown_timer.stop()
        self.next_scan_at = None
        if self.discovery_thread is not None and self.scan_in_progress:
            self.discovery_thread.requestInterruption()
        self._update_scan_countdown()

    def resume_automatic_scan(self):
        if not self.auto_scan_checkbox.isChecked():
            return
        self._schedule_next_automatic_scan()
        self._start_scan(show_dialog=False)

    def _start_automatic_scan(self):
        if not self.auto_scan_checkbox.isChecked():
            return
        self._schedule_next_automatic_scan()
        self._start_scan(show_dialog=False)

    def _update_scan_interval(self, _value: int):
        if self.auto_scan_checkbox.isChecked():
            self._schedule_next_automatic_scan()

    def _apply_app_setting(self, key, value):
        if key != "lan_auto_scan_interval" or self.interval_spinbox.value() == value:
            return
        self.interval_spinbox.blockSignals(True)
        self.interval_spinbox.setValue(value)
        self.interval_spinbox.blockSignals(False)
        self._update_scan_interval(value)

    def _schedule_next_automatic_scan(self):
        interval = self.interval_spinbox.value()
        self.auto_scan_timer.start(interval * 1000)
        self.next_scan_at = time.monotonic() + interval
        if not self.countdown_timer.isActive():
            self.countdown_timer.start(1000)
        self._update_scan_countdown()

    def _update_scan_countdown(self):
        if self.next_scan_at is None:
            self.scan_countdown_label.setText("Escaneo automático: desactivado")
            return
        remaining = max(0, math.ceil(self.next_scan_at - time.monotonic()))
        self.scan_countdown_label.setText(f"Escaneo automático: {remaining} s")

    def _detect_current_network(self) -> bool:
        try:
            max_hosts = self.settings_manager.get("lan_max_hosts") if self.settings_manager else DEFAULT_SETTINGS.lan_max_hosts
            self.local_ip, network = detect_local_network(max_hosts=max_hosts)
        except OSError as error:
            self.network_info_label.setText("IP local y red: no disponibles")
            self.status_label.setText(f"No se pudo detectar la red local: {error}")
            return False

        self.network_info_label.setText(
            f"IP local: {self.local_ip} · Red detectada: {network}"
        )
        self.network_input.setText(str(network))
        return True

    def stop_discovery(self):
        """Stop the timer and let an active scan exit before closing the window."""
        self.auto_scan_timer.stop()
        self.countdown_timer.stop()
        if self.discovery_thread is not None and self.scan_in_progress:
            self.discovery_thread.requestInterruption()
            self.discovery_thread.wait()

    def _start_scan(self, *_args, show_dialog=True):
        if self.scan_in_progress:
            return

        if not self._detect_current_network():
            if show_dialog:
                QMessageBox.critical(
                    self,
                    "Error de red",
                    self.status_label.text(),
                )
            return

        try:
            network = ipaddress.ip_network(
                self.network_input.text().strip(), strict=False
            )
        except ValueError:
            message = "Introduce una red IPv4 válida, por ejemplo 192.168.1.0/24."
            if show_dialog:
                QMessageBox.warning(self, "Red no válida", message)
            else:
                self.status_label.setText(f"Red no válida: {message}")
            return

        if not isinstance(network, ipaddress.IPv4Network) or not network.is_private:
            message = "El descubrimiento solo admite redes IPv4 privadas de la LAN."
            if show_dialog:
                QMessageBox.warning(self, "Red fuera de alcance", message)
            else:
                self.status_label.setText(message)
            return
        if network.num_addresses > 1024:
            message = "El límite de búsqueda es de 1024 direcciones."
            if show_dialog:
                QMessageBox.warning(self, "Red demasiado grande", message)
            else:
                self.status_label.setText(message)
            return

        self.scan_in_progress = True
        self.scan_button.setEnabled(False)
        self.status_label.setText(
            f"Buscando en {network} (TCP {self.port} y TCP 22)..."
        )

        # excluded_ips = (
        #     {robot.ip for robot in self.robot_manager.robots}
        #     if self.robot_manager is not None
        #     else set()
        # )
        # excluded_ips.update(self._external_excluded_ips)
        excluded_ips = set()
        
        self.discovery_thread = LanDiscoveryWorker(
            network,
            self.local_ip,
            port=self.port,
            excluded_ips=excluded_ips,
            timeout=self.settings_manager.get("lan_scan_timeout") if self.settings_manager else DEFAULT_SETTINGS.lan_scan_timeout,
            max_hosts=self.settings_manager.get("lan_max_hosts") if self.settings_manager else DEFAULT_SETTINGS.lan_max_hosts,
            max_concurrency=self.settings_manager.get("lan_max_concurrency") if self.settings_manager else DEFAULT_SETTINGS.lan_max_concurrency,
            probe_interval=(self.settings_manager.get("lan_probe_interval_ms") / 1000) if self.settings_manager else DEFAULT_SETTINGS.lan_probe_interval_ms / 1000,
            parent=self,
        )
        self.discovery_thread.scan_finished.connect(self._show_results)
        self.discovery_thread.scan_failed.connect(self._show_error)
        self.discovery_thread.finished.connect(self._scan_finished)
        self.discovery_thread.start()

    def _scan_finished(self):
        self.scan_in_progress = False
        self.scan_button.setEnabled(True)
        finished_thread = self.discovery_thread
        self.discovery_thread = None
        if finished_thread is not None:
            finished_thread.deleteLater()

    def _show_results(self, results: List[Tuple[str, bool, bool]]):
        for address, sangamio_open, ssh_open in results:
            self._devices[address] = LanDeviceItem(
                address=address,
                sangamio_open=sangamio_open,
                ssh_open=ssh_open,
            )

        if results:
            self.status_label.setText(f"Actualizados {len(results)} dispositivo(s)")
        else:
            self._devices = {
                address: LanDeviceItem(
                    address=address,
                    sangamio_open=False,
                    ssh_open=False,
                )
                for address in self._devices
            }
            self.status_label.setText(f"No se encontraron dispositivos")
        self._refresh_device_cards()

    def _refresh_device_cards(self):
        selected_keys = tuple(
            key for key in self.results_cards.selected_keys if key in self._devices
        )
        robots = sorted(
            self._devices.values(),
            key=lambda robot: tuple(int(part) for part in robot.address.split(".")),
        )
        self.results_cards.set_items(robots, selected_keys=selected_keys)
        self._update_selection_state(self.results_cards.selected_keys)

    def _clear_results(self):
        self._devices.clear()
        self.results_cards.set_items([])
        self.use_button.setEnabled(False)
        self.add_to_manager_button.setEnabled(False)
        self.status_label.setText("Lista de dispositivos limpiada.")

    def _update_selection_state(self, selected_keys: tuple[str, ...] = ()):
        if not selected_keys:
            selected_keys = self.results_cards.selected_keys
        selected = self._devices.get(selected_keys[0]) if selected_keys else None
        self.use_button.setEnabled(selected is not None)
        self.add_to_manager_button.setEnabled(
            selected is not None and self.robot_manager is not None
        )

    def _show_error(self, message: str):
        self.status_label.setText(f"Error durante la búsqueda: {message}")

    def _select_robot(self, *_):
        selected_keys = self.results_cards.selected_keys
        if selected_keys:
            self._select_robot_by_address(selected_keys[0])

    def _select_robot_by_address(self, address: str):
        device = self._devices.get(address)
        if device is not None:
            self.device_selected.emit(address)

    def _on_card_activated(self, address: str):
        if self._add_device_to_manager(address):
            self.robots_tab_requested.emit()

    def _add_selected_to_manager(self, *_args):
        selected_keys = self.results_cards.selected_keys
        if selected_keys and self._add_device_to_manager(selected_keys[0]):
            self.status_label.setText(f"{selected_keys[0]} añadido al manager.")

    def _add_device_to_manager(self, address: str) -> bool:
        if self.robot_manager is None:
            return False
        device = self._devices.get(address)
        if device is None:
            return False
        self.robot_manager.add(Robot(ip=device.address))
        self.status_label.setText(f"{device.address} añadido al manager.")
        return True
