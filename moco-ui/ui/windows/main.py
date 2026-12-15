"""Tabbed application window for robots, tests, discovery and controls."""

from PyQt5.QtCore import QEvent, Qt
from PyQt5.QtWidgets import (
    QApplication,
    QComboBox,
    QLineEdit,
    QMainWindow,
    QMessageBox,
    QSpinBox,
    QTabWidget,
    QWidget,
)

from core.controllers.manager import ControllerManager
from core.controllers.models import ControllerType
from ui.tabs.robots import RobotsTab
from core.robots.manager import RobotManager
from core.settings.manager import AppSettingsManager
from ui.tabs.test.tab import TestTab
from ui.tabs.controller_settings.tab import ControllerSettingsTab
from ui.tabs.discovery.tab import DiscoveryTab
from ui.tabs.app_settings import AppSettingsTab
from ui.tabs.robot_install import RobotInstallTab
from ui.theme import apply_theme


class MainWindow(QMainWindow):
    """Application shell that owns tabs and coordinates shared managers."""

    def __init__(self):
        super().__init__()
        self.setWindowTitle("Moco UI - Robot Motion Control")
        self.resize(1100, 800)
        self.settings_manager = AppSettingsManager(self)
        self.settings_manager.setting_changed.connect(self._on_setting_changed)
        self._apply_font_scale(self.settings_manager.get("application_font_scale"))
        self.robot_manager = RobotManager(
            parent=self,
            settings_manager=self.settings_manager,
        )

        self.tabs = QTabWidget()
        self.tabs.tabBar().setExpanding(False)
        self.tabs.tabBar().setUsesScrollButtons(True)
        self.tabs.tabBar().setElideMode(Qt.ElideNone)
        self.setCentralWidget(self.tabs)

        self.controller_manager = ControllerManager(
            parent=self, settings_manager=self.settings_manager
        )
        self.main_tab = RobotsTab(self.robot_manager, self.controller_manager)
        self.main_tab.joystick_inputs_changed.connect(
            self._on_main_joystick_inputs_changed
        )
        self.test_tab = TestTab(
            robot_manager=self.robot_manager,
            controller_manager=self.controller_manager,
            settings_manager=self.settings_manager,
        )
        self.test_tab.controller_selection_changed.connect(
            self._on_test_controller_selection_changed
        )
        self.test_tab.robot_connection_changed.connect(
            self._on_test_robot_connection_changed
        )
        self.discovery_tab = DiscoveryTab(
            robot_manager=self.robot_manager,
            settings_manager=self.settings_manager,
        )
        self.discovery_tab.device_selected.connect(self._connect_to_robot)
        self.discovery_tab.robots_tab_requested.connect(self._show_robots_tab)
        self.controller_settings_tab = ControllerSettingsTab(self.controller_manager)
        self.app_settings_tab = AppSettingsTab(self.settings_manager)
        self.robot_install_tab = RobotInstallTab()
        self.controller_settings_tab.preview_controller_changed.connect(
            self._on_preview_controller_changed
        )
        self.controller_manager.joystick_axes_changed.connect(
            self.controller_settings_tab.update_joystick_preview
        )
        self.controller_manager.joystick_controls_changed.connect(
            self.controller_settings_tab.update_joystick_controls
        )
        self.controller_manager.joystick_input_failed.connect(
            self.controller_settings_tab.show_input_error
        )

        self.tabs.addTab(self.main_tab, "Robots")
        self.tabs.addTab(self.discovery_tab, "Descubrimiento")
        self.tabs.addTab(self.controller_settings_tab, "Controladores")
        self.tabs.addTab(self.app_settings_tab, "Configuración")
        self.tabs.addTab(self.test_tab, "Test")
        self.tabs.addTab(self.robot_install_tab, "Instalación")
        self._active_tab = self.tabs.currentWidget()
        self.tabs.currentChanged.connect(self._handle_tab_changed)
        application = QApplication.instance()
        if application is not None:
            application.installEventFilter(self)
            application.applicationStateChanged.connect(
                self._on_application_state_changed
            )
        self._sync_joystick_input()
        self.robot_manager.start()

    def _on_setting_changed(self, key: str, value):
        if key == "application_font_scale":
            self._apply_font_scale(value)

    @staticmethod
    def _apply_font_scale(scale: float):
        application = QApplication.instance()
        if application is not None:
            apply_theme(application, font_scale=scale)

    def _connect_to_robot(self, robot_ip: str):
        if self.test_tab.connect_to_robot(robot_ip):
            self.tabs.setCurrentWidget(self.test_tab)

    def _on_test_robot_connection_changed(self, robot_ip):
        excluded_ips = (robot_ip,) if robot_ip else ()
        self.discovery_tab.set_external_excluded_ips(excluded_ips)

    def _show_robots_tab(self):
        self.tabs.setCurrentWidget(self.main_tab)

    def _handle_tab_changed(self, index: int):
        current_tab = self.tabs.widget(index)
        if self._active_tab is self.main_tab and current_tab is not self.main_tab:
            self.main_tab.clear_panel_inputs()
        if self._active_tab is self.test_tab and current_tab is not self.test_tab:
            self.test_tab.stop_telemetry()
        self._active_tab = current_tab

        self._sync_joystick_input()
        if self.tabs.widget(index) is self.discovery_tab:
            self.discovery_tab.refresh_network()

    def _on_preview_controller_changed(self, controller_id: str):
        self._sync_joystick_input()

    def _test_joystick_controller_id(self):
        controller = self.controller_manager.get_controller(self.test_tab.controller_id)
        return (
            controller.id
            if controller is not None
            and getattr(controller, "controller_type", None) is not None
            and controller.controller_type is ControllerType.JOYSTICK
            and controller.connected
            else None
        )

    def _on_test_controller_selection_changed(self, _controller_id: str):
        self._sync_joystick_input()

    def _on_main_joystick_inputs_changed(self, _controller_ids):
        self._sync_joystick_input()

    def _sync_joystick_input(self):
        current_tab = self.tabs.currentWidget()
        controller_ids = set(self.main_tab.enabled_joystick_ids())
        if current_tab is self.test_tab:
            controller_id = self._test_joystick_controller_id()
            if controller_id:
                controller_ids.add(controller_id)
        elif current_tab is self.controller_settings_tab:
            controller_id = self.controller_settings_tab.preview_controller_id
            if controller_id:
                controller_ids.add(controller_id)
        self.controller_manager.set_joystick_inputs_enabled(controller_ids)

    def _on_application_state_changed(self, state):
        if state != Qt.ApplicationActive:
            self._clear_keyboard_input()

    def _clear_keyboard_input(self):
        self.main_tab.clear_keyboard_input()
        self.test_tab.clear_keyboard_input()

    def eventFilter(self, obj, event):
        if obj is self and event.type() == QEvent.WindowDeactivate:
            self._clear_keyboard_input()
            return super().eventFilter(obj, event)
        if (
            not self.isActiveWindow()
            or not isinstance(obj, QWidget)
            or not (obj is self or self.isAncestorOf(obj))
            or event.type() not in (QEvent.KeyPress, QEvent.KeyRelease)
        ):
            return super().eventFilter(obj, event)

        pressed = event.type() == QEvent.KeyPress
        focus = QApplication.focusWidget()
        if pressed and isinstance(focus, (QLineEdit, QComboBox, QSpinBox)):
            return super().eventFilter(obj, event)

        current_tab = self.tabs.currentWidget()
        handled = self.main_tab.handle_keyboard_event(event, pressed)
        if current_tab is self.test_tab:
            handled = self.test_tab.handle_keyboard_event(event, pressed) or handled
        return True if handled else super().eventFilter(obj, event)

    def closeEvent(self, event):
        if self.robot_install_tab.has_active_operation:
            QMessageBox.warning(
                self,
                "Instalación en curso",
                "Espera a que termine la operación ADB antes de cerrar MOCO-ui.",
            )
            event.ignore()
            return
        self.discovery_tab.stop_discovery()
        self.controller_manager.set_joystick_input_enabled(False)
        self.controller_manager.stop()
        self.test_tab.stop_telemetry()
        self.robot_manager.stop()
        event.accept()


# Keep the established import name available for callers outside the app entrypoint.
MainWindow = MainWindow
