"""Run USB ADB and robot file operations outside the Qt GUI thread."""

from PyQt5.QtCore import QThread, pyqtSignal
from threading import Event

from core.robot_install.installer import RobotInstaller
from core.robot_install.adb_client import AdbShellClient
from core.robot_install.adb_server import LocalAdbServer


class UsbPresenceWorker(QThread):
    detected = pyqtSignal(object)

    def run(self):
        try:
            self.detected.emit(AdbShellClient.usb_adb_device_present())
        except Exception:
            self.detected.emit(None)


class RobotInstallWorker(QThread):
    progress = pyqtSignal(str)
    result_ready = pyqtSignal(str, object)
    failed = pyqtSignal(str)

    def __init__(
        self,
        action: str,
        serial: str = "",
        allow_incompatible: bool = False,
        allow_hash_mismatch: bool = False,
        component: str = "",
        wifi_network: dict | None = None,
        wifi_index: int = -1,
        force_root_access: bool = False,
        parent=None,
    ):
        super().__init__(parent)
        self.action = action
        self.serial = serial
        self.allow_incompatible = allow_incompatible
        self.allow_hash_mismatch = allow_hash_mismatch
        self.component = component
        self.wifi_network = wifi_network or {}
        self.wifi_index = wifi_index
        self.force_root_access = force_root_access
        self.cancel_event = Event()

    def cancel(self):
        self.cancel_event.set()

    def run(self):
        installer = RobotInstaller(
            serial=self.serial,
            progress=self.progress.emit,
            cancel_requested=self.cancel_event.is_set,
        )
        try:
            robot_actions = {
                "obtain_root", "status",
                "robot_manager_enable", "robot_manager_disable", "remove_adb_shell",
                "install_component", "uninstall_component",
                "wifi_status", "wifi_add", "wifi_remove",
            }
            adb_state = LocalAdbServer.status() if self.action in robot_actions else None
            if adb_state and adb_state["running"]:
                result = {
                    "blocked_by_adb_server": True,
                    "adb_state": adb_state,
                }
            elif self.action == "obtain_root":
                result = installer.obtain_root_access(force=self.force_root_access)
            elif self.action == "status":
                result = {
                    "components": installer.installation_status(),
                    "report": installer.inspect(),
                    "wifi_networks": installer.wifi_networks(),
                }
            elif self.action == "robot_manager_enable":
                result = installer.set_robot_manager_enabled(True)
            elif self.action == "robot_manager_disable":
                result = installer.set_robot_manager_enabled(False)
            elif self.action == "remove_adb_shell":
                result = installer.remove_adb_shell()
            elif self.action == "install_component":
                action_result = installer.install_component(
                    self.component,
                    allow_incompatible=self.allow_incompatible,
                    allow_hash_mismatch=self.allow_hash_mismatch,
                )
                result = {
                    "action_result": action_result,
                }
            elif self.action == "uninstall_component":
                self.progress.emit(
                    f"Comprobando el estado de {self.component} antes de desinstalar"
                )
                component_status = installer.installation_status()
                state = component_status.get(self.component, {})
                if not state.get("installed", False):
                    action_result = f"{self.component} no estaba instalado."
                else:
                    action_result = installer.uninstall_component(
                        self.component, allow_incompatible=self.allow_incompatible
                    )
                result = {
                    "action_result": action_result,
                }
            elif self.action == "wifi_status":
                result = installer.wifi_networks()
            elif self.action == "wifi_add":
                result = installer.add_wifi_network(
                    self.wifi_network.get("ssid", ""),
                    self.wifi_network.get("password", ""),
                    self.wifi_network.get("priority", 0),
                )
            elif self.action == "wifi_remove":
                result = installer.remove_wifi_network(self.wifi_index)
            elif self.action == "kill_adb_server":
                result = LocalAdbServer.stop()
            elif self.action == "adb_server_status":
                result = LocalAdbServer.status()
            else:
                raise ValueError(f"Acción desconocida: {self.action}")
            self.result_ready.emit(self.action, result)
        except Exception as error:
            self.failed.emit(str(error))
        finally:
            installer.close()
