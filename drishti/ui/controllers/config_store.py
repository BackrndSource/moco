"""Versioned JSON persistence for controller configuration."""

import json
import logging
import os
import tempfile
from pathlib import Path

from PyQt5.QtCore import QStandardPaths

logger = logging.getLogger(__name__)


class ControllerConfigStore:
    """Read and atomically write controller profiles in the app config folder."""

    SCHEMA_VERSION = 1

    def __init__(self, path: str | Path | None = None):
        if path is None:
            config_dir = QStandardPaths.writableLocation(
                QStandardPaths.AppConfigLocation
            )
            if not config_dir:
                raise OSError("The system did not provide an app config directory")
            path = Path(config_dir) / "controllers.json"
        self.path = Path(path)

    def load(self) -> dict:
        try:
            with self.path.open("r", encoding="utf-8") as config_file:
                data = json.load(config_file)
        except FileNotFoundError:
            return self._empty_config()
        except (json.JSONDecodeError, UnicodeDecodeError) as error:
            try:
                self.path.unlink()
            except OSError as delete_error:
                raise OSError(
                    f"Could not remove corrupt controller config {self.path}"
                ) from delete_error
            logger.warning(
                "Removed corrupt controller configuration %s: %s",
                self.path,
                error,
            )
            fresh_config = self._empty_config()
            try:
                self.save(fresh_config)
            except OSError:
                logger.exception(
                    "Could not create a fresh controller configuration at %s",
                    self.path,
                )
            return fresh_config

        if not isinstance(data, dict):
            raise ValueError(f"Invalid controller config structure: {self.path}")
        version = data.get("schema_version")
        if version != self.SCHEMA_VERSION:
            raise ValueError(
                f"Unsupported controller config schema {version!r} in {self.path}"
            )
        if not isinstance(data.get("controllers", {}), dict):
            raise ValueError(f"Invalid controller profiles in {self.path}")
        if not isinstance(data.get("keyboard_bindings", {}), dict):
            raise ValueError(f"Invalid keyboard bindings in {self.path}")
        if not isinstance(data.get("custom_names", {}), dict):
            raise ValueError(f"Invalid controller names in {self.path}")
        if not all(
            isinstance(profile, dict)
            for profile in data.get("controllers", {}).values()
        ):
            raise ValueError(f"Invalid controller profile entry in {self.path}")
        if not all(
            isinstance(action, str) and isinstance(sequence, str)
            for action, sequence in data.get("keyboard_bindings", {}).items()
        ):
            raise ValueError(f"Invalid keyboard binding entry in {self.path}")
        if not all(
            isinstance(controller_id, str)
            and controller_id
            and isinstance(name, str)
            and name.strip()
            for controller_id, name in data.get("custom_names", {}).items()
        ):
            raise ValueError(f"Invalid custom controller name in {self.path}")
        return data

    def save(self, data: dict):
        payload = dict(data)
        payload["schema_version"] = self.SCHEMA_VERSION
        self.path.parent.mkdir(parents=True, exist_ok=True)
        temp_path = None
        try:
            with tempfile.NamedTemporaryFile(
                "w",
                encoding="utf-8",
                dir=self.path.parent,
                prefix=f"{self.path.name}.",
                suffix=".tmp",
                delete=False,
            ) as config_file:
                temp_path = Path(config_file.name)
                json.dump(payload, config_file, ensure_ascii=False, indent=2)
                config_file.write("\n")
            os.replace(temp_path, self.path)
        except OSError:
            if temp_path is not None:
                temp_path.unlink(missing_ok=True)
            raise

    @classmethod
    def _empty_config(cls) -> dict:
        return {
            "schema_version": cls.SCHEMA_VERSION,
            "controllers": {},
            "keyboard_bindings": {},
            "custom_names": {},
        }
