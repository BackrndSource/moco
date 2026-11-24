"""Tabbed Drishti window combining robot tests and LAN discovery."""

from PyQt5.QtWidgets import QMainWindow, QTabWidget

from ui.controllers.manager import ControllerManager
from ui.controllers.models import ControllerType
from ui.main_window import MainWindow
from ui.robot_manager import RobotManager
from ui.test_window import TestWindow
from ui.widgets.controller_settings import ControllerSettingsWidget
from ui.widgets.lan_discovery import LanDiscoveryWidget
from ui.widgets.miio_discovery import MiioDiscoveryWidget


class DrishtiWindow(QMainWindow):
    """Main window with the existing Test view and a robot discovery tab."""

    def __init__(
        self,
        port: int,
        log_raw_packets: bool,
    ):
        super().__init__()
        self.setWindowTitle("Drishti - Robots")
        self.resize(1100, 800)
        self.setStyleSheet("QMainWindow { background-color: #181a1b; }")
        self.robot_manager = RobotManager(parent=self)

        self.tabs = QTabWidget()
        self.tabs.setStyleSheet("""
            QTabWidget {
                background-color: #181a1b;
            }
            QTabWidget::pane {
                background-color: #181a1b;
                border: 1px solid #3a4042;
            }
            QTabBar::tab {
                background-color: #222526;
                color: #e6e8e8;
                padding: 8px 14px;
            }
            QTabBar::tab:selected {
                background-color: #181a1b;
            }
        """)
        self.setCentralWidget(self.tabs)

        self.controller_manager = ControllerManager(parent=self)
        self.main_tab = MainWindow(self.robot_manager)
        self.test_tab = TestWindow(
            port=port,
            log_raw_packets=log_raw_packets,
            robot_manager=self.robot_manager,
            controller_manager=self.controller_manager,
        )
        self.test_tab.controller_selection_changed.connect(
            self._on_test_controller_selection_changed
        )
        self.lan_discovery_tab = LanDiscoveryWidget(
            port=port, robot_manager=self.robot_manager
        )
        self.miio_discovery_tab = MiioDiscoveryWidget(
            port=port, robot_manager=self.robot_manager
        )
        self.lan_discovery_tab.device_selected.connect(self._connect_to_robot)
        self.miio_discovery_tab.device_selected.connect(self._connect_to_robot)
        self.lan_discovery_tab.robots_tab_requested.connect(self._show_robots_tab)
        self.miio_discovery_tab.robots_tab_requested.connect(self._show_robots_tab)
        self.controller_settings_tab = ControllerSettingsWidget(self.controller_manager)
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
        self.tabs.addTab(self.test_tab, "Test")
        self.tabs.addTab(self.lan_discovery_tab, "Descubrir LAN")
        self.tabs.addTab(self.miio_discovery_tab, "Descubrir Miio")
        self.tabs.addTab(self.controller_settings_tab, "Controles")
        self._active_tab = self.tabs.currentWidget()
        self.tabs.currentChanged.connect(self._handle_tab_changed)

    def _connect_to_robot(self, robot_ip: str, port: int):
        if self.test_tab.connect_to_robot(robot_ip, port):
            self.tabs.setCurrentWidget(self.test_tab)

    def _show_robots_tab(self):
        self.tabs.setCurrentWidget(self.main_tab)

    def _handle_tab_changed(self, index: int):
        current_tab = self.tabs.widget(index)
        if self._active_tab is self.test_tab and current_tab is not self.test_tab:
            self.test_tab.stop_telemetry()
        self._active_tab = current_tab

        is_controller_tab = self.tabs.widget(index) is self.controller_settings_tab
        controller_id = (
            self.controller_settings_tab.preview_controller_id
            if is_controller_tab
            else None
        )
        active_controller_id = (
            controller_id
            if is_controller_tab
            else self._test_joystick_controller_id()
            if current_tab is self.test_tab
            else None
        )
        self.controller_manager.set_joystick_input_enabled(
            active_controller_id is not None, active_controller_id
        )
        if self.tabs.widget(index) is self.lan_discovery_tab:
            self.lan_discovery_tab.resume_automatic_scan()
        else:
            self.lan_discovery_tab.pause_automatic_scan()
        if self.tabs.widget(index) is self.miio_discovery_tab:
            self.miio_discovery_tab.resume_automatic_scan()
        else:
            self.miio_discovery_tab.pause_automatic_scan()

    def _on_preview_controller_changed(self, controller_id: str):
        is_controller_tab = self.tabs.currentWidget() is self.controller_settings_tab
        active_controller_id = (
            controller_id
            if is_controller_tab
            else self._test_joystick_controller_id()
            if self.tabs.currentWidget() is self.test_tab
            else None
        )
        self.controller_manager.set_joystick_input_enabled(
            active_controller_id is not None, active_controller_id
        )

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
        if self.tabs.currentWidget() is self.test_tab:
            controller_id = self._test_joystick_controller_id()
            self.controller_manager.set_joystick_input_enabled(
                controller_id is not None, controller_id
            )

    def closeEvent(self, event):
        self.lan_discovery_tab.stop_discovery()
        self.miio_discovery_tab.stop_discovery()
        self.controller_manager.set_joystick_input_enabled(False)
        self.controller_manager.stop()
        self.test_tab.stop_telemetry()
        event.accept()
