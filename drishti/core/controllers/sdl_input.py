"""SDL2 device discovery and selected joystick input."""

import ctypes
import logging

from PyQt5.QtCore import QObject, QTimer, pyqtSignal
from core.settings.model import DEFAULT_SETTINGS

from .models import (
    JoystickControl,
    JoystickControlKind,
    JoystickController,
    JoystickHatDirection,
)

logger = logging.getLogger(__name__)


class SDLInput(QObject):
    """Publish hot-plugged SDL2 joysticks and input from selected devices."""

    devices_changed = pyqtSignal(object)
    axes_changed = pyqtSignal(str, object)
    controls_changed = pyqtSignal(str, object)
    error_occurred = pyqtSignal(str)

    MAX_AXES = 32

    def __init__(self, parent=None, sample_interval_ms: int | None = None):
        super().__init__(parent)
        self._sdl = None
        self._selected_device_ids: set[str] = set()
        self._joysticks: dict[str, dict] = {}
        self._last_devices = None
        self._timer = QTimer(self)
        self._timer.setInterval(
            sample_interval_ms or DEFAULT_SETTINGS.joystick_sample_interval_ms
        )
        self._timer.timeout.connect(self._poll_events)

    def start(self):
        if self._sdl is not None:
            return
        try:
            import sdl2 as sdl

            # App already receives focused keyboard events through Qt.
            # SDL is only responsible for joystick discovery and input, so
            # keep its video subsystem out of the process.
            if sdl.SDL_Init(sdl.SDL_INIT_JOYSTICK) < 0:
                raise RuntimeError(self._error(sdl))
            self._sdl = sdl
            self._refresh_devices()
            self._open_selected_joysticks()
            self._timer.start()
        except Exception as error:
            logger.exception("Could not start SDL2 input")
            self.error_occurred.emit(str(error))
            self.stop()

    def set_sample_interval(self, interval_ms: int):
        self._timer.setInterval(interval_ms)

    def stop(self):
        self._timer.stop()
        sdl = self._sdl
        if sdl is None:
            return
        self._close_joysticks()
        sdl.SDL_Quit()
        self._sdl = None

    def select_device(self, device_id: str | None):
        """Compatibility wrapper for callers selecting one joystick."""
        self.select_devices(() if device_id is None else (device_id,))

    def select_devices(self, device_ids):
        selected = {str(device_id) for device_id in device_ids if device_id is not None}
        if selected == self._selected_device_ids:
            return
        self._selected_device_ids = selected
        if self._sdl is None:
            return
        for device_id in set(self._joysticks) - selected:
            self._close_joystick(device_id)
        self._open_selected_joysticks()

    def _poll_events(self):
        sdl = self._sdl
        if sdl is None:
            return
        try:
            event = sdl.SDL_Event()
            devices_changed = False
            while sdl.SDL_PollEvent(ctypes.byref(event)):
                if event.type in (
                    sdl.SDL_JOYDEVICEADDED,
                    sdl.SDL_JOYDEVICEREMOVED,
                ):
                    devices_changed = True
                if event.type == sdl.SDL_JOYDEVICEREMOVED:
                    self._close_joystick(str(event.jdevice.which))

            if devices_changed:
                self._refresh_devices()
                self._open_selected_joysticks()
            self._publish_selected_joystick_states()
        except Exception as error:
            logger.exception("SDL2 input polling failed")
            self.error_occurred.emit(str(error))
            self.stop()

    def _refresh_devices(self):
        sdl = self._sdl
        if sdl is None:
            return

        devices = []
        joystick_count = max(0, sdl.SDL_NumJoysticks())
        for device_index in range(joystick_count):
            joystick_id = self._device_instance_id(device_index)
            if joystick_id is None:
                continue
            name = self._decode(sdl.SDL_JoystickNameForIndex(device_index))
            joystick = sdl.SDL_JoystickOpen(device_index)
            if joystick:
                try:
                    axis_count = max(0, sdl.SDL_JoystickNumAxes(joystick))
                finally:
                    sdl.SDL_JoystickClose(joystick)
            else:
                axis_count = 0
            vendor_id = sdl.SDL_JoystickGetDeviceVendor(device_index) or None
            product_id = sdl.SDL_JoystickGetDeviceProduct(device_index) or None
            get_path = getattr(sdl, "SDL_JoystickPathForIndex", None)
            path = self._decode(get_path(device_index)) if get_path is not None else ""
            stable_identity = path or f"instance-{joystick_id}"
            devices.append(
                JoystickController(
                    f"sdl:joystick:{stable_identity}",
                    name or f"Joystick {joystick_id}",
                    vendor_id,
                    product_id,
                    available_axes=tuple(
                        f"axis_{index}"
                        for index in range(min(axis_count, self.MAX_AXES))
                    ),
                    input_id=str(joystick_id),
                )
            )

        signature = tuple(
            (
                device.id,
                device.name,
                device.vendor_id,
                device.product_id,
                device.available_axes,
                device.input_id,
            )
            for device in devices
        )
        if signature != self._last_devices:
            self._last_devices = signature
            self.devices_changed.emit(tuple(devices))

    def _device_instance_id(self, device_index: int) -> str | None:
        sdl = self._sdl
        if sdl is None or device_index < 0:
            return None
        instance_id = sdl.SDL_JoystickGetDeviceInstanceID(device_index)
        return str(instance_id) if instance_id >= 0 else None

    def _open_selected_joysticks(self):
        sdl = self._sdl
        if sdl is None:
            return
        open_device_ids = set(self._joysticks)
        for selected_id in self._selected_device_ids - open_device_ids:
            try:
                instance_id = int(selected_id)
            except (TypeError, ValueError):
                continue
            device_index = next(
                (
                    index
                    for index in range(max(0, sdl.SDL_NumJoysticks()))
                    if sdl.SDL_JoystickGetDeviceInstanceID(index) == instance_id
                ),
                None,
            )
            if device_index is None:
                continue
            joystick = sdl.SDL_JoystickOpen(device_index)
            if not joystick:
                logger.warning(
                    "Could not open SDL2 joystick %s: %s",
                    selected_id,
                    self._error(sdl),
                )
                continue
            axis_count = max(0, sdl.SDL_JoystickNumAxes(joystick))
            self._joysticks[selected_id] = {
                "joystick": joystick,
                "axes": tuple(
                    f"axis_{index}" for index in range(min(axis_count, self.MAX_AXES))
                ),
                "button_count": max(0, sdl.SDL_JoystickNumButtons(joystick)),
                "hat_count": max(0, sdl.SDL_JoystickNumHats(joystick)),
                "last_axes": None,
                "last_controls": None,
            }

    def _publish_selected_joystick_states(self):
        sdl = self._sdl
        if sdl is None or not self._joysticks:
            return
        sdl.SDL_JoystickUpdate()
        for device_id, state in self._joysticks.items():
            joystick = state["joystick"]
            axes = {
                axis: self._normalize_axis(sdl.SDL_JoystickGetAxis(joystick, index))
                for index, axis in enumerate(state["axes"])
            }
            controls = [
                JoystickControl(JoystickControlKind.BUTTON, index)
                for index in range(state["button_count"])
                if sdl.SDL_JoystickGetButton(joystick, index)
            ]
            for index in range(state["hat_count"]):
                direction = self._hat_direction(
                    sdl, sdl.SDL_JoystickGetHat(joystick, index)
                )
                if direction is not None:
                    controls.append(
                        JoystickControl(JoystickControlKind.HAT, index, direction)
                    )
            controls = tuple(controls)
            if axes != state["last_axes"]:
                state["last_axes"] = axes
                self.axes_changed.emit(device_id, axes)
            if controls != state["last_controls"]:
                state["last_controls"] = controls
                self.controls_changed.emit(device_id, controls)

    def _close_joystick(self, device_id: str):
        state = self._joysticks.pop(device_id, None)
        if state is None:
            return
        if self._sdl is not None:
            self._sdl.SDL_JoystickClose(state["joystick"])
        self.axes_changed.emit(device_id, {})
        self.controls_changed.emit(device_id, ())

    def _close_joysticks(self):
        for device_id in tuple(self._joysticks):
            self._close_joystick(device_id)

    @staticmethod
    def _hat_direction(sdl, value: int) -> JoystickHatDirection | None:
        directions = {
            sdl.SDL_HAT_UP: JoystickHatDirection.UP,
            sdl.SDL_HAT_UP | sdl.SDL_HAT_RIGHT: JoystickHatDirection.UP_RIGHT,
            sdl.SDL_HAT_RIGHT: JoystickHatDirection.RIGHT,
            sdl.SDL_HAT_DOWN | sdl.SDL_HAT_RIGHT: JoystickHatDirection.DOWN_RIGHT,
            sdl.SDL_HAT_DOWN: JoystickHatDirection.DOWN,
            sdl.SDL_HAT_DOWN | sdl.SDL_HAT_LEFT: JoystickHatDirection.DOWN_LEFT,
            sdl.SDL_HAT_LEFT: JoystickHatDirection.LEFT,
            sdl.SDL_HAT_UP | sdl.SDL_HAT_LEFT: JoystickHatDirection.UP_LEFT,
        }
        return directions.get(value)

    @staticmethod
    def _normalize_axis(value: int) -> float:
        divisor = 32768.0 if value < 0 else 32767.0
        return max(-1.0, min(1.0, value / divisor))

    @staticmethod
    def _decode(value) -> str:
        if isinstance(value, bytes):
            return value.decode("utf-8", errors="replace").strip()
        return str(value).strip() if value else ""

    @classmethod
    def _error(cls, sdl) -> str:
        return cls._decode(sdl.SDL_GetError()) or "Error de SDL2 sin descripción"
