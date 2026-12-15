"""Shared broadcast address and automatic-scan controls for UDP discovery."""

import logging

from PyQt5.QtCore import pyqtSignal
from PyQt5.QtWidgets import (
    QComboBox,
    QGroupBox,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QVBoxLayout,
    QWidget,
)

from ui.theme.metrics import SPACE_MD

logger = logging.getLogger(__name__)


class BroadcastControls(QWidget):
    """Shared broadcast address selector and manual UDP scan button."""

    scan_requested = pyqtSignal()

    GLOBAL_BROADCAST = "255.255.255.255"

    def __init__(self, parent=None):
        super().__init__(parent)
        self.local_ip = None
        self.network = None

        group = QGroupBox("Broadcast")
        group_layout = QVBoxLayout(group)
        group_layout.setSpacing(SPACE_MD)
        row = QHBoxLayout()
        row.addWidget(QLabel("Dirección broadcast:"))
        self.broadcast_combo = QComboBox()
        self.broadcast_combo.setToolTip(
            "Selecciona el broadcast global o el broadcast de la subred detectada"
        )
        row.addWidget(self.broadcast_combo, 1)

        self.scan_button = QPushButton("Buscar")
        self.scan_button.clicked.connect(self.scan_requested)
        row.addWidget(self.scan_button)
        group_layout.addLayout(row)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.addWidget(group)

    @property
    def broadcast_address(self) -> str:
        """Return the selected broadcast IPv4 address, defaulting to global."""
        address = self.broadcast_combo.currentData()
        return address or self.GLOBAL_BROADCAST

    @property
    def broadcast_addresses(self) -> list[str]:
        """Return the selected address plus both global and subnet broadcasts."""
        addresses = [self.broadcast_address, self.GLOBAL_BROADCAST]
        if self.network is not None and self.network.prefixlen <= 30:
            addresses.append(str(self.network.broadcast_address))
        return list(dict.fromkeys(addresses))

    def set_network(self, local_ip=None, network=None):
        """Refresh subnet broadcast choices from the shared discovery context."""
        selected = self.broadcast_address
        options = [("Global · 255.255.255.255", self.GLOBAL_BROADCAST)]
        self.local_ip = local_ip
        self.network = network
        if network is not None:
            subnet_broadcast = str(self.network.broadcast_address)
            if (
                self.network.prefixlen <= 30
                and subnet_broadcast != self.GLOBAL_BROADCAST
            ):
                options.append(
                    (f"Subred · {subnet_broadcast}", subnet_broadcast)
                )
            logger.debug(
                "Broadcast choices refreshed: ip=%s subnet=%s options=%s",
                self.local_ip,
                self.network,
                [address for _, address in options],
            )

        self.broadcast_combo.blockSignals(True)
        self.broadcast_combo.clear()
        for label, address in options:
            self.broadcast_combo.addItem(label, address)
        selected_index = self.broadcast_combo.findData(selected)
        self.broadcast_combo.setCurrentIndex(max(0, selected_index))
        self.broadcast_combo.blockSignals(False)

