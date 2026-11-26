"""Tabbed application window for robots, tests, discovery and controls."""

from PyQt5.QtCore import QEvent, Qt
from PyQt5.QtWidgets import (
    QApplication,
    QComboBox,
    QLineEdit,
    QMainWindow,
    QSpinBox,
    QTabWidget,
    QWidget,
)

from core.controllers.manager import ControllerManager
from core.controllers.models import ControllerType
from ui.tabs.robots import RobotsTab
from core.robots.manager import RobotManager
from ui.tabs.test.tab import TestTab
from ui.tabs.controller_settings.tab import ControllerSettingsTab
from ui.tabs.lan_discovery import LanDiscoveryTab
from ui.tabs.miio_discovery import MiioDiscoveryTab


class MainWindow(QMainWindow):
    """Application shell that owns tabs and coordinates shared managers."""

    def __init__(
        self,
        port: int,
        log_raw_packets: bool,
    ):
        super().__init__()
        self.setWindowTitle("CRL-200S Robot Motion Control")
        self.resize(1100, 800)
        self.setStyleSheet("QMainWindow { background-color: #181a1b; }")
        self.robot_manager = RobotManager(
            parent=self,
            port=port,
            log_raw_packets=log_raw_packets,
        )

        self.tabs = QTabWidget()
        self.tabs.setStyleSheet("""
            QTabWidget {
                background-color: #181a1b;
            }
            QTabWidget::pane {
                background-color: #181a1b;
                border: 0px solid #3a4042;
                border-top: 1px solid #329586;
            }
            QTabBar::tab {
                background-color: #222526;
                color: #e6e8e8;
                font-size: 11px;
                font-weight: bold;
                min-width: 124px;
                padding: 4px 14px;
                border-top: 4px solid transparent;
                border-bottom: 4px solid transparent;
                text-align: center;
            }
            QTabBar::tab:hover {
                background-color: #2a2f30;
            }
            QTabBar::tab:selected {
                background-color: #181a1b;
                color: #ffffff;
                border-bottom-color: #329586;
            }
        """)
        self.tabs.tabBar().setExpanding(False)
        self.tabs.tabBar().setUsesScrollButtons(True)
        self.tabs.tabBar().setElideMode(Qt.ElideNone)
        self.setCentralWidget(self.tabs)

        self.controller_manager = ControllerManager(parent=self)
        self.main_tab = RobotsTab(self.robot_manager, self.controller_manager)
        self.main_tab.joystick_inputs_changed.connect(
            self._on_main_joystick_inputs_changed
        )
        self.test_tab = TestTab(
            port=port,
            log_raw_packets=log_raw_packets,
            robot_manager=self.robot_manager,
            controller_manager=self.controller_manager,
        )
        self.test_tab.controller_selection_changed.connect(
            self._on_test_controller_selection_changed
        )
        self.lan_discovery_tab = LanDiscoveryTab(
            port=port, robot_manager=self.robot_manager
        )
        self.test_tab.robot_connection_changed.connect(
            self._on_test_robot_connection_changed
        )
        self.miio_discovery_tab = MiioDiscoveryTab(
            port=port, robot_manager=self.robot_manager
        )
        self.lan_discovery_tab.device_selected.connect(self._connect_to_robot)
        self.miio_discovery_tab.device_selected.connect(self._connect_to_robot)
        self.lan_discovery_tab.robots_tab_requested.connect(self._show_robots_tab)
        self.miio_discovery_tab.robots_tab_requested.connect(self._show_robots_tab)
        self.controller_settings_tab = ControllerSettingsTab(self.controller_manager)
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
        self.tabs.addTab(self.miio_discovery_tab, "Buscar robots (miio)")
        self.tabs.addTab(self.lan_discovery_tab, "Buscar robots (LAN)")
        self.tabs.addTab(self.controller_settings_tab, "Controladores")
        self.tabs.addTab(self.test_tab, "Test")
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

    def _connect_to_robot(self, robot_ip: str, port: int):
        if self.test_tab.connect_to_robot(robot_ip, port):
            self.tabs.setCurrentWidget(self.test_tab)

    def _on_test_robot_connection_changed(self, robot_ip):
        excluded_ips = (robot_ip,) if robot_ip else ()
        self.lan_discovery_tab.set_external_excluded_ips(excluded_ips)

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
        if self.tabs.widget(index) is self.lan_discovery_tab:
            self.lan_discovery_tab.resume_automatic_scan()
        else:
            self.lan_discovery_tab.pause_automatic_scan()
        if self.tabs.widget(index) is self.miio_discovery_tab:
            self.miio_discovery_tab.resume_automatic_scan()
        else:
            self.miio_discovery_tab.pause_automatic_scan()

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
        self.lan_discovery_tab.stop_discovery()
        self.miio_discovery_tab.stop_discovery()
        self.controller_manager.set_joystick_input_enabled(False)
        self.controller_manager.stop()
        self.test_tab.stop_telemetry()
        self.robot_manager.stop()
        event.accept()


# Keep the established import name available for callers outside the app entrypoint.
MainWindow = MainWindow
