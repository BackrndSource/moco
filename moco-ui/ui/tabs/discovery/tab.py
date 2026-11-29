"""Main discovery tab and shared discovery status bar."""

import logging

from PyQt5.QtCore import pyqtSignal
from PyQt5.QtWidgets import (
    QCheckBox,
    QGroupBox,
    QHBoxLayout,
    QLabel,
    QListWidget,
    QStackedWidget,
    QVBoxLayout,
)

from core.network.discovery.network import detect_local_network
from ui.tabs.base import BaseTab
from ui.tabs.discovery.lan_discovery import LanDiscoveryPage
from ui.tabs.discovery.miio_discovery import MiioDiscoveryPage
from ui.tabs.discovery.sangam_discovery import SangamDiscoveryPage
from ui.theme.metrics import SPACE_MD, ZERO_MARGINS

logger = logging.getLogger(__name__)


class DiscoveryTab(BaseTab):
    """Own the three discovery pages and their shared status information."""

    device_selected = pyqtSignal(str)
    robots_tab_requested = pyqtSignal()

    def __init__(self, robot_manager=None, settings_manager=None, parent=None):
        super().__init__(parent)
        self._selected_page = 0
        self.local_ip = None
        self.local_network = None

        # These labels belong to the one status bar shared by all scan pages.
        self.network_info_label = QLabel("IP local y subred: detectando...")
        self.network_info_label.setProperty("visualRole", "networkInfo")
        self.scan_countdown_label = QLabel(
            "Descubrimiento Sangam automático: desactivado"
        )
        self.status_bar.content_layout.addWidget(self.network_info_label)
        self.status_bar.content_layout.addWidget(self.scan_countdown_label)

        auto_discovery_group = QGroupBox("Descubrimiento automático")
        auto_discovery_layout = QVBoxLayout(auto_discovery_group)
        self.sangam_auto_discovery_checkbox = QCheckBox(
            "Descubrir y añadir robots automáticamente (sangam-discovery)"
        )
        self.sangam_auto_discovery_checkbox.setToolTip(
            "Busca robots Sangam según el intervalo de Configuración y los añade al manager."
        )
        auto_discovery_enabled = (
            settings_manager.get("sangam_auto_discovery_robots")
            if settings_manager is not None
            else False
        )
        self.sangam_auto_discovery_checkbox.setChecked(auto_discovery_enabled)
        self.sangam_auto_discovery_checkbox.toggled.connect(
            self._set_sangam_auto_discovery
        )
        auto_discovery_layout.addWidget(self.sangam_auto_discovery_checkbox)
        self.content_layout.addWidget(auto_discovery_group)
        self.settings_manager = settings_manager
        if settings_manager is not None:
            settings_manager.setting_changed.connect(self._apply_setting)

        self.navigation = QListWidget(self)
        self.navigation.setObjectName("settingsNavigation")
        self.navigation.setFixedWidth(190)
        self.content_pages = QStackedWidget(self)

        # Sangam is the default page; keep each page as a regular child widget.
        self.sangam_page = SangamDiscoveryPage(
            robot_manager=robot_manager,
            settings_manager=settings_manager,
            status_label=self.status_label,
            scan_countdown_label=self.scan_countdown_label,
            network_refresher=self.refresh_network,
            parent=self.content_pages,
        )
        self.miio_page = MiioDiscoveryPage(
            robot_manager=robot_manager,
            settings_manager=settings_manager,
            status_label=self.status_label,
            network_refresher=self.refresh_network,
            parent=self.content_pages,
        )
        self.lan_page = LanDiscoveryPage(
            robot_manager=robot_manager,
            settings_manager=settings_manager,
            status_label=self.status_label,
            network_refresher=self.refresh_network,
            parent=self.content_pages,
        )
        self.pages = (self.sangam_page, self.miio_page, self.lan_page)
        self._labels = ("Sangam", "Miio", "LAN")

        for label, page in zip(self._labels, self.pages):
            self.navigation.addItem(label)
            self.content_pages.addWidget(page)
            page.device_selected.connect(self.device_selected)
            page.robots_tab_requested.connect(self.robots_tab_requested)
        self.status_label.setText("Listo para buscar dispositivos.")

        body = QHBoxLayout()
        body.setSpacing(SPACE_MD)
        body.setContentsMargins(*ZERO_MARGINS)
        body.addWidget(self.navigation)
        body.addWidget(self.content_pages, 1)
        self.content_layout.addLayout(body, 1)

        self.navigation.currentRowChanged.connect(self._select_page)
        self.navigation.setCurrentRow(0)
        self.sangam_page.initialize_auto_discovery()

    def refresh_network(self):
        """Update the shared subnet label and broadcast choices."""
        try:
            self.local_ip, self.local_network = detect_local_network()
        except OSError as error:
            self.local_ip = None
            self.local_network = None
            self.network_info_label.setText(
                f"IP local y subred: no disponibles ({error})"
            )
            logger.debug("Local network detection failed: %s", error)
            network = None
        else:
            self.network_info_label.setText(
                f"IP local: {self.local_ip} · Subred: {self.local_network}"
            )
            logger.debug(
                "Discovery network refreshed: ip=%s subnet=%s",
                self.local_ip,
                self.local_network,
            )
            network = (self.local_ip, self.local_network)

        for page in getattr(self, "pages", ()):
            controls = getattr(page, "broadcast_controls", None)
            if controls is not None:
                controls.set_network(*(network or (None, None)))
        lan_page = getattr(self, "lan_page", None)
        if lan_page is not None:
            lan_page.set_detected_network(*(network or (None, None)))
        return network

    def _select_page(self, index: int):
        if index < 0 or index >= len(self.pages):
            return
        self._selected_page = index
        self.content_pages.setCurrentIndex(index)
        logger.debug("Discovery page selected: %s", self._labels[index])
        self.refresh_network()

    def set_external_excluded_ips(self, ips):
        self.lan_page.set_external_excluded_ips(ips)

    def _set_sangam_auto_discovery(self, enabled: bool):
        if self.settings_manager is not None:
            self.settings_manager.set("sangam_auto_discovery_robots", enabled)
        else:
            self.sangam_page.set_auto_discovery_enabled(enabled)

    def _apply_setting(self, key: str, value):
        if key != "sangam_auto_discovery_robots":
            return
        if self.sangam_auto_discovery_checkbox.isChecked() != value:
            self.sangam_auto_discovery_checkbox.blockSignals(True)
            self.sangam_auto_discovery_checkbox.setChecked(value)
            self.sangam_auto_discovery_checkbox.blockSignals(False)

    def stop_discovery(self):
        for page in self.pages:
            page.stop_discovery()
