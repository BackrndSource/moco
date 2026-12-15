"""Offline, backed-up installation and rollback for SangamIO on CRL-200S robots."""

from __future__ import annotations

import hashlib
import json
import os
import platform
import re
import shlex
import sys
import tempfile
from datetime import datetime
from pathlib import Path
from typing import Callable

from .adb_client import AdbShellClient
from .bundle_manifest import BUNDLE_ID, BundleManifestError, load_manifest
from .compatibility import CompatibilityReport, inspect_robot

Progress = Callable[[str], None]

_AUXCTRL = "/usr/sbin/AuxCtrl"
_ROBOT_MANAGER_INIT = "/etc/init.d/robotManager"
_SANGAMIO = "/usr/sbin/sangamio"
_DISCOVERY = "/usr/sbin/sangam-discovery"
_SANGAMIO_CONFIG = "/etc/sangamio.toml"
_SANGAMIO_INIT = "/etc/init.d/sangamio"
_DISCOVERY_INIT = "/etc/init.d/sangam-discovery"
_WIFI_CONFIG = "/etc/wifi/wpa_supplicant.conf"


class InstallerError(RuntimeError):
    """An install precondition, transaction, or rollback failed."""


def _application_data_directory() -> Path:
    if os.name == "nt":
        root = Path(os.environ.get("LOCALAPPDATA", Path.home()))
        return root / "MocoUI" / "RobotInstall"
    if platform.system() == "Darwin":
        return (
            Path.home() / "Library" / "Application Support" / "MocoUI" / "RobotInstall"
        )
    root = Path(os.environ.get("XDG_STATE_HOME", Path.home() / ".local" / "state"))
    return root / "moco-ui" / "robot-install"


def _resource_root() -> Path:
    frozen_root = getattr(sys, "_MEIPASS", None)
    if frozen_root:
        return Path(frozen_root) / "resources" / "robot_install"
    ui_root = Path(__file__).resolve().parents[2]
    return ui_root / "resources" / "robot_install"


def _repository_template(name: str) -> Path:
    packaged = _resource_root() / "templates" / name
    if packaged.is_file():
        return packaged
    repository_root = Path(__file__).resolve().parents[3]
    fallback = {
        "sangamio.toml": repository_root / "sangam-io" / "sangamio.toml",
        "sangamio.init": repository_root
        / "moco-ui"
        / "resources"
        / "robot_install"
        / "templates"
        / "sangamio.init",
        "sangam-discovery.init": repository_root
        / "sangam-discovery"
        / "sangam-discovery.init",
        "adb_shell": repository_root
        / "moco-ui"
        / "resources"
        / "robot_install"
        / "templates"
        / "adb_shell",
        "wpa_supplicant.conf": repository_root
        / "moco-ui"
        / "resources"
        / "robot_install"
        / "templates"
        / "wpa_supplicant.conf",
    }.get(name)
    if fallback is None or not fallback.is_file():
        raise InstallerError(f"No se encontró el archivo requerido del bundle: {name}")
    return fallback


class RobotInstaller:
    """Own the USB session workflow, compatibility evidence, install, and rollback."""

    def __init__(
        self,
        serial: str | None = None,
        data_directory: Path | None = None,
        progress: Progress | None = None,
        cancel_requested: Callable[[], bool] | None = None,
    ):
        self.serial = serial.strip() if serial and serial.strip() else None
        self.data_directory = Path(data_directory or _application_data_directory())
        self.progress = progress or (lambda _message: None)
        self.cancel_requested = cancel_requested or (lambda: False)
        self.key_directory = self.data_directory / "adb-key"
        self.client = AdbShellClient(self.key_directory, serial=self.serial)
        self.resource_root = _resource_root()

    def installation_status(self) -> dict[str, dict[str, bool]]:
        """Report each installable component and the ADB handoff independently."""
        self.connect()
        return {
            "sangam-discovery": {
                "installed": self._remote_entry(_DISCOVERY)["kind"] == "file"
                or self._remote_entry(_DISCOVERY_INIT)["kind"] == "file",
                "complete": self._remote_entry(_DISCOVERY)["kind"] == "file"
                and self._remote_entry(_DISCOVERY_INIT)["kind"] == "file",
                "enabled": self._service_enabled("sangam-discovery"),
            },
            "sangam-io": {
                "installed": self._remote_entry(_SANGAMIO)["kind"] == "file"
                or self._remote_entry(_SANGAMIO_INIT)["kind"] == "file",
                "complete": self._remote_entry(_SANGAMIO)["kind"] == "file"
                and self._remote_entry(_SANGAMIO_INIT)["kind"] == "file",
                "enabled": self._service_enabled("sangamio"),
            },
            "AuxCtrl": {
                "present": self._remote_entry(_AUXCTRL)["kind"] in {"file", "symlink"},
                "backup": self._remote_entry(_AUXCTRL + ".bak")["kind"]
                in {"file", "symlink"},
            },
            "robotManager": {
                "shell_helper": self._remote_entry("/bin/adb_shell")["kind"] == "file",
                "enabled": self._service_enabled("robotManager"),
            },
        }

    def wifi_networks(self) -> list[dict[str, str | int]]:
        """Read configured Wi-Fi network names, priorities, and passphrases."""
        output, status = self.client.run(
            f"cat {self._q(_WIFI_CONFIG)} 2>/dev/null", check=False
        )
        if status != 0:
            return []
        networks = []
        for match in re.finditer(r"network\s*=\s*\{(.*?)\}", output, re.DOTALL):
            block = match.group(1)
            ssid = self._wifi_value(block, "ssid")
            password = self._wifi_value(block, "psk")
            priority_match = re.search(r"^\s*priority\s*=\s*(-?\d+)\s*$", block, re.MULTILINE)
            if ssid is None or password is None:
                continue
            networks.append(
                {
                    "ssid": ssid,
                    "password": password,
                    "priority": int(priority_match.group(1)) if priority_match else 0,
                }
            )
        return networks

    def add_wifi_network(self, ssid: str, password: str, priority: int) -> list[dict]:
        if not self.inspect().is_root:
            raise InstallerError("Se requiere ADB root para modificar las redes Wi-Fi.")
        ssid = ssid.strip()
        if not ssid or len(ssid.encode("utf-8")) > 32:
            raise InstallerError("El ESSID debe tener entre 1 y 32 bytes.")
        if not (8 <= len(password) <= 63 or re.fullmatch(r"[0-9a-fA-F]{64}", password)):
            raise InstallerError("La contraseña debe tener entre 8 y 63 caracteres, o ser una clave hexadecimal de 64 dígitos.")
        networks = self.wifi_networks()
        networks.append({"ssid": ssid, "password": password, "priority": int(priority)})
        self._write_wifi_networks(networks)
        return self.wifi_networks()

    def remove_wifi_network(self, index: int) -> list[dict]:
        if not self.inspect().is_root:
            raise InstallerError("Se requiere ADB root para modificar las redes Wi-Fi.")
        networks = self.wifi_networks()
        if index < 0 or index >= len(networks):
            raise InstallerError("Selecciona una red Wi-Fi válida para eliminarla.")
        networks.pop(index)
        self._write_wifi_networks(networks)
        return self.wifi_networks()

    @staticmethod
    def _wifi_value(block: str, key: str) -> str | None:
        match = re.search(rf"^\s*{key}\s*=\s*(.*?)\s*$", block, re.MULTILINE)
        if not match:
            return None
        value = match.group(1)
        if len(value) >= 2 and value[0] == value[-1] == '"':
            try:
                return json.loads(value)
            except json.JSONDecodeError:
                return value[1:-1].replace('\\"', '"').replace('\\\\', '\\')
        return value

    def _write_wifi_networks(self, networks: list[dict]) -> None:
        header = _repository_template("wpa_supplicant.conf").read_text(encoding="utf-8")
        config = header.rstrip() + "\n\n"
        for network in networks:
            ssid = json.dumps(str(network["ssid"]), ensure_ascii=False)
            password = str(network["password"])
            if not re.fullmatch(r"[0-9a-fA-F]{64}", password):
                password = json.dumps(password, ensure_ascii=False)
            config += (
                "network={\n"
                f"    ssid={ssid}\n"
                "    scan_ssid=1\n"
                f"    psk={password}\n"
                "    key_mgmt=WPA-PSK\n"
                f"    priority={int(network['priority'])}\n"
                "}\n\n"
            )
        self.data_directory.mkdir(parents=True, exist_ok=True)
        temp_path = None
        try:
            with tempfile.NamedTemporaryFile(
                mode="w", encoding="utf-8", newline="\n", delete=False,
                dir=self.data_directory, prefix="wifi-", suffix=".conf",
            ) as temporary:
                temp_path = Path(temporary.name)
                temporary.write(config)
            if os.name != "nt":
                temp_path.chmod(0o600)
            staged = f"/tmp/moco-wpa-supplicant-{os.getpid()}.conf"
            self.client.push(temp_path, staged, mode=0o600)
            self._backup_remote_once(_WIFI_CONFIG)
            self.client.run(
                f"mkdir -p {self._q('/etc/wifi')} && "
                f"mv {self._q(staged)} {self._q(_WIFI_CONFIG)} && "
                f"chmod 0600 {self._q(_WIFI_CONFIG)}"
            )
        finally:
            if temp_path is not None:
                temp_path.unlink(missing_ok=True)

    def install_component(
        self, component: str, allow_incompatible: bool = False,
        allow_hash_mismatch: bool = False,
    ) -> str:
        if component not in {"sangam-discovery", "sangam-io"}:
            raise InstallerError(f"Componente de instalación desconocido: {component}")
        report = self.inspect()
        self._validate_component_report(report, allow_incompatible)
        bundle = self._verified_bundle(component, allow_hash_mismatch)
        if component == "sangam-discovery":
            self._install_discovery(bundle)
        elif component == "sangam-io":
            manages_auxctrl = report.model_id in {
                "viomi.vacuum.v6",
                "viomi.vacuum.v7",
                "dustbuilder.v6-downgrade",
            }
            self._install_sangam_io(bundle, manages_auxctrl=manages_auxctrl)
        else:
            raise InstallerError(f"Componente de instalación desconocido: {component}")
        return f"{component} instalado y comprobado."

    def uninstall_component(
        self, component: str, allow_incompatible: bool = False
    ) -> str:
        report = self.inspect()
        self._validate_component_report(report, allow_incompatible)
        snapshot = self._read_component_snapshot(component)
        if component == "sangam-discovery":
            self.client.run("/etc/init.d/sangam-discovery stop", check=False)
            self.client.run("/etc/init.d/sangam-discovery disable", check=False)
            self._restore_component_snapshot(snapshot, (_DISCOVERY, _DISCOVERY_INIT))
        elif component == "sangam-io":
            self.client.run("/etc/init.d/sangamio stop", check=False)
            self.client.run("/etc/init.d/sangamio disable", check=False)
            self._restore_component_snapshot(
                snapshot,
                (
                    _SANGAMIO,
                    _SANGAMIO_INIT,
                    _SANGAMIO_CONFIG,
                ),
            )
            if report.model_id in {
                "viomi.vacuum.v6",
                "viomi.vacuum.v7",
                "dustbuilder.v6-downgrade",
            }:
                self._restore_auxctrl_from_backup()
        else:
            raise InstallerError(
                f"Componente de desinstalación desconocido: {component}"
            )
        return f"{component} desinstalado; las copias anteriores se conservaron."

    def _component_snapshot_path(self, component: str) -> Path:
        identity = hashlib.sha256(
            (self.serial or "single-device").encode()
        ).hexdigest()[:12]
        return self.data_directory / "components" / identity / f"{component}.json"

    def _create_component_snapshot(
        self,
        component: str,
        remote_paths: tuple[str, ...],
        package_preinstalled: bool = False,
    ) -> dict:
        path = self._component_snapshot_path(component)
        if path.is_file():
            existing = json.loads(path.read_text(encoding="utf-8"))
            if existing.get("serial") != self.serial:
                raise InstallerError(
                    "La copia del componente pertenece a otro robot/serie ADB."
                )
            return existing
        path.parent.mkdir(parents=True, exist_ok=True)
        files_dir = path.parent / f"{component}-files"
        files_dir.mkdir(parents=True, exist_ok=True)
        entries = {}
        for remote_path in remote_paths:
            for candidate in (remote_path, remote_path + ".bak"):
                entry = self._remote_entry(candidate)
                if entry["kind"] == "file":
                    local_name = hashlib.sha256(candidate.encode()).hexdigest()
                    local_file = files_dir / local_name
                    self.client.pull(candidate, local_file)
                    entry["local_file"] = str(local_file)
                    entry["sha256"] = hashlib.sha256(
                        local_file.read_bytes()
                    ).hexdigest()
                entries[candidate] = entry
        snapshot = {
            "serial": self.serial,
            "component": component,
            "package_preinstalled": package_preinstalled,
            "service_enabled": self._service_enabled(
                {
                    "sangam-discovery": "sangam-discovery",
                    "sangam-io": "sangamio",
                }[component]
            ),
            "remote": entries,
        }
        service_name = {
            "sangam-discovery": "sangam-discovery",
            "sangam-io": "sangamio",
        }[component]
        _status_output, service_status = self.client.run(
            f"/etc/init.d/{service_name} status", check=False
        )
        snapshot["service_running"] = service_status == 0
        path.write_text(json.dumps(snapshot, indent=2), encoding="utf-8")
        return snapshot

    def _read_component_snapshot(self, component: str) -> dict | None:
        path = self._component_snapshot_path(component)
        if not path.is_file():
            return None
        try:
            snapshot = json.loads(path.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError) as error:
            raise InstallerError(
                f"La copia local de {component} no se puede leer."
            ) from error
        if snapshot.get("serial") != self.serial:
            raise InstallerError(
                "La copia local del componente pertenece a otra serie ADB."
            )
        return snapshot

    def _restore_component_snapshot(
        self,
        snapshot: dict | None,
        remote_paths: tuple[str, ...],
    ) -> None:
        if snapshot is None:
            for remote_path in remote_paths:
                self._restore_or_remove(remote_path)
                self._restore_or_remove(remote_path + ".bak")
            return
        entries = snapshot.get("remote", {})
        for remote_path in reversed(
            [candidate for base in remote_paths for candidate in (base, base + ".bak")]
        ):
            entry = entries.get(remote_path, {"kind": "absent"})
            if entry["kind"] == "absent":
                self.client.run(f"rm -f {self._q(remote_path)}", check=False)
            elif entry["kind"] == "symlink":
                self.client.run(
                    f"rm -f {self._q(remote_path)} && ln -s {self._q(entry['target'])} {self._q(remote_path)}"
                )
            elif entry["kind"] == "file":
                local_file = Path(entry.get("local_file", ""))
                if not local_file.is_file():
                    raise InstallerError(f"Falta la copia local de {remote_path}.")
                digest = hashlib.sha256(local_file.read_bytes()).hexdigest()
                if digest.casefold() != str(entry.get("sha256", "")).casefold():
                    raise InstallerError(
                        f"La copia local de {remote_path} no supera SHA-256."
                    )
                self._push_restore_file(
                    local_file, remote_path, entry.get("mode", 0o755)
                )
            else:
                raise InstallerError(
                    f"No se puede restaurar {remote_path} ({entry['kind']})."
                )
        snapshot_file = self._component_snapshot_path(snapshot["component"])
        service_name = {
            "sangam-discovery": "sangam-discovery",
            "sangam-io": "sangamio",
        }[snapshot["component"]]
        self.client.run(
            f"/etc/init.d/{service_name} {'enable' if snapshot.get('service_enabled') else 'disable'}",
            check=False,
        )
        if snapshot.get("service_running"):
            self.client.run(f"/etc/init.d/{service_name} start", check=False)
        snapshot_file.unlink(missing_ok=True)

    def set_robot_manager_enabled(self, enabled: bool) -> str:
        report = self.inspect()
        self._validate_component_report(report, allow_incompatible=True)
        action = "enable" if enabled else "disable"
        self.client.run(f"{_ROBOT_MANAGER_INIT} {action}")
        state = "activado" if enabled else "desactivado"
        return f"robotManager {state} con {action}."

    def remove_adb_shell(self) -> str:
        self.connect()
        report = inspect_robot(self.client)
        if not report.is_root:
            raise InstallerError("Se requiere ADB root para eliminar /bin/adb_shell.")
        self.client.run("rm -f /bin/adb_shell")
        return "adb_shell eliminado. No se enviaron más comandos al robot."

    def _validate_component_report(
        self, report: CompatibilityReport, allow_incompatible: bool
    ) -> None:
        if not report.is_root:
            raise InstallerError(
                "Se requiere una sesión ADB root para modificar componentes."
            )
        if not report.compatible and not allow_incompatible:
            raise InstallerError(
                "Modelo/evidencia bloqueante: " + " ".join(report.blockers)
            )

    def _install_discovery(self, bundle: dict[str, Path]) -> None:
        if (
            self._remote_entry(_DISCOVERY)["kind"] == "file"
            and self._remote_entry(_DISCOVERY_INIT)["kind"] == "file"
            and self._service_enabled("sangam-discovery")
        ):
            self.progress("Sangam discovery ya está instalado y habilitado.")
            return
        self._create_component_snapshot(
            "sangam-discovery", (_DISCOVERY, _DISCOVERY_INIT)
        )
        self._backup_remote_once(_DISCOVERY)
        self._backup_remote_once(_DISCOVERY_INIT)
        self.client.run("/etc/init.d/sangam-discovery stop", check=False)
        self.client.run("mkdir -p /usr/sbin /etc/init.d")
        self.client.push(bundle["sangam-discovery"], _DISCOVERY, mode=0o755)
        self._push_init_script(bundle["sangam-discovery.init"], _DISCOVERY_INIT)
        self.client.run(
            f"chmod 0755 {_DISCOVERY} {_DISCOVERY_INIT} && "
            "/etc/init.d/sangam-discovery enable && /etc/init.d/sangam-discovery start"
        )

    def _install_sangam_io(
        self, bundle: dict[str, Path], *, manages_auxctrl: bool
    ) -> None:
        if (
            self._remote_entry(_SANGAMIO)["kind"] == "file"
            and self._remote_entry(_SANGAMIO_INIT)["kind"] == "file"
            and self._service_enabled("sangamio")
        ):
            self.progress("SangamIO ya está instalado y habilitado.")
            return
        aux_entry = self._remote_entry(_AUXCTRL) if manages_auxctrl else {"kind": "absent"}
        aux_backup = (
            self._remote_entry(_AUXCTRL + ".bak")
            if manages_auxctrl
            else {"kind": "absent"}
        )
        if (
            aux_entry["kind"] in {"file", "symlink"}
            and aux_backup["kind"] != "absent"
        ):
            raise InstallerError(
                "AuxCtrl y AuxCtrl.bak existen a la vez; se conserva el backup y se cancela para no sobrescribirlo."
            )
        self._create_component_snapshot(
            "sangam-io",
            (_SANGAMIO, _SANGAMIO_INIT, _SANGAMIO_CONFIG),
        )
        for remote_path in (_SANGAMIO, _SANGAMIO_INIT, _SANGAMIO_CONFIG):
            self._backup_remote_once(remote_path)
        self.client.run("/etc/init.d/sangamio stop", check=False)
        self.client.run("mkdir -p /usr/sbin /etc/init.d /etc")
        self.client.push(bundle["sangam-io"], _SANGAMIO, mode=0o755)
        self._push_init_script(bundle["sangamio.init"], _SANGAMIO_INIT)
        self.client.push(bundle["sangamio.toml"], _SANGAMIO_CONFIG)
        if aux_entry["kind"] in {"file", "symlink"}:
            self.client.run("killall -9 AuxCtrl 2>/dev/null || true", check=False)
            self.client.run(f"mv {_AUXCTRL} {_AUXCTRL}.bak")
        self.client.run(
            f"chmod 0755 {_SANGAMIO} {_SANGAMIO_INIT} && chmod 0644 {_SANGAMIO_CONFIG} && "
            "/etc/init.d/sangamio enable && /etc/init.d/sangamio start"
        )

    def _backup_remote_once(self, remote_path: str) -> None:
        entry = self._remote_entry(remote_path)
        if entry["kind"] == "absent":
            return
        backup = remote_path + ".bak"
        if self._remote_entry(backup)["kind"] != "absent":
            return
        self.client.run(f"cp -p {self._q(remote_path)} {self._q(backup)}")

    def _restore_or_remove(self, remote_path: str) -> None:
        backup_path = remote_path + ".bak"
        backup = self._remote_entry(backup_path)
        self.client.run(f"rm -f {self._q(remote_path)}", check=False)
        if backup["kind"] == "file":
            self.client.run(f"mv {self._q(backup_path)} {self._q(remote_path)}")
        elif backup["kind"] == "symlink":
            self.client.run(f"mv {self._q(backup_path)} {self._q(remote_path)}")

    def _restore_auxctrl_from_backup(self) -> None:
        """Restore AuxCtrl from its adjacent backup while retaining the backup."""
        original = self._remote_entry(_AUXCTRL)
        backup = self._remote_entry(_AUXCTRL + ".bak")
        if original["kind"] != "absent" or backup["kind"] == "absent":
            return
        if backup["kind"] == "file":
            self.client.run(f"cp -p {self._q(_AUXCTRL + '.bak')} {self._q(_AUXCTRL)}")
        elif backup["kind"] == "symlink":
            self.client.run(
                f"ln -s {self._q(backup['target'])} {self._q(_AUXCTRL)}"
            )

    def connect(self) -> None:
        self.client.connect()

    def inspect(self) -> CompatibilityReport:
        attempt = 0
        while True:
            if self.cancel_requested():
                raise InstallerError("Comprobación cancelada.")
            attempt += 1
            try:
                self.connect()
                break
            except Exception as error:
                if "LIBUSB_ERROR_ACCESS" in str(error):
                    raise
                if attempt == 1 or attempt % 10 == 0:
                    self.progress(
                        f"Esperando ADB por USB; conecta el robot cuando la app lo indique (intento {attempt})…"
                    )
                import time

                time.sleep(0.5)
        report = inspect_robot(self.client)
        self._save_evidence(report)
        return report

    def close(self) -> None:
        self.client.close()

    def obtain_root_access(self, force: bool = False) -> CompatibilityReport:
        """Push adb_shell before any remote shell command, then persist root access."""
        if not force:
            self.progress("Comprobando el shell ADB existente sin modificar el arranque.")
            return self.inspect()
        self._wait_for_usb_connection()
        helper_template = _repository_template("adb_shell")
        self.client.push(helper_template, "/bin/adb_shell", mode=0o755)
        self.progress("adb_shell copiado; eliminando S90robotManager.")
        self.client.run("rm -f /etc/rc.d/S90robotManager")
        self.progress("S90robotManager eliminado; esperando que adb_shell active el acceso root.")
        self._wait_for_root_shell()
        self.progress("ADB root confirmado.")
        report = inspect_robot(self.client)
        self._save_evidence(report)
        if not report.is_root:
            raise InstallerError("adb_shell quedó instalado, pero el robot no devolvió UID 0.")
        return report

    def _wait_for_usb_connection(self) -> None:
        import time

        attempt = 0
        while True:
            if self.cancel_requested():
                raise InstallerError("Obtención de root cancelada durante la espera USB.")
            attempt += 1
            try:
                self.client.connect(auth_timeout_s=2.0)
                return
            except Exception as error:
                if "LIBUSB_ERROR_ACCESS" in str(error):
                    raise
                if attempt == 1 or attempt % 10 == 0:
                    self.progress(f"Esperando el robot por USB (intento {attempt})…")
                time.sleep(0.5)

    def _wait_for_root_shell(self) -> None:
        """Reopen USB ADB repeatedly across the robot's reboot/USB re-enumeration."""
        import time

        self.progress("Esperando que adb_shell active el acceso ADB root.")
        attempt = 0
        while True:
            if self.cancel_requested():
                raise InstallerError(
                    "Preparación ADB cancelada; inicia de nuevo el acceso root cuando el robot esté conectado."
                )
            attempt += 1
            self.client.close()
            try:
                self.client.connect(auth_timeout_s=2.0)
                marker, _ = self.client.run("echo shell_is_ready; id -u", check=False)
                if (
                    "shell_is_ready" in marker
                    and marker.splitlines()[-1].strip() == "0"
                ):
                    return
                self.progress(
                    "ADB respondió, pero todavía no es root; esperando el siguiente arranque…"
                )
            except Exception as error:
                message = str(error)
                if "LIBUSB_ERROR_ACCESS" in message or "USB_ACCESS" in message:
                    raise
                if attempt == 1 or attempt % 10 == 0:
                    self.progress(
                        f"Esperando que ADB vuelva a responder (intento {attempt})…"
                    )
            time.sleep(0.5)

    def _verified_bundle(
        self, component: str, allow_hash_mismatch: bool = False
    ) -> dict[str, Path]:
        try:
            manifest = load_manifest(
                self.resource_root,
                generate_if_missing=not bool(getattr(sys, "_MEIPASS", None)),
            )
        except BundleManifestError as error:
            raise InstallerError(str(error)) from error
        binary_name = {
            "sangam-io": "sangam-io",
            "sangam-discovery": "sangam-discovery",
        }.get(component)
        result = {}
        if binary_name:
            expected_digest = manifest.get(binary_name)
            if not isinstance(expected_digest, str):
                raise InstallerError(
                    f"El manifiesto SHA-256 del bundle no declara {binary_name}. "
                    "Regenera el manifiesto local del bundle."
                )
            path = self.resource_root / "bundles" / BUNDLE_ID / binary_name
            if not path.is_file():
                raise InstallerError(f"Falta el binario offline {binary_name}: {path}")
            digest = hashlib.sha256(path.read_bytes()).hexdigest()
            if digest.casefold() != expected_digest.casefold():
                if not allow_hash_mismatch:
                    raise InstallerError(
                        f"SHA256_MISMATCH: El SHA-256 de {binary_name} no coincide con el manifiesto."
                    )
            result[binary_name] = path
        if component == "sangam-io":
            result["sangamio.toml"] = _repository_template("sangamio.toml")
            result["sangamio.init"] = _repository_template("sangamio.init")
        elif component == "sangam-discovery":
            result["sangam-discovery.init"] = _repository_template(
                "sangam-discovery.init"
            )
        return result

    def _push_restore_file(
        self, local_path: Path, remote_path: str, mode: int = 0o755
    ) -> None:
        restore_path = (
            f"/tmp/moco-restore-{hashlib.sha1(remote_path.encode()).hexdigest()}"
        )
        self.client.push(local_path, restore_path, mode=mode)
        parent = remote_path.rsplit("/", 1)[0]
        self.client.run(
            f"mkdir -p {self._q(parent)} && "
            f"mv {self._q(restore_path)} {self._q(remote_path)}"
        )

    def _push_init_script(self, local_path: Path, remote_path: str) -> None:
        """Normalize packaged text line endings before installing an init script."""
        source = Path(local_path)
        content = source.read_bytes()
        normalized = content.replace(b"\r\n", b"\n").replace(b"\r", b"\n")
        if normalized.startswith(b"\xef\xbb\xbf"):
            normalized = normalized[3:]
        if normalized == content:
            self.client.push(source, remote_path, mode=0o755)
            return

        temporary_path = None
        try:
            with tempfile.NamedTemporaryFile(
                prefix="moco-init-", suffix=".init", delete=False
            ) as normalized_file:
                normalized_file.write(normalized)
                temporary_path = Path(normalized_file.name)
            self.client.push(temporary_path, remote_path, mode=0o755)
        finally:
            if temporary_path is not None:
                temporary_path.unlink(missing_ok=True)

    def _remote_entry(self, remote_path: str) -> dict:
        path = self._q(remote_path)
        output, _status = self.client.run(
            f"p={path}; "
            "if [ -L \"$p\" ]; then printf 'MOCO_KIND=symlink\\n'; "
            "readlink \"$p\" | sed 's/^/MOCO_TARGET=/' ; "
            "elif [ -f \"$p\" ]; then printf 'MOCO_KIND=file\\n'; "
            "stat -c '%a' \"$p\" 2>/dev/null | sed 's/^/MOCO_MODE=/' ; "
            "elif [ -e \"$p\" ]; then printf 'MOCO_KIND=other\\n'; "
            "else printf 'MOCO_KIND=absent\\n'; fi",
            check=False,
        )
        kind_match = re.search(r"^MOCO_KIND=(\w+)$", output, re.MULTILINE)
        target_match = re.search(r"^MOCO_TARGET=(.*)$", output, re.MULTILINE)
        mode_match = re.search(r"^MOCO_MODE=([0-7]+)$", output, re.MULTILINE)
        entry = {
            "kind": kind_match.group(1) if kind_match else "absent",
            "target": target_match.group(1) if target_match else None,
        }
        if mode_match:
            entry["mode"] = int(mode_match.group(1), 8)
        return entry

    def _service_enabled(self, service: str) -> bool:
        output, _ = self.client.run(
            f'for f in /etc/rc.d/S??{service}; do [ -L "$f" ] && echo enabled && break; done',
            check=False,
        )
        return bool(output.strip())

    def _save_evidence(self, report: CompatibilityReport) -> None:
        evidence_directory = self.data_directory / "evidence"
        evidence_directory.mkdir(parents=True, exist_ok=True)
        stamp = datetime.now().strftime("%Y%m%d-%H%M%S")
        path = evidence_directory / f"{stamp}-compatibility.json"
        path.write_text(json.dumps(report.to_dict(), indent=2), encoding="utf-8")

    @staticmethod
    def _q(value: str) -> str:
        return shlex.quote(value)
