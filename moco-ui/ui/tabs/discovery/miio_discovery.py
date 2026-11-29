"""User interface for discovering Miio devices via UDP broadcast."""

import logging
from typing import List, Tuple

from PyQt5.QtCore import pyqtSignal
from PyQt5.QtWidgets import (
    QGroupBox,
    QHBoxLayout,
    QPushButton,
    QVBoxLayout,
    QWidget,
)

from core.network.discovery.miio_scanner import MiioDiscoveryWorker
from core.robots.manager import RobotManager
from core.robots.models import Robot
from core.settings.model import DEFAULT_SETTINGS
from ui.widgets.cards.miio_device_cards import MiioDeviceCardList, MiioDeviceItem
from ui.widgets.discovery.broadcast_controls import BroadcastControls
from ui.theme.layouts import configure_layout
from ui.theme.metrics import CONTENT_MARGINS, SPACE_MD

logger = logging.getLogger(__name__)


class MiioDiscoveryPage(QWidget):
    """Miio scan controls and results embedded in the Discovery tab."""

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
        self.robot_manager = robot_manager
        self.settings_manager = settings_manager
        self._devices: dict[str, MiioDeviceItem] = {}
        self.discovery_thread = None
        self.scan_in_progress = False

        self.broadcast_controls = BroadcastControls(self)
        self.broadcast_controls.scan_requested.connect(
            lambda: self._start_scan(manual=True)
        )
        self.scan_button = self.broadcast_controls.scan_button
        self.content_layout.addWidget(self.broadcast_controls)

        results_group = QGroupBox("Dispositivos encontrados")
        results_layout = QVBoxLayout(results_group)
        results_layout.setSpacing(SPACE_MD)
        self.status_label.setText("Preparado para enviar el broadcast Miio.")
        self.results_cards = MiioDeviceCardList()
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
        self.use_button.clicked.connect(self._select_device)
        footer.addWidget(self.use_button)
        self.add_to_manager_button = QPushButton("Añadir al manager")
        self.add_to_manager_button.setEnabled(False)
        self.add_to_manager_button.clicked.connect(self._add_selected_to_manager)
        footer.addWidget(self.add_to_manager_button)
        results_layout.addLayout(footer)
        self.content_layout.addWidget(results_group, 1)

    def refresh_network(self) -> bool:
        return self.network_refresher() is not None

    def _start_scan(self, *_args, manual=False):
        if self.scan_in_progress:
            return
        if manual:
            self._clear_results()
        self.refresh_network()
        broadcast = self.broadcast_controls.broadcast_address
        port = (
            self.settings_manager.get("miio_discovery_port")
            if self.settings_manager
            else DEFAULT_SETTINGS.miio_discovery_port
        )
        self.scan_in_progress = True
        self.scan_button.setEnabled(False)
        timeout = (
            self.settings_manager.get("miio_discovery_timeout")
            if self.settings_manager
            else DEFAULT_SETTINGS.miio_discovery_timeout
        )
        self.status_label.setText(
            f"Buscando Miio en {broadcast}:{port} durante {timeout:g} s..."
        )
        logger.debug(
            "Starting Miio scan: broadcast=%s port=%d timeout=%.2fs",
            broadcast,
            port,
            timeout,
        )
        self.discovery_thread = MiioDiscoveryWorker(
            broadcast, port=port, timeout=timeout, parent=self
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

    def _show_results(self, results: List[Tuple[str, int, int]]):
        for address, device_id, timestamp in results:
            self._devices[address] = MiioDeviceItem(address, device_id, timestamp)
        if results:
            self.status_label.setText(f"Actualizados {len(results)} dispositivo(s)")
        else:
            self.status_label.setText("No se encontraron dispositivos Miio.")
        self._refresh_device_cards()

    def _refresh_device_cards(self):
        selected_keys = tuple(
            key for key in self.results_cards.selected_keys if key in self._devices
        )
        devices = sorted(
            self._devices.values(),
            key=lambda item: tuple(int(part) for part in item.address.split(".")),
        )
        self.results_cards.set_items(devices, selected_keys=selected_keys)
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
        selected = bool(selected_keys and selected_keys[0] in self._devices)
        self.use_button.setEnabled(selected)
        self.add_to_manager_button.setEnabled(
            selected and self.robot_manager is not None
        )

    def _select_device(self, *_args):
        selected_keys = self.results_cards.selected_keys
        if selected_keys:
            self._select_device_by_address(selected_keys[0])

    def _select_device_by_address(self, address: str):
        if address in self._devices:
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

    def _show_error(self, message: str):
        self.status_label.setText(f"Error durante el broadcast Miio: {message}")

    def stop_discovery(self):
        if self.discovery_thread is not None and self.scan_in_progress:
            self.discovery_thread.requestInterruption()
            self.discovery_thread.wait()
