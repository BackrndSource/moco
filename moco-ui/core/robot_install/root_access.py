"""Prepare persistent root ADB access across USB disconnect/re-enumeration."""

from __future__ import annotations

import time
from pathlib import Path
from typing import Callable

from .adb_client import AdbShellClient
from .compatibility import CompatibilityReport, inspect_robot


class RootAccessManager:
    """Handle only the temporary USB shell handoff and root confirmation."""

    def __init__(
        self,
        client: AdbShellClient,
        helper_template: Path,
        progress: Callable[[str], None],
        cancel_requested: Callable[[], bool],
        save_evidence: Callable[[CompatibilityReport], None],
        inspect: Callable[[], CompatibilityReport],
    ):
        self.client = client
        self.helper_template = Path(helper_template)
        self.progress = progress
        self.cancel_requested = cancel_requested
        self.save_evidence = save_evidence
        self.inspect = inspect

    def obtain(self, force: bool = False) -> CompatibilityReport:
        """Check existing access or install the helper and wait until it is root."""
        if not force:
            self.progress("Comprobando el shell ADB existente sin modificar el arranque.")
            return self.inspect()

        self._wait_for_usb_connection()
        self.client.push(self.helper_template, "/bin/adb_shell", mode=0o755)
        self.progress("adb_shell copiado; eliminando S90robotManager.")
        self.client.run("rm -f /etc/rc.d/S90robotManager")
        self.progress(
            "S90robotManager eliminado; esperando que adb_shell active el acceso root."
        )
        self._wait_for_root_shell()
        self.progress("ADB root confirmado.")
        report = inspect_robot(self.client)
        self.save_evidence(report)
        if not report.is_root:
            raise RuntimeError(
                "adb_shell quedó instalado, pero el robot no devolvió UID 0."
            )
        return report

    def _wait_for_usb_connection(self) -> None:
        attempt = 0
        while True:
            if self.cancel_requested():
                raise RuntimeError("Obtención de root cancelada durante la espera USB.")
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
        """Reconnect across robot re-enumeration until the shell reports UID 0."""
        self.progress("Esperando que adb_shell active el acceso ADB root.")
        attempt = 0
        while True:
            if self.cancel_requested():
                raise RuntimeError(
                    "Preparación ADB cancelada; inicia de nuevo el acceso root "
                    "cuando el robot esté conectado."
                )
            attempt += 1
            self.client.close()
            try:
                self.client.connect(auth_timeout_s=2.0)
                response, _ = self.client.run("echo shell_is_ready; id -u", check=False)
                if "shell_is_ready" in response and response.splitlines()[-1].strip() == "0":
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
