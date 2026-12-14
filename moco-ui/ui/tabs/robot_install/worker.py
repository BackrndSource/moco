"""Run USB ADB and robot file operations outside the Qt GUI thread."""

from PyQt5.QtCore import QThread, pyqtSignal
from threading import Event
import shutil
import socket
import subprocess

from core.robot_install.installer import RobotInstaller
from core.robot_install.adb_client import AdbShellClient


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
            adb_state = self._adb_server_status() if self.action in robot_actions else None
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
                self.progress.emit(
                    f"Comprobando el estado de {self.component} antes de instalar"
                )
                component_status = installer.installation_status()
                state = component_status.get(self.component, {})
                already_installed = (
                    state.get("installed", False)
                    and state.get("complete", False)
                    and state.get("enabled", False)
                )
                if already_installed:
                    action_result = f"{self.component} ya está instalado y habilitado."
                    changed = False
                else:
                    action_result = installer.install_component(
                        self.component, allow_incompatible=self.allow_incompatible
                    , allow_hash_mismatch=self.allow_hash_mismatch
                    )
                    changed = True
                result = {
                    "component_status": component_status,
                    "action_result": action_result,
                    "changed": changed,
                }
            elif self.action == "uninstall_component":
                self.progress.emit(
                    f"Comprobando el estado de {self.component} antes de desinstalar"
                )
                component_status = installer.installation_status()
                state = component_status.get(self.component, {})
                if not state.get("installed", False):
                    action_result = f"{self.component} no estaba instalado."
                    changed = False
                else:
                    action_result = installer.uninstall_component(
                        self.component, allow_incompatible=self.allow_incompatible
                    )
                    changed = True
                result = {
                    "component_status": component_status,
                    "action_result": action_result,
                    "changed": changed,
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
                result = self._kill_adb_server()
            elif self.action == "adb_server_status":
                result = self._adb_server_status()
            else:
                raise ValueError(f"Acción desconocida: {self.action}")
            self.result_ready.emit(self.action, result)
        except Exception as error:
            self.failed.emit(str(error))
        finally:
            installer.close()

    @staticmethod
    def _adb_server_status() -> dict:
        adb = shutil.which("adb") or shutil.which("adb.exe")
        devices = []
        try:
            connection = socket.create_connection(("127.0.0.1", 5037), timeout=0.4)
        except OSError:
            running = False
        else:
            running = True
            try:
                with connection:
                    connection.settimeout(1.0)
                    request = b"host:devices"
                    connection.sendall(f"{len(request):04X}".encode("ascii") + request)
                    status = RobotInstallWorker._recv_exact(connection, 4)
                    if status == b"OKAY":
                        size = int(RobotInstallWorker._recv_exact(connection, 4), 16)
                        payload = RobotInstallWorker._recv_exact(connection, size).decode(
                            "utf-8", errors="replace"
                        )
                        devices = [
                            {"serial": parts[0], "state": parts[1] if len(parts) > 1 else "unknown"}
                            for line in payload.splitlines()
                            if (parts := line.split("\t")) and parts[0].strip()
                        ]
                    else:
                        devices = [{"serial": "Servidor ADB", "state": "no se pudo consultar"}]
            except (OSError, ValueError, TimeoutError):
                # Fail closed: an active server with an unreadable device list must
                # not be treated as an empty device list before a robot operation.
                devices = [{"serial": "Servidor ADB", "state": "no se pudo consultar"}]
        return {
            "running": running,
            "adb_available": bool(adb),
            "adb_path": adb,
            "devices": devices,
        }

    @staticmethod
    def _recv_exact(connection, size: int) -> bytes:
        chunks = bytearray()
        while len(chunks) < size:
            chunk = connection.recv(size - len(chunks))
            if not chunk:
                raise OSError("El servidor ADB cerró la conexión inesperadamente.")
            chunks.extend(chunk)
        return bytes(chunks)

    @staticmethod
    def _kill_adb_server() -> str:
        adb = shutil.which("adb") or shutil.which("adb.exe")
        if not adb:
            raise RuntimeError(
                "No se encontró adb.exe en PATH. Añade Android platform-tools al PATH "
                "o cierra el servidor ADB manualmente y vuelve a intentar."
            )
        try:
            result = subprocess.run(
                [adb, "kill-server"],
                capture_output=True,
                text=True,
                timeout=10,
                check=False,
                creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
            )
        except (OSError, subprocess.TimeoutExpired) as error:
            raise RuntimeError(f"No se pudo ejecutar adb kill-server: {error}") from error
        if result.returncode != 0:
            detail = (result.stderr or result.stdout).strip()
            raise RuntimeError(
                f"adb kill-server terminó con código {result.returncode}. {detail}"
            )
        return "Servidor ADB detenido. La conexión con el robot no se ha iniciado."
