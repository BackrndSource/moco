"""Hot-plug controller discovery and shared controller registry."""

import logging
from pathlib import Path

from PyQt5.QtCore import QObject, QTimer, pyqtSignal

from .config_store import ControllerConfigStore
from .discovery import DiscoveredController
from .sdl_input import SDLInput
from .models import (
    DEFAULT_KEY_BINDINGS,
    Controller,
    ControllerAction,
    ControllerType,
    JoystickController,
    KeyboardController,
)

logger = logging.getLogger(__name__)


class ControllerManager(QObject):
    """Own the SDL2 device registry and shared controller configuration."""

    controllers_changed = pyqtSignal()
    controller_connected = pyqtSignal(object)
    controller_disconnected = pyqtSignal(object)
    configuration_failed = pyqtSignal(str)
    joystick_axes_changed = pyqtSignal(str, object)
    joystick_buttons_changed = pyqtSignal(str, object)
    joystick_input_failed = pyqtSignal(str)

    def __init__(
        self,
        parent=None,
        config_path: str | Path | None = None,
    ):
        super().__init__(parent)
        self._store = ControllerConfigStore(config_path)
        self._controllers: dict[str, Controller] = {}
        self._input_controller_id: str | None = None
        self._keyboard_bindings = {
            action: sequence for action, sequence in DEFAULT_KEY_BINDINGS.items()
        }
        self._configuration_error = None
        self._configuration_load_failed = False
        self._loaded_config = ControllerConfigStore._empty_config()
        try:
            self._load_config(self._store.load())
        except (OSError, ValueError, TypeError) as error:
            logger.exception("Could not load controller configuration")
            self._controllers.clear()
            self._keyboard_bindings = dict(DEFAULT_KEY_BINDINGS)
            self._loaded_config = ControllerConfigStore._empty_config()
            self._configuration_error = str(error)
            self._configuration_load_failed = True
            self.configuration_failed.emit(self._configuration_error)

        self._sdl_input = SDLInput(self)
        self._sdl_input.devices_changed.connect(self._on_sdl_devices_changed)
        self._sdl_input.axes_changed.connect(self._on_joystick_axes_changed)
        self._sdl_input.buttons_changed.connect(
            self._on_joystick_buttons_changed
        )
        self._sdl_input.error_occurred.connect(self.joystick_input_failed)
        self._input_stopped = False
        QTimer.singleShot(0, self._start_sdl_input)

    @property
    def controllers(self) -> tuple[Controller, ...]:
        """Return the shared typed registry, including known offline devices."""
        return tuple(self._controllers.values())

    @property
    def keyboard_bindings(self) -> dict[ControllerAction, str]:
        return dict(self._keyboard_bindings)

    @property
    def configuration_error(self) -> str | None:
        return self._configuration_error

    def get_controller(self, controller_id: str) -> Controller | None:
        return self._controllers.get(controller_id)

    def set_joystick_input_enabled(
        self, enabled: bool, controller_id: str | None = None
    ):
        self._input_controller_id = controller_id if enabled else None
        controller = self._controllers.get(self._input_controller_id)
        input_id = (
            controller.input_id
            if isinstance(controller, JoystickController) and controller.connected
            else None
        )
        self._sdl_input.select_device(input_id if enabled else None)

    def _apply_discovered_devices(self, devices: dict[str, DiscoveredController]):
        devices = self._reuse_disconnected_ids(devices)
        changed = False
        discovered_ids = set(devices)
        for controller_id, data in devices.items():
            controller = self._controllers.get(controller_id)
            if controller is None:
                controller = self._create_controller(controller_id, data)
                controller.update_device(
                    data.name,
                    data.vendor_id,
                    data.product_id,
                    data.available_axes,
                    data.input_id,
                )
                self._controllers[controller_id] = controller
                changed = True
                self.controller_connected.emit(controller)
            elif controller.controller_type is not data.controller_type:
                controller.connected = False
                self.controller_disconnected.emit(controller)
                controller = self._create_controller(controller_id, data)
                controller.update_device(
                    data.name,
                    data.vendor_id,
                    data.product_id,
                    data.available_axes,
                    data.input_id,
                )
                self._controllers[controller_id] = controller
                changed = True
                self.controller_connected.emit(controller)
            else:
                was_connected = controller.connected
                device_changed = controller.update_device(
                    data.name,
                    data.vendor_id,
                    data.product_id,
                    data.available_axes,
                    data.input_id,
                )
                changed = device_changed or changed
                if device_changed and not was_connected:
                    self.controller_connected.emit(controller)

        for controller_id, controller in self._controllers.items():
            if controller.connected and controller_id not in discovered_ids:
                controller.connected = False
                changed = True
                self.controller_disconnected.emit(controller)

        self._sync_joystick_input()
        if changed:
            self.controllers_changed.emit()

    def set_keyboard_binding(self, action: ControllerAction, key_sequence: str):
        self._keyboard_bindings[action] = key_sequence
        self._save_config()

    def set_joystick_mapping(
        self,
        controller_id: str,
        axis_mapping: dict[str, str | None],
        inverted_axes: set[str],
    ):
        controller = self._controllers.get(controller_id)
        if not isinstance(controller, JoystickController):
            raise ValueError(f"Not a known joystick controller: {controller_id}")
        controller.set_mapping(axis_mapping, inverted_axes)
        self._save_config()
        self.controllers_changed.emit()

    def stop(self):
        self._input_stopped = True
        self._sdl_input.stop()

    def _start_sdl_input(self):
        if not self._input_stopped:
            self._sdl_input.start()

    def _create_controller(
        self, controller_id: str, data: DiscoveredController
    ) -> Controller:
        controller_type = data.controller_type
        if controller_type is ControllerType.KEYBOARD:
            return KeyboardController(
                controller_id,
                data.name,
                data.vendor_id,
                data.product_id,
                data.input_id,
            )
        profile = self._profile(controller_id)
        return JoystickController(
            controller_id,
            data.name,
            data.vendor_id,
            data.product_id,
            profile.get("axis_mapping"),
            set(profile.get("inverted_axes", [])),
            data.available_axes,
            data.input_id,
        )

    def _sync_joystick_input(self):
        input_controller = self._controllers.get(self._input_controller_id)
        input_id = (
            input_controller.input_id
            if isinstance(input_controller, JoystickController)
            and input_controller.connected
            else None
        )
        self._sdl_input.select_device(input_id)

    def _reuse_disconnected_ids(
        self, devices: dict[str, DiscoveredController]
    ) -> dict[str, DiscoveredController]:
        replacements = {}
        used_existing_ids = set()
        for controller_id, device in devices.items():
            if (
                controller_id in self._controllers
                or device.controller_type is not ControllerType.JOYSTICK
            ):
                continue
            candidates = [
                controller
                for controller in self._controllers.values()
                if isinstance(controller, JoystickController)
                and controller.id not in used_existing_ids
                and self._same_identity(controller, device)
            ]
            if device.input_id:
                input_matches = [
                    controller
                    for controller in candidates
                    if controller.input_id == device.input_id
                ]
                if len(input_matches) == 1:
                    candidates = input_matches
            preferred_ids = {
                self._input_controller_id,
            }
            preferred = [
                controller
                for controller in candidates
                if controller.id in preferred_ids
            ]
            if len(preferred) == 1:
                candidates = preferred
            if len(candidates) != 1:
                continue

            similar_incoming = [
                candidate_id
                for candidate_id, candidate in devices.items()
                if candidate_id not in self._controllers
                and self._same_identity(device, candidate)
            ]
            if len(similar_incoming) != 1:
                continue
            existing_id = candidates[0].id
            replacements[controller_id] = existing_id
            used_existing_ids.add(existing_id)

        for incoming_id, existing_id in replacements.items():
            device = devices.pop(incoming_id)
            devices[existing_id] = DiscoveredController(
                existing_id,
                device.controller_type,
                device.name,
                device.vendor_id,
                device.product_id,
                device.available_axes,
                device.input_id,
            )
        return devices

    @staticmethod
    def _same_identity(
        existing: Controller | DiscoveredController,
        discovered: DiscoveredController,
    ) -> bool:
        return (
            existing.controller_type is discovered.controller_type
            and existing.name.casefold() == discovered.name.casefold()
            and (
                existing.vendor_id is None
                or discovered.vendor_id is None
                or existing.vendor_id == discovered.vendor_id
            )
            and (
                existing.product_id is None
                or discovered.product_id is None
                or existing.product_id == discovered.product_id
            )
        )

    def _on_sdl_devices_changed(self, devices):
        try:
            self._apply_discovered_devices(
                {device.controller_id: device for device in devices}
            )
        except Exception as error:
            logger.exception("Could not update the SDL controller registry")
            self.joystick_input_failed.emit(str(error))

    def _on_joystick_axes_changed(self, input_id: str, axes: dict):
        selected = self._controllers.get(self._input_controller_id)
        if (
            isinstance(selected, JoystickController)
            and selected.connected
            and selected.input_id == input_id
        ):
            self.joystick_axes_changed.emit(selected.id, axes)

    def _on_joystick_buttons_changed(self, input_id: str, buttons: tuple[int, ...]):
        selected = self._controllers.get(self._input_controller_id)
        if (
            isinstance(selected, JoystickController)
            and selected.connected
            and selected.input_id == input_id
        ):
            self.joystick_buttons_changed.emit(selected.id, buttons)

    def _load_config(self, config: dict):
        self._loaded_config = config
        bindings = config.get("keyboard_bindings", {})
        for action in ControllerAction:
            value = bindings.get(action.value)
            if isinstance(value, str):
                self._keyboard_bindings[action] = value

        for controller_id, profile in config.get("controllers", {}).items():
            try:
                controller_type = ControllerType(profile["type"])
            except (KeyError, ValueError) as error:
                raise ValueError(
                    f"Invalid controller type in profile {controller_id!r}"
                ) from error
            if controller_type is ControllerType.KEYBOARD:
                continue
            data = {
                "name": profile.get("name") or controller_id,
                "vendor_id": profile.get("vendor_id"),
                "product_id": profile.get("product_id"),
            }
            discovered = DiscoveredController(
                controller_id,
                controller_type,
                data["name"],
                data["vendor_id"],
                data["product_id"],
            )
            controller = self._create_controller(controller_id, discovered)
            self._controllers[controller_id] = controller

    def _profile(self, controller_id: str) -> dict:
        return self._loaded_config.get("controllers", {}).get(controller_id, {})

    def _save_config(self):
        if self._configuration_load_failed:
            self.configuration_failed.emit(
                "No se sobrescribió un archivo de configuración que no se pudo cargar."
            )
            return
        controllers = {}
        for controller in self._controllers.values():
            if not isinstance(controller, JoystickController):
                continue
            profile = {
                "type": controller.controller_type.value,
                "name": controller.name,
                "vendor_id": controller.vendor_id,
                "product_id": controller.product_id,
            }
            profile["axis_mapping"] = controller.axis_mapping
            profile["inverted_axes"] = sorted(controller.inverted_axes)
            controllers[controller.id] = profile

        config = {
            "schema_version": self._store.SCHEMA_VERSION,
            "controllers": controllers,
            "keyboard_bindings": {
                action.value: sequence
                for action, sequence in self._keyboard_bindings.items()
            },
        }
        try:
            self._store.save(config)
            self._configuration_error = None
        except OSError as error:
            logger.exception("Could not save controller configuration")
            self._configuration_error = str(error)
            self.configuration_failed.emit(self._configuration_error)
