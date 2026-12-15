"""Versioned persistence for managed robot identities and assignments."""

import ipaddress
import json
import logging
from pathlib import Path

from PyQt5.QtCore import QStandardPaths

from core.persistence.json_file_store import JsonFileStore

logger = logging.getLogger(__name__)


class RobotStore:
    """Persist robot IPs and their selected controller IDs."""

    SCHEMA_VERSION = 1

    def __init__(self, path: str | Path | None = None):
        if path is None:
            config_dir = QStandardPaths.writableLocation(
                QStandardPaths.AppConfigLocation
            )
            if not config_dir:
                raise OSError("The system did not provide an app config directory")
            path = Path(config_dir) / "robots.json"
        self._file = JsonFileStore(path)

    @property
    def path(self) -> Path:
        return self._file.path

    def load(self) -> dict[str, dict]:
        try:
            data = self._file.load()
        except FileNotFoundError:
            return {}
        except (json.JSONDecodeError, UnicodeDecodeError) as error:
            logger.warning(
                "Managed robot configuration %s is corrupt: %s",
                self.path,
                error,
            )
            fresh = {}
            self.save(fresh)
            return fresh

        try:
            return self._decode(data)
        except (TypeError, ValueError) as error:
            logger.warning(
                "Managed robot configuration %s is invalid: %s",
                self.path,
                error,
            )
            fresh = {}
            self.save(fresh)
            return fresh

    def save(self, robots_data: dict[str, object]):
        robots = {}
        for ip, robot_data in robots_data.items():
            normalized_ip = self._normalize_ip(ip)
            if isinstance(robot_data, dict):
                controller_ids = robot_data.get("controllers", ())
                name = robot_data.get("name", "")
            else:
                controller_ids = robot_data
                name = ""
            if isinstance(controller_ids, str):
                controller_ids = (controller_ids,)
            ids = self._normalize_controller_ids(controller_ids)
            robots[normalized_ip] = {"name": str(name), "controllers": list(ids)}
        self._file.save(
            {"schema_version": self.SCHEMA_VERSION, "robots": robots}
        )

    @classmethod
    def _decode(cls, data) -> dict[str, tuple[str, ...]]:
        if not isinstance(data, dict):
            raise ValueError("root must be an object")
        version = data.get("schema_version")
        if type(version) is not int or version != cls.SCHEMA_VERSION:
            raise ValueError(f"unsupported schema version {version!r}")
        robots = data.get("robots")
        if not isinstance(robots, dict):
            raise ValueError("robots must be an object")

        result = {}
        for ip, entry in robots.items():
            normalized_ip = cls._normalize_ip(ip)
            if not isinstance(entry, dict):
                raise ValueError(f"robot entry for {normalized_ip} must be an object")
            if "controllers" not in entry:
                raise ValueError(
                    f"robot entry for {normalized_ip} is missing controllers"
                )
            name = entry.get("name", "")
            if not isinstance(name, str):
                raise ValueError(f"robot name for {normalized_ip} must be a string")
            result[normalized_ip] = {
                "name": name.strip(),
                "controllers": cls._normalize_controller_ids(entry["controllers"]),
            }
        return result

    @staticmethod
    def _normalize_ip(ip: str) -> str:
        if not isinstance(ip, str):
            raise ValueError("robot IP must be a string")
        try:
            return str(ipaddress.IPv4Address(ip))
        except ipaddress.AddressValueError as error:
            raise ValueError(f"invalid robot IPv4 address {ip!r}") from error

    @staticmethod
    def _normalize_controller_ids(controller_ids) -> tuple[str, ...]:
        if isinstance(controller_ids, str):
            controller_ids = (controller_ids,)
        if not isinstance(controller_ids, (list, tuple, set)):
            raise ValueError("controller IDs must be a list of strings")
        if any(not isinstance(value, str) or not value for value in controller_ids):
            raise ValueError("controller IDs must be non-empty strings")
        return tuple(sorted(set(controller_ids)))
