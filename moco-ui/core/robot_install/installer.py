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
from .constants import (
    RemoteEntryKind,
    RobotInstallComponent as Component,
)
from .errors import (
    BundleHashMismatchError,
    BundleHashMissingError,
    InstallerError,
)
from .root_access import RootAccessManager
from .wifi_config import parse_networks, serialize_networks, validate_network

Progress = Callable[[str], None]

_AUXCTRL = "/usr/sbin/AuxCtrl"
_ROBOT_MANAGER_INIT = "/etc/init.d/robotManager"
_SANGAMIO = "/usr/sbin/sangamio"
_DISCOVERY = "/usr/sbin/sangam-discovery"
_HEALTH = "/usr/sbin/sangam-health"
_SANGAMIO_CONFIG = "/etc/sangamio.toml"
_SANGAMIO_INIT = "/etc/init.d/sangamio"
_DISCOVERY_INIT = "/etc/init.d/sangam-discovery"
_HEALTH_INIT = "/etc/init.d/sangam-health"
_WIFI_CONFIG = "/etc/wifi/wpa_supplicant.conf"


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
        "sangam-health.init": repository_root
        / "moco-ui"
        / "resources"
        / "robot_install"
        / "templates"
        / "sangam-health.init",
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
        self.root_access = RootAccessManager(
            self.client,
            _repository_template("adb_shell"),
            self.progress,
            self.cancel_requested,
            self._save_evidence,
            self.inspect,
        )

    def installation_status(self) -> dict[str, dict[str, bool]]:
        """Report each installable component and the ADB handoff independently."""
        self.connect()
        discovery = self._remote_entry(_DISCOVERY)
        discovery_init = self._remote_entry(_DISCOVERY_INIT)
        sangam_io = self._remote_entry(_SANGAMIO)
        sangam_io_init = self._remote_entry(_SANGAMIO_INIT)
        health = self._remote_entry(_HEALTH)
        health_init = self._remote_entry(_HEALTH_INIT)
        auxctrl = self._remote_entry(_AUXCTRL)
        auxctrl_backup = self._remote_entry(_AUXCTRL + ".bak")
        adb_shell = self._remote_entry("/bin/adb_shell")
        return {
            Component.SANGAM_DISCOVERY: {
                "installed": discovery["kind"] == RemoteEntryKind.FILE
                or discovery_init["kind"] == RemoteEntryKind.FILE,
                "complete": discovery["kind"] == RemoteEntryKind.FILE
                and discovery_init["kind"] == RemoteEntryKind.FILE,
                "enabled": self._service_enabled("sangam-discovery"),
            },
            Component.SANGAM_IO: {
                "installed": sangam_io["kind"] == RemoteEntryKind.FILE
                or sangam_io_init["kind"] == RemoteEntryKind.FILE,
                "complete": sangam_io["kind"] == RemoteEntryKind.FILE
                and sangam_io_init["kind"] == RemoteEntryKind.FILE,
                "enabled": self._service_enabled("sangamio"),
            },
            Component.SANGAM_HEALTH: {
                "installed": health["kind"] == RemoteEntryKind.FILE
                or health_init["kind"] == RemoteEntryKind.FILE,
                "complete": health["kind"] == RemoteEntryKind.FILE
                and health_init["kind"] == RemoteEntryKind.FILE,
                "enabled": self._service_enabled("sangam-health"),
            },
            "AuxCtrl": {
                "present": auxctrl["kind"]
                in {RemoteEntryKind.FILE, RemoteEntryKind.SYMLINK},
                "backup": auxctrl_backup["kind"]
                in {RemoteEntryKind.FILE, RemoteEntryKind.SYMLINK},
            },
            Component.ROBOT_MANAGER: {
                "shell_helper": adb_shell["kind"] == RemoteEntryKind.FILE,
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
        return parse_networks(output)

    def add_wifi_network(self, ssid: str, password: str, priority: int) -> list[dict]:
        if not self.inspect().is_root:
            raise InstallerError("Se requiere ADB root para modificar las redes Wi-Fi.")
        try:
            ssid, password = validate_network(ssid, password)
        except ValueError as error:
            raise InstallerError(str(error)) from error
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

    def _write_wifi_networks(self, networks: list[dict]) -> None:
        header = _repository_template("wpa_supplicant.conf").read_text(encoding="utf-8")
        config = serialize_networks(networks, header)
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
        if component not in Component.INSTALLABLE:
            raise InstallerError(f"Componente de instalación desconocido: {component}")
        report = self.inspect()
        self._validate_component_report(report, allow_incompatible)
        bundle = self._verified_bundle(component, allow_hash_mismatch)
        if component == Component.SANGAM_DISCOVERY:
            self._install_discovery(bundle)
        elif component == Component.SANGAM_IO:
            self._install_sangam_io(bundle)
        elif component == Component.SANGAM_HEALTH:
            self._install_health(bundle)
        else:
            raise InstallerError(f"Componente de instalación desconocido: {component}")
        return f"{component} instalado y comprobado."

    def uninstall_component(
        self, component: str, allow_incompatible: bool = False
    ) -> str:
        report = self.inspect()
        self._validate_component_report(report, allow_incompatible)
        if component == Component.SANGAM_DISCOVERY:
            self.client.run("/etc/init.d/sangam-discovery stop", check=False)
            self.client.run("/etc/init.d/sangam-discovery disable", check=False)
            self.client.run(f"rm -f {self._q(_DISCOVERY)} {self._q(_DISCOVERY_INIT)}")
        elif component == Component.SANGAM_IO:
            self.client.run("/etc/init.d/sangamio stop", check=False)
            self.client.run("/etc/init.d/sangamio disable", check=False)
            self._remove_sangam_io_files()
            self._restore_auxctrl_from_backup()
        elif component == Component.SANGAM_HEALTH:
            self.client.run("/etc/init.d/sangam-health stop", check=False)
            self.client.run("/etc/init.d/sangam-health disable", check=False)
            self.client.run(f"rm -f {self._q(_HEALTH)} {self._q(_HEALTH_INIT)}")
        else:
            raise InstallerError(
                f"Componente de desinstalación desconocido: {component}"
            )
        return f"{component} desinstalado."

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
        binary = self._remote_entry(_DISCOVERY)
        init_script = self._remote_entry(_DISCOVERY_INIT)
        if (
            binary["kind"] == "file"
            and init_script["kind"] == "file"
            and self._service_enabled("sangam-discovery")
        ):
            self.progress("Sangam discovery ya está instalado y habilitado.")
            return
        self.client.run("/etc/init.d/sangam-discovery stop", check=False)
        self.client.run("mkdir -p /usr/sbin /etc/init.d")
        self.client.push(bundle["sangam-discovery"], _DISCOVERY, mode=0o755)
        self._push_init_script(bundle["sangam-discovery.init"], _DISCOVERY_INIT)
        self.client.run(
            f"chmod 0755 {_DISCOVERY} {_DISCOVERY_INIT} && "
            "/etc/init.d/sangam-discovery enable && /etc/init.d/sangam-discovery start"
        )

    def _install_sangam_io(self, bundle: dict[str, Path]) -> None:
        # SangamIO must not compete with AuxCtrl for the controller port.
        # Keep an existing backup intact; create it only when it is missing.
        self._remove_auxctrl_for_sangam_io()

        binary = self._remote_entry(_SANGAMIO)
        init_script = self._remote_entry(_SANGAMIO_INIT)
        if (
            binary["kind"] == RemoteEntryKind.FILE
            and init_script["kind"] == RemoteEntryKind.FILE
            and self._service_enabled("sangamio")
        ):
            self.progress("SangamIO ya está instalado y habilitado.")
            return

        self.client.run("/etc/init.d/sangamio stop", check=False)
        self.client.run("mkdir -p /usr/sbin /etc/init.d /etc")
        self.client.push(bundle["sangam-io"], _SANGAMIO, mode=0o755)
        self._push_init_script(bundle["sangamio.init"], _SANGAMIO_INIT)
        self.client.push(bundle["sangamio.toml"], _SANGAMIO_CONFIG)
        self.client.run(
            f"chmod 0755 {_SANGAMIO} {_SANGAMIO_INIT} && chmod 0644 {_SANGAMIO_CONFIG} && "
            "/etc/init.d/sangamio enable && /etc/init.d/sangamio start"
        )

    def _remove_auxctrl_for_sangam_io(self) -> None:
        """Keep AuxCtrl absent while preserving or creating its adjacent backup."""
        backup = self._remote_entry(_AUXCTRL + ".bak")
        if backup["kind"] != RemoteEntryKind.ABSENT:
            self.progress(
                "AuxCtrl.bak ya existía; se conservará sin sobrescribirlo."
            )

        aux_entry = self._remote_entry(_AUXCTRL)
        if aux_entry["kind"] == RemoteEntryKind.ABSENT:
            return

        self.client.run("killall -9 AuxCtrl 2>/dev/null || true", check=False)
        aux_backup = self._remote_entry(_AUXCTRL + ".bak")
        if aux_backup["kind"] != RemoteEntryKind.ABSENT:
            self.client.run(f"rm -f {self._q(_AUXCTRL)}")
            success_message = (
                "AuxCtrl eliminado; se mantiene AuxCtrl.bak para restaurarlo."
            )
        else:
            self.client.run(f"mv {self._q(_AUXCTRL)} {self._q(_AUXCTRL + '.bak')}")
            success_message = "AuxCtrl guardado como AuxCtrl.bak."

        if self._remote_entry(_AUXCTRL)["kind"] != RemoteEntryKind.ABSENT:
            raise InstallerError("No se pudo retirar /usr/sbin/AuxCtrl.")
        self.progress(success_message)

    def _install_health(self, bundle: dict[str, Path]) -> None:
        binary = self._remote_entry(_HEALTH)
        init_script = self._remote_entry(_HEALTH_INIT)
        if (
            binary["kind"] == "file"
            and init_script["kind"] == "file"
            and self._service_enabled("sangam-health")
        ):
            self.progress("Sangam Health ya está instalado y habilitado.")
            return
        self.client.run("/etc/init.d/sangam-health stop", check=False)
        self.client.run("mkdir -p /usr/sbin /etc/init.d")
        self.client.push(bundle["sangam-health"], _HEALTH, mode=0o755)
        self._push_init_script(bundle["sangam-health.init"], _HEALTH_INIT)
        self.client.run(
            f"chmod 0755 {_HEALTH} {_HEALTH_INIT} && "
            "/etc/init.d/sangam-health enable && /etc/init.d/sangam-health start"
        )

    def _remove_sangam_io_files(self) -> None:
        """Restore only pre-existing .bak files; never create or consume them."""
        for path in (_SANGAMIO, _SANGAMIO_INIT, _SANGAMIO_CONFIG):
            quoted_path = self._q(path)
            quoted_backup = self._q(path + ".bak")
            self.client.run(
                f"if [ -f {quoted_backup} ]; then "
                f"rm -f {quoted_path} && cp -p {quoted_backup} {quoted_path}; "
                f"else rm -f {quoted_path}; fi"
            )

    def _restore_auxctrl_from_backup(self) -> None:
        """Restore AuxCtrl by copying its adjacent backup and retain that backup."""
        backup = self._remote_entry(_AUXCTRL + ".bak")
        if backup["kind"] == RemoteEntryKind.ABSENT:
            return

        self.client.run("killall -9 AuxCtrl 2>/dev/null || true", check=False)
        if backup["kind"] == RemoteEntryKind.FILE:
            self.client.run(
                f"rm -f {self._q(_AUXCTRL)} && "
                f"cp -p {self._q(_AUXCTRL + '.bak')} {self._q(_AUXCTRL)}"
            )
        elif backup["kind"] == RemoteEntryKind.SYMLINK:
            self.client.run(
                f"rm -f {self._q(_AUXCTRL)} && "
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
        """Delegate the USB root shell handoff to its focused service."""
        return self.root_access.obtain(force=force)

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
            Component.SANGAM_IO: Component.SANGAM_IO,
            Component.SANGAM_DISCOVERY: Component.SANGAM_DISCOVERY,
            Component.SANGAM_HEALTH: Component.SANGAM_HEALTH,
        }.get(component)
        result = {}
        if binary_name:
            path = self.resource_root / "bundles" / BUNDLE_ID / binary_name
            if not path.is_file():
                raise InstallerError(f"Falta el binario offline {binary_name}: {path}")
            expected_digest = manifest.get(binary_name)
            if not isinstance(expected_digest, str):
                if not allow_hash_mismatch:
                    raise BundleHashMissingError(binary_name)
            else:
                digest = hashlib.sha256(path.read_bytes()).hexdigest()
                if (
                    digest.casefold() != expected_digest.casefold()
                    and not allow_hash_mismatch
                ):
                    raise BundleHashMismatchError(binary_name)
            result[binary_name] = path
        if component == Component.SANGAM_IO:
            result["sangamio.toml"] = _repository_template("sangamio.toml")
            result["sangamio.init"] = _repository_template("sangamio.init")
        elif component == Component.SANGAM_DISCOVERY:
            result["sangam-discovery.init"] = _repository_template(
                "sangam-discovery.init"
            )
        elif component == Component.SANGAM_HEALTH:
            result["sangam-health.init"] = _repository_template(
                "sangam-health.init"
            )
        return result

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
            "kind": kind_match.group(1)
            if kind_match
            else RemoteEntryKind.ABSENT,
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
