"""Versioned persistence for general application settings."""

import json
import logging
from pathlib import Path

from PyQt5.QtCore import QStandardPaths

from core.persistence.json_file_store import JsonFileStore

logger = logging.getLogger(__name__)


class AppSettingsStore:
    SCHEMA_VERSION = 1

    def __init__(self, path: str | Path | None = None):
        if path is None:
            config_dir = QStandardPaths.writableLocation(
                QStandardPaths.AppConfigLocation
            )
            if not config_dir:
                raise OSError("The system did not provide an app config directory")
            path = Path(config_dir) / "settings.json"
        self._file = JsonFileStore(path)

    def load(self) -> dict:
        try:
            data = self._file.load()
        except FileNotFoundError:
            return {}
        except (json.JSONDecodeError, UnicodeDecodeError) as error:
            logger.warning("Ignoring corrupt application settings: %s", error)
            return {}
        if (
            not isinstance(data, dict)
            or data.get("schema_version") != self.SCHEMA_VERSION
        ):
            logger.warning("Unsupported application settings file; using defaults")
            return {}
        values = data.get("values", {})
        if not isinstance(values, dict):
            return {}
        return values

    def save(self, values: dict):
        self._file.save({"schema_version": self.SCHEMA_VERSION, "values": values})
