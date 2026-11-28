"""User interface for discovering Miio devices via UDP broadcast."""

import math
import time
from typing import List, Tuple

from PyQt5.QtCore import QTimer, pyqtSignal
from PyQt5.QtWidgets import (
    QCheckBox,
    QDoubleSpinBox,
    QGroupBox,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QPushButton,
    QSpinBox,
    QVBoxLayout,
)

from core.network.discovery.miio_scanner import MIIO_PORT, MiioDiscoveryWorker
from core.robots.manager import RobotManager
from core.robots.models import Robot
from core.settings.model import DEFAULT_SETTINGS
from ui.widgets.cards.miio_device_cards import MiioDeviceCardList, MiioDeviceItem
from ui.tabs.base import BaseTab
from ui.theme.metrics import SPACE_MD


class MiioDiscoveryTab(BaseTab):
    """Discover devices that respond to the Miio hello broadcast."""

    device_selected = pyqtSignal(str)
    robots_tab_requested = pyqtSignal()

    def __init__(
        self, robot_manager: RobotManager | None = None, parent=None,
        settings_manager=None,
    ):
        super().__init__(parent)
        self.robot_manager = robot_manager
        self.settings_manager = settings_manager
        self.broadcast_address = "255.255.255.255"
        self._devices: dict[str, MiioDeviceItem] = {}
        self.discovery_thread = None
        self.scan_in_progress = False
        self.next_scan_at = None

        content_layout = self.content_layout

        settings_group = QGroupBox("Broadcast Miio")
        settings_layout = QVBoxLayout(settings_group)
        settings_layout.setSpacing(SPACE_MD)
        controls_layout = QHBoxLayout()
        controls_layout.addWidget(QLabel("Broadcast:"))
        self.broadcast_input = QLineEdit(self.broadcast_address)
        self.broadcast_input.setReadOnly(True)
        controls_layout.addWidget(self.broadcast_input, 1)

        self.scan_button = QPushButton("Enviar broadcast")
        self.scan_button.clicked.connect(self._start_scan)
        controls_layout.addWidget(self.scan_button)

        self.auto_scan_checkbox = QCheckBox("Auto:")
        self.auto_scan_checkbox.toggled.connect(self._set_automatic_scan)
        controls_layout.addWidget(self.auto_scan_checkbox)
        self.interval_spinbox = QSpinBox()
        self.interval_spinbox.setRange(1, 3600)
        self.interval_spinbox.setValue(
            settings_manager.get("miio_auto_scan_interval") if settings_manager else DEFAULT_SETTINGS.miio_auto_scan_interval
        )
        self.interval_spinbox.setSuffix(" s")
        self.interval_spinbox.setToolTip("Intervalo entre 1 y 3600 segundos")
        self.interval_spinbox.valueChanged.connect(self._update_scan_interval)
        self.interval_spinbox.valueChanged.connect(
            lambda value: settings_manager.set("miio_auto_scan_interval", value)
            if settings_manager else None
        )
        controls_layout.addWidget(self.interval_spinbox)

        controls_layout.addWidget(QLabel("Timeout:"))
        self.timeout_spinbox = QDoubleSpinBox()
        self.timeout_spinbox.setRange(0.1, 30.0)
        self.timeout_spinbox.setSingleStep(0.1)
        self.timeout_spinbox.setDecimals(1)
        self.timeout_spinbox.setValue(
            settings_manager.get("miio_scan_timeout") if settings_manager else DEFAULT_SETTINGS.miio_scan_timeout
        )
        self.timeout_spinbox.setSuffix(" s")
        self.timeout_spinbox.setToolTip("Tiempo de escucha entre 0.1 y 30 segundos")
        controls_layout.addWidget(self.timeout_spinbox)
        self.timeout_spinbox.valueChanged.connect(
            lambda value: settings_manager.set("miio_scan_timeout", value)
            if settings_manager else None
        )
        if settings_manager is not None:
            settings_manager.setting_changed.connect(self._apply_app_setting)
        settings_layout.addLayout(controls_layout)
        content_layout.addWidget(settings_group)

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
        content_layout.addWidget(results_group, 1)
        status_bar = self.status_bar
        self.scan_countdown_label = QLabel("Detección automática: desactivada")
        status_bar.content_layout.insertWidget(0, QLabel(f"UDP {MIIO_PORT}"))
        status_bar.content_layout.insertWidget(1, self.scan_countdown_label)

        self.auto_scan_timer = QTimer(self)
        self.auto_scan_timer.timeout.connect(self._start_automatic_scan)
        self.countdown_timer = QTimer(self)
        self.countdown_timer.timeout.connect(self._update_scan_countdown)

    def _set_automatic_scan(self, enabled: bool):
        if enabled:
            self.resume_automatic_scan()
        else:
            self.pause_automatic_scan()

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
        self._start_scan()

    def _start_automatic_scan(self):
        if not self.auto_scan_checkbox.isChecked():
            return
        self._schedule_next_automatic_scan()
        self._start_scan()

    def _update_scan_interval(self, _value: int):
        if self.auto_scan_checkbox.isChecked():
            self._schedule_next_automatic_scan()

    def _apply_app_setting(self, key, value):
        controls = {
            "miio_auto_scan_interval": self.interval_spinbox,
            "miio_scan_timeout": self.timeout_spinbox,
        }
        editor = controls.get(key)
        if editor is None or editor.value() == value:
            return
        editor.blockSignals(True)
        editor.setValue(value)
        editor.blockSignals(False)
        if key == "miio_auto_scan_interval":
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
            self.scan_countdown_label.setText("Detección automática: desactivada")
            return
        remaining = max(0, math.ceil(self.next_scan_at - time.monotonic()))
        self.scan_countdown_label.setText(f"Próximo broadcast Miio: {remaining} s")

    def _start_scan(self, *_args):
        if self.scan_in_progress:
            return
        self.scan_in_progress = True
        self.scan_button.setEnabled(False)
        timeout = self.timeout_spinbox.value()
        self.status_label.setText(
            f"Escuchando respuestas Miio durante {timeout:g} s..."
        )
        self.discovery_thread = MiioDiscoveryWorker(
            self.broadcast_address, timeout=timeout, parent=self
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
        self.auto_scan_timer.stop()
        self.countdown_timer.stop()
        if self.discovery_thread is not None and self.scan_in_progress:
            self.discovery_thread.requestInterruption()
            self.discovery_thread.wait()
