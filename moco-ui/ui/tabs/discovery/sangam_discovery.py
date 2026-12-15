"""User interface for Sangam UDP broadcast discovery."""

from PyQt5.QtCore import pyqtSignal
from PyQt5.QtWidgets import (
    QGroupBox,
    QHBoxLayout,
    QPushButton,
    QVBoxLayout,
    QWidget,
)

from core.network.discovery.sangam_service import SangamDiscoveryService
from core.robots.manager import RobotManager
from core.robots.models import Robot
from ui.theme.layouts import configure_layout
from ui.theme.metrics import CONTENT_MARGINS, SPACE_MD
from ui.widgets.cards.sangam_device_cards import (
    SangamDeviceCardList,
    SangamDeviceItem,
)
from ui.widgets.discovery.broadcast_controls import BroadcastControls


class SangamDiscoveryPage(QWidget):
    """Sangam scan controls and results embedded in the Discovery tab."""

    device_selected = pyqtSignal(str)
    robots_tab_requested = pyqtSignal()

    def __init__(
        self,
        robot_manager: RobotManager | None = None,
        settings_manager=None,
        status_label=None,
        scan_countdown_label=None,
        network_refresher=None,
        parent=None,
    ):
        super().__init__(parent)
        self.status_label = status_label
        self.scan_countdown_label = scan_countdown_label
        self.network_refresher = network_refresher
        self.content_layout = QVBoxLayout(self)
        configure_layout(
            self.content_layout, margins=CONTENT_MARGINS, spacing=SPACE_MD
        )
        self.robot_manager = robot_manager
        self._devices: dict[str, SangamDeviceItem] = {}

        self.broadcast_controls = BroadcastControls(self)
        self.broadcast_controls.scan_requested.connect(
            self._start_manual_scan
        )
        self.content_layout.addWidget(self.broadcast_controls)

        results_group = QGroupBox("Dispositivos encontrados")
        results_layout = QVBoxLayout(results_group)
        results_layout.setSpacing(SPACE_MD)
        self.status_label.setText("Preparado para buscar servicios Sangam.")
        self.results_cards = SangamDeviceCardList()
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

        self.discovery_service = SangamDiscoveryService(
            robot_manager,
            settings_manager,
            self._broadcast_addresses_for_scan,
            parent=self,
        )
        self.discovery_service.scan_started.connect(self._on_scan_started)
        self.discovery_service.scan_completed.connect(self._show_results)
        self.discovery_service.scan_failed.connect(self._show_error)
        self.discovery_service.scanning_changed.connect(
            lambda scanning: self.broadcast_controls.scan_button.setEnabled(
                not scanning
            )
        )
        self.discovery_service.countdown_changed.connect(
            self._show_scan_countdown
        )

    def refresh_network(self) -> bool:
        return self.network_refresher() is not None

    def _broadcast_addresses_for_scan(self) -> list[str]:
        """Refresh network state and scan the global and subnet broadcasts."""
        self.refresh_network()
        return self.broadcast_controls.broadcast_addresses

    def initialize_auto_discovery(self):
        """Initialize the discovery service after its parent is assembled."""
        self.discovery_service.initialize()

    def set_auto_discovery_enabled(self, enabled: bool):
        self.discovery_service.set_auto_discovery_enabled(enabled)

    def _start_manual_scan(self):
        self._clear_results()
        self.discovery_service.request_scan()

    def _on_scan_started(self, broadcast: str, port: int, timeout: float):
        self.status_label.setText(
            f"Buscando Sangam en {broadcast}:{port} durante {timeout:g} s..."
        )

    def _show_scan_countdown(self, seconds: int):
        if seconds < 0:
            self.scan_countdown_label.setText(
                "Descubrimiento Sangam automático: desactivado"
            )
            return
        self.scan_countdown_label.setText(f"Próximo broadcast Sangam: {seconds} s")

    def _show_results(self, results, auto_added: int):
        for address, mac, uptime_seconds in results:
            self._devices[address] = SangamDeviceItem(address, mac, uptime_seconds)
        if results:
            self.status_label.setText(f"Actualizados {len(results)} dispositivo(s)")
        else:
            self.status_label.setText("No se encontraron servicios Sangam.")
        if auto_added:
            self.status_label.setText(
                f"Actualizados {len(results)} dispositivo(s); "
                f"añadidos {auto_added} al manager."
            )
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

    def _update_selection_state(self, selected_keys=()):
        if not selected_keys:
            selected_keys = self.results_cards.selected_keys
        selected = bool(selected_keys and selected_keys[0] in self._devices)
        self.use_button.setEnabled(selected)
        self.add_to_manager_button.setEnabled(
            selected and self.robot_manager is not None
        )

    def _select_device(self, *_args):
        selected = self.results_cards.selected_keys
        if selected:
            self._select_device_by_address(selected[0])

    def _select_device_by_address(self, address: str):
        if address in self._devices:
            self.device_selected.emit(address)

    def _on_card_activated(self, address: str):
        if self._add_device_to_manager(address):
            self.robots_tab_requested.emit()

    def _add_selected_to_manager(self, *_args):
        selected = self.results_cards.selected_keys
        if selected and self._add_device_to_manager(selected[0]):
            self.status_label.setText(f"{selected[0]} añadido al manager.")

    def _add_device_to_manager(self, address: str) -> bool:
        if self.robot_manager is None or address not in self._devices:
            return False
        self.robot_manager.add(Robot(ip=address))
        self.status_label.setText(f"{address} añadido al manager.")
        return True

    def _show_error(self, message: str):
        self.status_label.setText(f"Error durante la búsqueda Sangam: {message}")

    def stop_discovery(self):
        self.discovery_service.stop()
