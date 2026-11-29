"""Validated in-memory settings with atomic persistence."""

from PyQt5.QtCore import QObject, pyqtSignal

from .model import AppSettings, DEFAULT_SETTINGS, SETTING_FIELDS
from .store import AppSettingsStore


class AppSettingsManager(QObject):
    setting_changed = pyqtSignal(str, object)
    save_failed = pyqtSignal(str)

    def __init__(self, parent=None, store=None):
        super().__init__(parent)
        self._store = store or AppSettingsStore()
        loaded = self._store.load()
        self._values = {}
        for key, definition in SETTING_FIELDS.items():
            default = getattr(DEFAULT_SETTINGS, key)
            try:
                self._values[key] = self._validated(key, loaded.get(key, default))
            except (TypeError, ValueError):
                self._values[key] = default
        self._settings = AppSettings(**self._values)

    @property
    def settings(self) -> AppSettings:
        return self._settings

    def get(self, key: str):
        return self._values[key]

    def set(self, key: str, value):
        updated = dict(self._values)
        updated[key] = self._validated(key, value)
        self.set_many({key: updated[key]})

    def set_many(self, values: dict):
        updated_values = {
            key: self._validated(key, value) for key, value in values.items()
        }
        changes = {
            key: value for key, value in updated_values.items()
            if self._values.get(key) != value
        }
        if not changes:
            return
        updated = dict(self._values)
        updated.update(changes)
        try:
            self._store.save(updated)
        except OSError as error:
            self.save_failed.emit(str(error))
            for key in changes:
                self.setting_changed.emit(key, self._values[key])
            return
        self._values = updated
        self._settings = AppSettings(**updated)
        for key, value in changes.items():
            self.setting_changed.emit(key, value)

    def reset_to_defaults(self, keys):
        self.set_many({key: getattr(DEFAULT_SETTINGS, key) for key in keys})

    @staticmethod
    def _validated(key, value):
        if key not in SETTING_FIELDS:
            raise KeyError(f"Unknown application setting: {key}")
        definition = SETTING_FIELDS[key]
        default = getattr(DEFAULT_SETTINGS, key)
        low = definition.metadata["minimum"]
        high = definition.metadata["maximum"]
        if isinstance(default, bool):
            if not isinstance(value, bool):
                raise ValueError(f"{key} must be a boolean")
            return value
        if isinstance(default, int):
            if isinstance(value, bool) or not isinstance(value, (int, float)):
                raise ValueError(f"{key} must be an integer")
            value = int(value)
        else:
            if isinstance(value, bool) or not isinstance(value, (int, float)):
                raise ValueError(f"{key} must be numeric")
            value = float(value)
        if not low <= value <= high:
            raise ValueError(f"{key} must be between {low} and {high}")
        return value
