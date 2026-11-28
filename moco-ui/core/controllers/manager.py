"""Hot-plug controller discovery and shared controller registry."""

import logging
import json
from pathlib import Path

from PyQt5.QtCore import QObject, QTimer, pyqtSignal
from PyQt5.QtGui import QKeySequence

from core.settings.model import DEFAULT_SETTINGS
from .motion_ramp import DEFAULT_MOTION_RAMP, MotionRampConfig
from .store import ControllerConfigStore
from .sdl_input import SDLInput
from .models import (
    DEFAULT_KEY_BINDINGS,
    Controller,
    ControllerAction,
    ControllerType,
    JoystickControl,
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
    joystick_controls_changed = pyqtSignal(str, object)
    joystick_input_failed = pyqtSignal(str)

    def __init__(
        self,
        parent=None,
        config_path: str | Path | None = None,
        settings_manager=None,
    ):
        super().__init__(parent)
        self._store = ControllerConfigStore(config_path)
        self._settings_manager = settings_manager
        self._controllers: dict[str, Controller] = {}
        self._custom_names: dict[str, str] = {}
        self._input_controller_ids: set[str] = set()
        self._keyboard_bindings = dict(DEFAULT_KEY_BINDINGS)
        self._configuration_error: str | None = None
        self._configuration_load_failed = False
        try:
            self._load_config(self._store.load())
        except (OSError, ValueError, TypeError) as error:
            logger.exception("Could not load controller configuration")
            self._controllers.clear()
            self._custom_names.clear()
            self._keyboard_bindings = dict(DEFAULT_KEY_BINDINGS)
            self._configuration_error = str(error)
            self._configuration_load_failed = True
            self.configuration_failed.emit(self._configuration_error)

        keyboard = self._controllers.get("system:keyboard")
        if keyboard is None:
            linear, angular = self._default_velocity_limits()
            keyboard = KeyboardController(
                "system:keyboard",
                "Teclado del sistema",
                max_linear_velocity=linear,
                max_angular_velocity=angular,
            )
        keyboard.custom_name = self._custom_names.get(keyboard.id)
        keyboard.connected = True
        self._controllers[keyboard.id] = keyboard
        self._save_config()

        sample_interval = (
            settings_manager.get("joystick_sample_interval_ms")
            if settings_manager is not None
            else DEFAULT_SETTINGS.joystick_sample_interval_ms
        )
        self._sdl_input = SDLInput(self, sample_interval_ms=sample_interval)
        if settings_manager is not None:
            settings_manager.setting_changed.connect(self._on_app_setting_changed)
        self._sdl_input.devices_changed.connect(self._on_sdl_devices_changed)
        self._sdl_input.axes_changed.connect(self._on_joystick_axes_changed)
        self._sdl_input.controls_changed.connect(self._on_joystick_controls_changed)
        self._sdl_input.error_occurred.connect(self.joystick_input_failed)
        self._input_stopped = False
        QTimer.singleShot(0, self._start_sdl_input)

    def _on_app_setting_changed(self, key, value):
        if key == "joystick_sample_interval_ms":
            self._sdl_input.set_sample_interval(value)

    def _default_velocity_limits(self):
        if self._settings_manager is not None:
            return (
                self._settings_manager.get("max_linear_velocity_default"),
                self._settings_manager.get("max_angular_velocity_default"),
            )
        return (
            DEFAULT_SETTINGS.max_linear_velocity_default,
            DEFAULT_SETTINGS.max_angular_velocity_default,
        )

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

    def keyboard_actions_for_key(self, key: int) -> set[ControllerAction]:
        """Return configured single-key actions matching a Qt key value."""
        actions = set()
        for action, binding in self._keyboard_bindings.items():
            try:
                keys = json.loads(binding)
            except json.JSONDecodeError:
                continue
            if not isinstance(keys, list):
                continue
            for key_name in keys:
                if not isinstance(key_name, str):
                    continue
                sequence = QKeySequence(key_name, QKeySequence.PortableText)
                if sequence.count() == 1 and int(sequence[0]) == key:
                    actions.add(action)
                    break
        return actions

    def set_controller_custom_name(self, controller_id: str, name: str):
        controller = self._controllers.get(controller_id)
        if controller is None:
            raise ValueError(f"Unknown controller: {controller_id}")
        if not isinstance(name, str):
            raise ValueError("Controller names must be strings")

        custom_name = name.strip() or None
        if controller.custom_name == custom_name:
            return
        controller.custom_name = custom_name
        if custom_name is None:
            self._custom_names.pop(controller_id, None)
        else:
            self._custom_names[controller_id] = custom_name
        self._save_config()
        self.controllers_changed.emit()

    def set_controller_velocity_limits(
        self, controller_id: str, linear: float, angular: float
    ):
        controller = self._controllers.get(controller_id)
        if controller is None:
            raise ValueError(f"Unknown controller: {controller_id}")
        previous_limits = (
            controller.max_linear_velocity,
            controller.max_angular_velocity,
        )
        controller.set_velocity_limits(linear, angular)
        if previous_limits == (
            controller.max_linear_velocity,
            controller.max_angular_velocity,
        ):
            return
        self._save_config()
        self.controllers_changed.emit()

    def set_controller_motion_ramps(
        self,
        controller_id: str,
        linear: MotionRampConfig,
        angular: MotionRampConfig,
    ):
        controller = self._controllers.get(controller_id)
        if controller is None:
            raise ValueError(f"Unknown controller: {controller_id}")
        previous_ramps = (controller.linear_ramp, controller.angular_ramp)
        controller.set_motion_ramps(linear, angular)
        if previous_ramps == (controller.linear_ramp, controller.angular_ramp):
            return
        self._save_config()
        self.controllers_changed.emit()

    def reset_controller_to_defaults(self, controller_id: str):
        """Restore one controller profile without changing other profiles."""
        controller = self._controllers.get(controller_id)
        if controller is None:
            raise ValueError(f"Unknown controller: {controller_id}")

        linear, angular = self._default_velocity_limits()
        custom_name_changed = controller.custom_name is not None
        limits_changed = (
            controller.max_linear_velocity != linear
            or controller.max_angular_velocity != angular
        )
        ramps_changed = (
            controller.linear_ramp != DEFAULT_MOTION_RAMP
            or controller.angular_ramp != DEFAULT_MOTION_RAMP
        )
        joystick_changed = False
        if isinstance(controller, JoystickController):
            defaults = JoystickController(
                controller.id,
                controller.name,
                controller.vendor_id,
                controller.product_id,
                available_axes=controller.available_axes,
                input_id=controller.input_id,
            )
            joystick_changed = (
                controller.axis_mapping != defaults.axis_mapping
                or controller.inverted_axes
                or controller.action_bindings
            )
        keyboard_bindings_changed = (
            controller.controller_type is ControllerType.KEYBOARD
            and self._keyboard_bindings != DEFAULT_KEY_BINDINGS
        )

        if not any(
            (
                custom_name_changed,
                limits_changed,
                ramps_changed,
                joystick_changed,
                keyboard_bindings_changed,
            )
        ):
            return False

        controller.custom_name = None
        self._custom_names.pop(controller_id, None)
        controller.set_velocity_limits(linear, angular)
        controller.set_motion_ramps(DEFAULT_MOTION_RAMP, DEFAULT_MOTION_RAMP)
        if isinstance(controller, JoystickController):
            controller.set_mapping(defaults.axis_mapping, set())
            controller.set_action_bindings({})
        if controller.controller_type is ControllerType.KEYBOARD:
            self._keyboard_bindings = dict(DEFAULT_KEY_BINDINGS)

        self._save_config()
        self.controllers_changed.emit()
        return True

    def set_joystick_input_enabled(
        self, enabled: bool, controller_id: str | None = None
    ):
        self.set_joystick_inputs_enabled(
            (controller_id,) if enabled and controller_id else ()
        )

    def set_joystick_inputs_enabled(self, controller_ids):
        selected = set(controller_ids)
        self._input_controller_ids = {
            controller_id
            for controller_id in selected
            if isinstance(self._controllers.get(controller_id), JoystickController)
            and self._controllers[controller_id].connected
        }
        self._sync_joystick_input()

    def _apply_devices(self, devices: dict[str, Controller]):
        devices = self._reuse_disconnected_ids(devices)
        changed = False
        profile_created = False
        discovered_ids = set(devices)
        for controller_id, data in devices.items():
            if not isinstance(data, JoystickController):
                raise ValueError(f"SDL reported a non-joystick device: {controller_id}")
            controller = self._controllers.get(controller_id)
            if controller is None:
                controller = self._create_controller(data)
                self._controllers[controller_id] = controller
                profile_created = True
            elif not isinstance(controller, JoystickController):
                raise ValueError(f"Controller ID is already in use: {controller_id}")

            was_connected = controller.connected
            device_changed = controller.update_device(
                data.name,
                data.vendor_id,
                data.product_id,
                data.available_axes,
                data.input_id,
            )
            changed = device_changed or changed
            if not was_connected:
                self.controller_connected.emit(controller)

        for controller_id, controller in self._controllers.items():
            if (
                isinstance(controller, JoystickController)
                and controller.connected
                and controller_id not in discovered_ids
            ):
                controller.connected = False
                changed = True
                self.controller_disconnected.emit(controller)

        self._sync_joystick_input()
        if profile_created:
            self._save_config()
        if changed:
            self.controllers_changed.emit()

    def set_keyboard_binding(self, action: ControllerAction, key_binding: str):
        if not isinstance(action, ControllerAction):
            raise ValueError(f"Unknown keyboard action: {action!r}")
        if not isinstance(key_binding, str):
            raise ValueError("Keyboard bindings must be JSON strings")
        try:
            keys = json.loads(key_binding)
        except json.JSONDecodeError as error:
            raise ValueError("Keyboard bindings must be JSON arrays") from error
        if not isinstance(keys, list) or any(not isinstance(key, str) for key in keys):
            raise ValueError("Keyboard bindings must contain a list of key names")
        self._keyboard_bindings[action] = json.dumps(keys, ensure_ascii=False)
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

    def set_joystick_action_binding(
        self,
        controller_id: str,
        action: ControllerAction,
        controls: (
            tuple[JoystickControl, ...] | list[JoystickControl] | JoystickControl | None
        ),
    ):
        controller = self._controllers.get(controller_id)
        if not isinstance(controller, JoystickController):
            raise ValueError(f"Not a known joystick controller: {controller_id}")
        action = ControllerAction(action)
        bindings = dict(controller.action_bindings)
        if controls is None:
            bindings.pop(action, None)
        else:
            if isinstance(controls, JoystickControl):
                controls = (controls,)
            else:
                controls = tuple(controls)
            if not controls or any(
                not isinstance(control, JoystickControl) for control in controls
            ):
                raise ValueError("Joystick bindings must contain joystick controls")
            if len(set(controls)) != len(controls):
                raise ValueError("A joystick action cannot repeat a control")
            duplicate = next(
                (
                    bound_action
                    for bound_action, bound_control in bindings.items()
                    if bound_action != action
                    and set(bound_control).intersection(controls)
                ),
                None,
            )
            if duplicate is not None:
                raise ValueError(
                    f"Joystick control is already assigned to {duplicate.value}"
                )
            bindings[action] = controls
        controller.set_action_bindings(bindings)
        self._save_config()

    def stop(self):
        self._input_stopped = True
        self._sdl_input.stop()

    def _start_sdl_input(self):
        if not self._input_stopped:
            self._sdl_input.start()

    def _create_controller(self, data: JoystickController) -> JoystickController:
        linear, angular = self._default_velocity_limits()
        controller = JoystickController(
            data.id,
            data.name,
            data.vendor_id,
            data.product_id,
            available_axes=data.available_axes,
            input_id=data.input_id,
            max_linear_velocity=linear,
            max_angular_velocity=angular,
        )
        controller.custom_name = self._custom_names.get(controller.id)
        return controller

    def _sync_joystick_input(self):
        input_ids = {
            controller.input_id
            for controller_id in self._input_controller_ids
            if isinstance(
                controller := self._controllers.get(controller_id), JoystickController
            )
            and controller.connected
            and controller.input_id is not None
        }
        self._sdl_input.select_devices(input_ids)

    def _reuse_disconnected_ids(
        self, devices: dict[str, Controller]
    ) -> dict[str, Controller]:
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
                and not controller.connected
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
            preferred_ids = self._input_controller_ids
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
            device.id = existing_id
            devices[existing_id] = device
        return devices

    @staticmethod
    def _same_identity(
        existing: Controller,
        discovered: Controller,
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
            devices_by_id = {device.id: device for device in devices}
            if len(devices_by_id) != len(devices):
                raise ValueError("SDL reported duplicate controller IDs")
            self._apply_devices(devices_by_id)
        except Exception as error:
            logger.exception("Could not update the SDL controller registry")
            self.joystick_input_failed.emit(str(error))

    def _on_joystick_axes_changed(self, input_id: str, axes: dict):
        selected = self._selected_joystick(input_id)
        if selected is not None:
            self.joystick_axes_changed.emit(selected.id, axes)

    def _on_joystick_controls_changed(
        self, input_id: str, controls: tuple[JoystickControl, ...]
    ):
        selected = self._selected_joystick(input_id)
        if selected is not None:
            self.joystick_controls_changed.emit(selected.id, controls)

    def _selected_joystick(self, input_id: str) -> JoystickController | None:
        return next(
            (
                controller
                for controller_id in self._input_controller_ids
                if isinstance(
                    controller := self._controllers.get(controller_id),
                    JoystickController,
                )
                and controller.connected
                and controller.input_id == input_id
            ),
            None,
        )

    def _load_config(self, config: dict):
        self._custom_names = {
            controller_id: name.strip()
            for controller_id, name in config.get("custom_names", {}).items()
        }
        bindings = config.get("keyboard_bindings", {})
        for action in ControllerAction:
            value = bindings.get(action.value)
            if isinstance(value, str):
                try:
                    keys = json.loads(value)
                except json.JSONDecodeError:
                    continue
                if isinstance(keys, list) and all(isinstance(key, str) for key in keys):
                    self._keyboard_bindings[action] = json.dumps(
                        keys, ensure_ascii=False
                    )

        for controller_id, profile in config.get("controllers", {}).items():
            if not controller_id:
                raise ValueError("Controller profile IDs cannot be empty")
            try:
                controller_type = ControllerType(profile["type"])
            except (KeyError, ValueError) as error:
                raise ValueError(
                    f"Invalid controller type in profile {controller_id!r}"
                ) from error
            if controller_type is ControllerType.KEYBOARD:
                if controller_id != "system:keyboard":
                    raise ValueError("Keyboard profile uses an invalid controller ID")
                linear, angular = self._default_velocity_limits()
                linear_ramp, angular_ramp = self._motion_ramps_from_config(profile)
                controller = KeyboardController(
                    controller_id,
                    "Teclado del sistema",
                    max_linear_velocity=profile.get(
                        "max_linear_velocity", linear
                    ),
                    max_angular_velocity=profile.get(
                        "max_angular_velocity", angular
                    ),
                    linear_ramp=linear_ramp,
                    angular_ramp=angular_ramp,
                )
                controller.custom_name = self._custom_names.get(controller_id)
                self._controllers[controller_id] = controller
                continue
            name = profile.get("name") or controller_id
            if not isinstance(name, str):
                raise ValueError(
                    f"Invalid controller name in profile {controller_id!r}"
                )
            vendor_id = profile.get("vendor_id")
            product_id = profile.get("product_id")
            if not self._is_usb_id(vendor_id) or not self._is_usb_id(product_id):
                raise ValueError(f"Invalid USB IDs in profile {controller_id!r}")
            action_bindings = profile.get("action_bindings", {})
            if not isinstance(action_bindings, dict):
                raise ValueError(
                    f"Invalid joystick action bindings in profile {controller_id!r}"
                )
            linear_ramp, angular_ramp = self._motion_ramps_from_config(profile)
            controller = JoystickController(
                controller_id,
                name,
                vendor_id,
                product_id,
                profile.get("axis_mapping"),
                set(profile.get("inverted_axes", [])),
                action_bindings={
                    ControllerAction(action): tuple(
                        JoystickControl.from_config(control)
                        for control in (
                            controls if isinstance(controls, list) else [controls]
                        )
                    )
                    for action, controls in action_bindings.items()
                },
                max_linear_velocity=profile.get(
                    "max_linear_velocity", self._default_velocity_limits()[0]
                ),
                max_angular_velocity=profile.get(
                    "max_angular_velocity", self._default_velocity_limits()[1]
                ),
                linear_ramp=linear_ramp,
                angular_ramp=angular_ramp,
            )
            controller.custom_name = self._custom_names.get(controller_id)
            self._controllers[controller_id] = controller

    @staticmethod
    def _motion_ramps_from_config(profile):
        ramps = profile.get("motion_ramps", {})
        if not isinstance(ramps, dict):
            raise ValueError("Controller motion ramps must be an object")
        return (
            MotionRampConfig.from_config(ramps.get("linear")),
            MotionRampConfig.from_config(ramps.get("angular")),
        )

    @staticmethod
    def _is_usb_id(value) -> bool:
        return value is None or (
            isinstance(value, int)
            and not isinstance(value, bool)
            and 0 <= value <= 0xFFFF
        )

    def _save_config(self):
        if self._configuration_load_failed:
            self.configuration_failed.emit(
                "No se sobrescribió un archivo de configuración que no se pudo cargar."
            )
            return
        controllers = {}
        for controller in self._controllers.values():
            profile = {
                "type": controller.controller_type.value,
                "name": controller.name,
                "vendor_id": controller.vendor_id,
                "product_id": controller.product_id,
                "max_linear_velocity": controller.max_linear_velocity,
                "max_angular_velocity": controller.max_angular_velocity,
                "motion_ramps": {
                    "linear": controller.linear_ramp.to_config(),
                    "angular": controller.angular_ramp.to_config(),
                },
            }
            if isinstance(controller, JoystickController):
                profile["axis_mapping"] = controller.axis_mapping
                profile["inverted_axes"] = sorted(controller.inverted_axes)
                profile["action_bindings"] = {
                    action.value: [control.to_config() for control in controls]
                    for action, controls in controller.action_bindings.items()
                }
            controllers[controller.id] = profile

        config = {
            "schema_version": self._store.SCHEMA_VERSION,
            "controllers": controllers,
            "custom_names": dict(self._custom_names),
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
