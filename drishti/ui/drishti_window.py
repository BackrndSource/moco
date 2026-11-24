"""Tabbed Drishti window combining robot tests and LAN discovery."""

from PyQt5.QtWidgets import QMainWindow, QTabWidget

from ui.controllers.manager import ControllerManager
from ui.main_window import MainWindow
from ui.widgets.controller_settings import ControllerSettingsWidget
from ui.widgets.robot_discovery import RobotDiscoveryWidget


class DrishtiWindow(QMainWindow):
    """Main window with the existing Test view and a robot discovery tab."""

    def __init__(self, robot_ip: str, port: int, log_raw_packets: bool):
        super().__init__()
        self.setWindowTitle("Drishti - Robots")
        self.resize(1100, 800)
        self.setStyleSheet("QMainWindow { background-color: #181a1b; }")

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
        self.test_tab = MainWindow(
            robot_ip=robot_ip,
            port=port,
            log_raw_packets=log_raw_packets,
        )
        self.discovery_tab = RobotDiscoveryWidget(port=port)
        self.discovery_tab.robot_selected.connect(self._connect_to_robot)
        self.controller_settings_tab = ControllerSettingsWidget(
            self.controller_manager
        )
        self.controller_settings_tab.preview_controller_changed.connect(
            self._on_preview_controller_changed
        )
        self.controller_manager.joystick_axes_changed.connect(
            self.controller_settings_tab.update_joystick_preview
        )
        self.controller_manager.joystick_buttons_changed.connect(
            self.controller_settings_tab.update_joystick_buttons
        )
        self.controller_manager.joystick_status_changed.connect(
            self.controller_settings_tab.update_joystick_status
        )
        self.controller_manager.joystick_input_failed.connect(
            self._on_joystick_input_failed
        )

        self.tabs.addTab(self.test_tab, "Test")
        self.tabs.addTab(self.discovery_tab, "Descubrir robots")
        self.tabs.addTab(self.controller_settings_tab, "Controles")
        self.tabs.currentChanged.connect(self._handle_tab_changed)
        self.tabs.setCurrentWidget(self.discovery_tab)
        self.discovery_tab.auto_scan_checkbox.setChecked(True)

    def _connect_to_robot(self, robot_ip: str, port: int):
        self.test_tab.connect_to_robot(robot_ip, port)
        self.tabs.setCurrentWidget(self.test_tab)

    def _handle_tab_changed(self, index: int):
        is_controller_tab = self.tabs.widget(index) is self.controller_settings_tab
        controller_id = (
            self.controller_settings_tab.preview_controller_id
            if is_controller_tab
            else None
        )
        self.controller_manager.set_joystick_input_enabled(
            is_controller_tab and controller_id is not None,
            controller_id,
        )
        if is_controller_tab:
            message = (
                "Mueve el joystick físico para ver la respuesta."
                if controller_id
                else "Selecciona un controlador para probarlo."
            )
            self.controller_settings_tab.set_joystick_preview_status(message)
        if self.tabs.widget(index) is self.discovery_tab:
            self.discovery_tab.resume_automatic_scan()
        else:
            self.discovery_tab.pause_automatic_scan()

    def _on_preview_controller_changed(self, controller_id: str):
        is_controller_tab = self.tabs.currentWidget() is self.controller_settings_tab
        self.controller_manager.set_joystick_input_enabled(
            is_controller_tab and bool(controller_id),
            controller_id if is_controller_tab else None,
        )
        if is_controller_tab:
            message = (
                "Mueve el joystick físico para ver la respuesta."
                if controller_id
                else "Selecciona un controlador para probarlo."
            )
            self.controller_settings_tab.set_joystick_preview_status(message)

    def _on_joystick_input_failed(self, message: str):
        if self.tabs.currentWidget() is self.controller_settings_tab:
            self.controller_settings_tab.set_joystick_preview_status(
                f"Error de joystick: {message}"
            )

    def closeEvent(self, event):
        self.discovery_tab.stop_discovery()
        self.controller_manager.set_joystick_input_enabled(False)
        self.controller_manager.stop()
        self.test_tab.stop_telemetry()
        event.accept()
