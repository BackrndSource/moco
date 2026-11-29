"""User interface for discovering SangamIO-compatible robots on the LAN."""

import ipaddress
from typing import List, Tuple

from PyQt5.QtCore import pyqtSignal
from PyQt5.QtWidgets import (
    QGroupBox,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QMessageBox,
    QPushButton,
    QVBoxLayout,
    QWidget,
)

from core.network.discovery.lan_scanner import (
    LanDiscoveryWorker,
)
from core.network.discovery.network import limit_scan_network
from core.robots.manager import RobotManager
from core.robots.models import Robot
from core.settings.model import DEFAULT_SETTINGS
from ui.theme.layouts import configure_layout
from ui.theme.metrics import CONTENT_MARGINS, SPACE_MD
from ui.widgets.cards.lan_device_cards import LanDeviceCardList, LanDeviceItem


class LanDiscoveryPage(QWidget):
    """LAN scan controls and results embedded in the Discovery tab."""

    device_selected = pyqtSignal(str)
    robots_tab_requested = pyqtSignal()

    def __init__(
        self,
        robot_manager: RobotManager | None = None,
        settings_manager=None,
        status_label=None,
        network_refresher=None,
        parent=None,
    ):
        super().__init__(parent)
        self.status_label = status_label
        self.network_refresher = network_refresher
        self.content_layout = QVBoxLayout(self)
        configure_layout(
            self.content_layout, margins=CONTENT_MARGINS, spacing=SPACE_MD
        )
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

        settings_group = QGroupBox("Escaneo de red")
        settings_layout = QVBoxLayout(settings_group)
        settings_layout.setSpacing(SPACE_MD)

        controls_layout = QHBoxLayout()
        controls_layout.addWidget(QLabel("Red IPv4:"))
        self.network_input = QLineEdit()
        self.network_input.setPlaceholderText("Detectar automáticamente")
        self.network_input.setReadOnly(True)
        controls_layout.addWidget(self.network_input, 1)
        self.scan_button = QPushButton("Escanear red")
        self.scan_button.clicked.connect(self._start_scan)
        controls_layout.addWidget(self.scan_button)
        settings_layout.addLayout(controls_layout)
        self.content_layout.addWidget(settings_group)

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
        self.content_layout.addWidget(results_group, 1)

    def refresh_network(self) -> bool:
        return self._detect_current_network()

    def set_external_excluded_ips(self, ips):
        """Exclude IPs with temporary sessions owned by another tab."""
        self._external_excluded_ips = {
            str(ipaddress.IPv4Address(ip)) for ip in ips if ip
        }

    def _detect_current_network(self) -> bool:
        detected = self.network_refresher()
        if detected is None:
            self.local_ip = ""
            self.network_input.clear()
            self.status_label.setText("No se pudo detectar la red local.")
            return False

        self.local_ip, detected_network = detected
        return self.set_detected_network(self.local_ip, detected_network)

    def set_detected_network(self, local_ip, detected_network) -> bool:
        """Apply the shared subnet, limiting the LAN scan to its configured size."""
        if local_ip is None or detected_network is None:
            self.local_ip = ""
            self.network_input.clear()
            return False
        try:
            max_hosts = (
                self.settings_manager.get("lan_max_hosts")
                if self.settings_manager
                else DEFAULT_SETTINGS.lan_max_hosts
            )
            network = limit_scan_network(
                local_ip, detected_network, max_hosts
            )
        except (OSError, ValueError) as error:
            self.status_label.setText(f"No se pudo preparar la red local: {error}")
            return False

        self.local_ip = local_ip
        self.network_input.setText(str(network))
        return True

    def stop_discovery(self):
        """Wait for the active LAN scan to exit before closing the application."""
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
