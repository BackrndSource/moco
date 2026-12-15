"""Query or stop the optional local Android Debug Bridge server."""

from __future__ import annotations

import shutil
import socket
import subprocess


class LocalAdbServer:
    """Communicate with the host ADB server without opening a robot session."""

    HOST = "127.0.0.1"
    PORT = 5037

    @classmethod
    def status(cls) -> dict:
        adb = shutil.which("adb") or shutil.which("adb.exe")
        devices = []
        try:
            connection = socket.create_connection((cls.HOST, cls.PORT), timeout=0.4)
        except OSError:
            running = False
        else:
            running = True
            try:
                with connection:
                    connection.settimeout(1.0)
                    request = b"host:devices"
                    connection.sendall(f"{len(request):04X}".encode("ascii") + request)
                    response = cls._recv_exact(connection, 4)
                    if response == b"OKAY":
                        size = int(cls._recv_exact(connection, 4), 16)
                        payload = cls._recv_exact(connection, size).decode(
                            "utf-8", errors="replace"
                        )
                        devices = [
                            {
                                "serial": parts[0],
                                "state": parts[1] if len(parts) > 1 else "unknown",
                            }
                            for line in payload.splitlines()
                            if (parts := line.split("\t")) and parts[0].strip()
                        ]
                    else:
                        devices = [cls._unreadable_server()]
            except (OSError, ValueError, TimeoutError):
                # Fail closed: an unreadable active server must still block USB use.
                devices = [cls._unreadable_server()]
        return {
            "running": running,
            "adb_available": bool(adb),
            "adb_path": adb,
            "devices": devices,
        }

    @staticmethod
    def _recv_exact(connection: socket.socket, size: int) -> bytes:
        chunks = bytearray()
        while len(chunks) < size:
            chunk = connection.recv(size - len(chunks))
            if not chunk:
                raise OSError("El servidor ADB cerró la conexión inesperadamente.")
            chunks.extend(chunk)
        return bytes(chunks)

    @staticmethod
    def _unreadable_server() -> dict[str, str]:
        return {"serial": "Servidor ADB", "state": "no se pudo consultar"}

    @staticmethod
    def stop() -> str:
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
