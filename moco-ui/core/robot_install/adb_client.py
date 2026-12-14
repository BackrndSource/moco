"""Thin synchronous wrapper around adb-shell's USB transport."""

from __future__ import annotations

import ctypes
import os
import platform
import re
import shlex
import stat
import time
from pathlib import Path


class AdbShellError(RuntimeError):
    """An ADB connection, shell, or file transfer failed."""


_LIBUSB_HANDLE = None


class AdbShellClient:
    """Connect directly to a USB ADB device without the platform-tools CLI."""

    _EXIT_MARKER = "__MOCO_ADB_EXIT__="

    def __init__(self, key_directory: Path, serial: str | None = None):
        self.key_directory = Path(key_directory)
        self.key_path = self.key_directory / "adbkey"
        self.serial = serial.strip() if serial and serial.strip() else None
        self._device = None

    @staticmethod
    def _usb_library():
        global _LIBUSB_HANDLE
        try:
            import usb1
            from libusb_package import get_library_path

            if _LIBUSB_HANDLE is None:
                bundled_libusb = get_library_path()
                if bundled_libusb is None:
                    raise AdbShellError(
                        "El bundle portable no contiene la biblioteca nativa libusb. "
                        "Reconstruye MOCO-ui con las dependencias completas."
                    )
                loader = (
                    ctypes.WinDLL if platform.system() == "Windows" else ctypes.CDLL
                )
                _LIBUSB_HANDLE = loader(
                    str(bundled_libusb), use_errno=True, use_last_error=True
                )
                if not usb1.loadLibrary(_LIBUSB_HANDLE):
                    _LIBUSB_HANDLE = None
                    raise AdbShellError(
                        "libusb ya estaba inicializada con otra biblioteca. "
                        "Reinicia MOCO-ui para abrir ADB USB."
                    )
            return usb1
        except ImportError as error:
            raise AdbShellError(
                "Faltan usb1 o la biblioteca USB local incluida con MOCO-ui."
            ) from error

    @staticmethod
    def _library_types():
        try:
            AdbShellClient._usb_library()

            from adb_shell.adb_device import AdbDeviceUsb
            from adb_shell.auth.keygen import keygen
            from adb_shell.auth.sign_pythonrsa import PythonRSASigner
        except ImportError as error:
            raise AdbShellError(
                "Faltan adb-shell o la biblioteca USB local incluida con MOCO-ui. "
                "Usa el bundle portable o instala las dependencias de desarrollo."
            ) from error
        return AdbDeviceUsb, keygen, PythonRSASigner

    @staticmethod
    def usb_adb_device_present() -> bool:
        """Detect ADB USB interfaces without authenticating or running shell commands."""
        usb1 = AdbShellClient._usb_library()

        context = usb1.USBContext()
        try:
            for device in context.getDeviceList(skip_on_error=True):
                try:
                    for configuration in device.iterConfigurations():
                        for interface in configuration:
                            for setting in interface:
                                if (
                                    setting.getClass() == 0xFF
                                    and setting.getSubClass() == 0x42
                                    and setting.getProtocol() == 0x01
                                ):
                                    return True
                except Exception:
                    continue
            return False
        finally:
            context.close()

    def _signer(self):
        _device_class, keygen, signer_class = self._library_types()
        public_key = self.key_path.with_name(self.key_path.name + ".pub")
        self.key_directory.mkdir(parents=True, exist_ok=True)
        if not self.key_path.is_file() or not public_key.is_file():
            keygen(str(self.key_path))
            if os.name != "nt":
                self.key_path.chmod(stat.S_IRUSR | stat.S_IWUSR)
        return signer_class.FromRSAKeyPath(str(self.key_path))

    def connect(self, auth_timeout_s: float = 8.0) -> None:
        if self._device is not None and self._device.available:
            return
        device = None
        try:
            device_class, _keygen, _signer_class = self._library_types()
            device = device_class(
                serial=self.serial,
                default_transport_timeout_s=8.0,
            )
            connected = device.connect(
                rsa_keys=[self._signer()],
                auth_timeout_s=auth_timeout_s,
                read_timeout_s=10.0,
            )
        except Exception as error:  # libusb exposes platform-specific exceptions
            if device is not None:
                try:
                    device.close()
                except Exception:
                    pass
            detail = str(error)
            if "LIBUSB_ERROR_ACCESS" in detail or getattr(error, "value", None) == -3:
                system = platform.system()
                if system == "Linux":
                    guidance = (
                        "Linux denegó el acceso al dispositivo USB. Añade una regla udev "
                        "para el VID/PID del robot y reinicia la sesión de MOCO-ui."
                    )
                elif system == "Windows":
                    guidance = (
                        "Como adb.exe sí funciona, probablemente su servidor mantiene "
                        "ocupada la interfaz USB que MOCO-ui intenta abrir con libusb. "
                        "Usa el botón «Detener servidor ADB local» en la sección de conexión "
                        "de esta pestaña y vuelve a comprobar. No cambies el "
                        "controlador si ADB de Windows ya funciona. Si persiste incluso "
                        "con el servidor parado, revisa que el driver exponga la interfaz "
                        "ADB a libusb (WinUSB/libusbK)."
                    )
                else:
                    guidance = (
                        "macOS denegó el acceso USB o la interfaz está ocupada. Cierra "
                        "otras herramientas ADB y reinicia MOCO-ui."
                    )
                raise AdbShellError(
                    f"LIBUSB_ERROR_ACCESS (-3): {guidance} Detalle: {detail}"
                ) from error
            raise AdbShellError(
                "No se pudo abrir la conexión ADB USB. Comprueba el cable, que el "
                "robot esté en modo ADB, los permisos USB locales y, en Windows, "
                "el controlador USB. "
                f"Detalle: {error}"
            ) from error
        if not connected:
            try:
                device.close()
            except Exception:
                pass
            raise AdbShellError(
                "El robot no aceptó la conexión ADB. Confirma la clave RSA en el "
                "robot o vuelve a preparar el acceso ADB root."
            )
        self._device = device

    def run(self, command: str, check: bool = True) -> tuple[str, int]:
        if self._device is None or not self._device.available:
            self.connect()
        wrapped = (
            f"{command}\n"
            f"__moco_adb_status=$?\n"
            f"printf '\\n{self._EXIT_MARKER}%s\\n' \"$__moco_adb_status\""
        )
        try:
            response = self._device.shell(wrapped, timeout_s=30.0)
        except Exception as error:
            raise AdbShellError(f"Falló el comando ADB remoto: {error}") from error
        if not isinstance(response, str):
            response = response.decode("utf-8", errors="replace")
        match = re.search(re.escape(self._EXIT_MARKER) + r"(-?\d+)\s*$", response)
        if match is None:
            raise AdbShellError(
                "La respuesta ADB no incluyó el código de salida esperado. "
                f"Respuesta: {response[-500:]}"
            )
        output = response[: match.start()].rstrip()
        status = int(match.group(1))
        if check and status != 0:
            raise AdbShellError(
                f"El robot devolvió código {status} al ejecutar {command!r}. "
                f"Salida: {output[-500:]}"
            )
        return output, status

    def push(self, local_path: Path, remote_path: str, mode: int = 0o644) -> None:
        local_path = Path(local_path)
        if not local_path.is_file():
            raise AdbShellError(f"No existe el archivo local: {local_path}")
        if self._device is None or not self._device.available:
            self.connect()
        remote_mode = stat.S_IFREG | mode
        try:
            self._device.push(
                str(local_path),
                remote_path,
                st_mode=remote_mode,
                mtime=int(local_path.stat().st_mtime or time.time()),
                read_timeout_s=60.0,
            )
        except Exception as error:
            raise AdbShellError(
                f"No se pudo copiar {local_path.name} al robot: {error}"
            ) from error

    def pull(self, remote_path: str, local_path: Path) -> None:
        if self._device is None or not self._device.available:
            self.connect()
        local_path = Path(local_path)
        local_path.parent.mkdir(parents=True, exist_ok=True)
        try:
            self._device.pull(remote_path, str(local_path), read_timeout_s=60.0)
        except Exception as error:
            raise AdbShellError(
                f"No se pudo guardar la copia de {remote_path}: {error}"
            ) from error

    def close(self) -> None:
        device, self._device = self._device, None
        if device is not None:
            try:
                device.close()
            except Exception:
                pass

    @staticmethod
    def quote(value: str) -> str:
        """Quote one argument for the robot's POSIX shell."""
        return shlex.quote(value)
