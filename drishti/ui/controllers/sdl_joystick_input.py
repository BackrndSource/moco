"""SDL2 joystick input polled on the Qt event-loop thread."""

import ctypes
import logging

from PyQt5.QtCore import QObject, QTimer, pyqtSignal

from .discovery import DiscoveredController
from .models import ControllerType

logger = logging.getLogger(__name__)


class SDLJoystickInput(QObject):
    """Own SDL's joystick subsystem and publish input from one selected device."""

    devices_changed = pyqtSignal(object)
    axes_changed = pyqtSignal(str, object)
    buttons_changed = pyqtSignal(str, object)
    status_changed = pyqtSignal(str, str, str)
    error_occurred = pyqtSignal(str)

    SAMPLE_INTERVAL_MS = 10
    AXES = tuple(f"axis_{index}" for index in range(32))

    def __init__(self, parent=None):
        super().__init__(parent)
        self._sdl2 = None
        self._sdl_flags = 0
        self._scan_requested = False
        self._selected_device_id: str | None = None
        self._input_enabled = False
        self._device_indices: dict[str, int] = {}
        self._device_names: dict[str, str] = {}
        self._requested_device_id = None
        self._opened_device_id = None
        self._opened_device_name = None
        self._joystick = None
        self._opened_axes = ()
        self._button_count = 0
        self._failed_device_id = None
        self._last_axes = None
        self._last_buttons = None
        self._last_devices = None
        self._timer = QTimer(self)
        self._timer.setInterval(self.SAMPLE_INTERVAL_MS)
        self._timer.timeout.connect(self._tick)

    def request_scan(self):
        self._scan_requested = True

    def select_device(self, device_id: str | None):
        self._selected_device_id = device_id
        self._scan_requested = True

    def set_enabled(self, enabled: bool):
        self._input_enabled = enabled

    def start(self):
        if self._sdl2 is not None:
            return
        import sdl2

        flags = sdl2.SDL_INIT_JOYSTICK | sdl2.SDL_INIT_EVENTS
        if sdl2.SDL_InitSubSystem(flags) != 0:
            message = self._sdl_error(sdl2)
            logger.error("Could not initialize SDL joystick input: %s", message)
            self.error_occurred.emit(message)
            return

        self._sdl2 = sdl2
        self._sdl_flags = flags
        try:
            sdl2.SDL_JoystickEventState(sdl2.SDL_ENABLE)
            self._scan_devices(sdl2)
            self._scan_requested = False
            self._timer.start()
        except Exception as error:
            logger.exception("SDL joystick input failed")
            self.error_occurred.emit(str(error))
            self.stop()

    def stop(self):
        self._timer.stop()
        if self._sdl2 is None:
            return
        self._close_selected_device(self._sdl2)
        self._sdl2.SDL_QuitSubSystem(self._sdl_flags)
        self._sdl2 = None

    def _tick(self):
        sdl2 = self._sdl2
        if sdl2 is None:
            return
        try:
            devices_changed = self._pump_events(sdl2)
            if devices_changed or self._scan_requested:
                self._scan_requested = False
                self._scan_devices(sdl2)
            self._update_input(sdl2)
        except Exception as error:
            logger.exception("SDL joystick input failed")
            self.error_occurred.emit(str(error))
            self.stop()

    def _pump_events(self, sdl2) -> bool:
        event = sdl2.SDL_Event()
        devices_changed = False
        while sdl2.SDL_PollEvent(ctypes.byref(event)):
            if event.type == sdl2.SDL_JOYDEVICEREMOVED:
                instance_id = str(event.jdevice.which)
                if instance_id == self._opened_device_id:
                    name = self._opened_device_name or "Joystick"
                    self._close_selected_device(sdl2)
                    self.status_changed.emit(instance_id, name, "disconnected")
                devices_changed = True
            elif event.type == sdl2.SDL_JOYDEVICEADDED:
                devices_changed = True
        return devices_changed

    def _scan_devices(self, sdl2):
        found = {}
        device_indices = {}
        device_names = {}
        count = sdl2.SDL_NumJoysticks()
        if count < 0:
            raise RuntimeError(self._sdl_error(sdl2))

        for index in range(count):
            instance_id = sdl2.SDL_JoystickGetDeviceInstanceID(index)
            if instance_id < 0:
                raise RuntimeError(self._sdl_error(sdl2))

            name_pointer = sdl2.SDL_JoystickNameForIndex(index)
            name = (
                name_pointer.decode("utf-8", errors="replace")
                if name_pointer
                else f"Joystick {index + 1}"
            )
            vendor_id = sdl2.SDL_JoystickGetDeviceVendor(index) or None
            product_id = sdl2.SDL_JoystickGetDeviceProduct(index) or None
            joystick = sdl2.SDL_JoystickOpen(index)
            if not joystick:
                message = self._sdl_error(sdl2)
                logger.error("Could not inspect joystick %s: %s", name, message)
                self.error_occurred.emit(message)
                continue
            try:
                axis_count = max(0, sdl2.SDL_JoystickNumAxes(joystick))
            finally:
                sdl2.SDL_JoystickClose(joystick)

            guid_buffer = ctypes.create_string_buffer(64)
            sdl2.SDL_JoystickGetGUIDString(
                sdl2.SDL_JoystickGetDeviceGUID(index),
                guid_buffer,
                len(guid_buffer),
            )
            guid = guid_buffer.value.decode("ascii", errors="replace")
            input_id = str(instance_id)
            controller_id = f"sdl:{guid}:{name}:{index}"
            axes = self.AXES[:axis_count]
            found[input_id] = DiscoveredController(
                controller_id,
                ControllerType.JOYSTICK,
                name,
                vendor_id,
                product_id,
                axes,
                input_id,
            )
            device_indices[input_id] = index
            device_names[input_id] = name

        removed_ids = set(self._device_indices) - set(device_indices)
        if self._opened_device_id in removed_ids:
            removed_id = self._opened_device_id
            removed_name = self._opened_device_name or "Joystick"
            self._close_selected_device(sdl2)
            self.status_changed.emit(removed_id, removed_name, "disconnected")

        self._device_indices = device_indices
        self._device_names = device_names
        signature = tuple(
            (
                device.controller_id,
                device.name,
                device.vendor_id,
                device.product_id,
                device.available_axes,
            )
            for device in found.values()
        )
        if signature != self._last_devices:
            self._last_devices = signature
            self.devices_changed.emit(tuple(found.values()))

    def _update_input(self, sdl2):
        selected_device_id = self._selected_device_id
        input_enabled = self._input_enabled
        target_device_id = selected_device_id if input_enabled else None
        if target_device_id != self._requested_device_id:
            self._close_selected_device(sdl2)
            self._requested_device_id = target_device_id
            self._failed_device_id = None

        if (
            target_device_id is not None
            and target_device_id in self._device_indices
            and self._opened_device_id is None
            and self._failed_device_id != target_device_id
        ):
            self._open_selected_device(sdl2, target_device_id)

        if self._opened_device_id is None or self._joystick is None:
            return
        if not sdl2.SDL_JoystickGetAttached(self._joystick):
            return

        sdl2.SDL_JoystickUpdate()
        axes = {
            axis: self._normalize_axis(
                sdl2.SDL_JoystickGetAxis(self._joystick, index)
            )
            for index, axis in enumerate(self._opened_axes)
        }
        buttons = tuple(
            index
            for index in range(self._button_count)
            if sdl2.SDL_JoystickGetButton(self._joystick, index)
        )
        if axes != self._last_axes:
            self._last_axes = axes
            self.axes_changed.emit(self._opened_device_id, axes)
        if buttons != self._last_buttons:
            self._last_buttons = buttons
            self.buttons_changed.emit(self._opened_device_id, buttons)

    def _open_selected_device(self, sdl2, input_id: str):
        index = self._device_indices[input_id]
        joystick = sdl2.SDL_JoystickOpen(index)
        if not joystick:
            message = self._sdl_error(sdl2)
            logger.error("Could not open joystick %s: %s", input_id, message)
            self._failed_device_id = input_id
            self.status_changed.emit(
                input_id,
                self._device_names.get(input_id, "Joystick"),
                "error",
            )
            self.error_occurred.emit(message)
            return

        self._joystick = joystick
        self._opened_device_id = input_id
        self._opened_device_name = self._device_names.get(input_id, "Joystick")
        self._opened_axes = self.AXES[
            : max(0, sdl2.SDL_JoystickNumAxes(joystick))
        ]
        self._button_count = max(0, sdl2.SDL_JoystickNumButtons(joystick))
        self._last_axes = None
        self._last_buttons = None
        self._failed_device_id = None
        self.status_changed.emit(
            input_id, self._opened_device_name, "connected"
        )

    def _close_selected_device(self, sdl2):
        joystick = getattr(self, "_joystick", None)
        if joystick is not None:
            sdl2.SDL_JoystickClose(joystick)
        self._joystick = None
        self._opened_device_id = None
        self._opened_device_name = None
        self._opened_axes = ()
        self._button_count = 0
        self._last_axes = None
        self._last_buttons = None

    @staticmethod
    def _normalize_axis(value: int) -> float:
        divisor = 32768.0 if value < 0 else 32767.0
        return max(-1.0, min(1.0, value / divisor))

    @staticmethod
    def _sdl_error(sdl2) -> str:
        return sdl2.SDL_GetError().decode("utf-8", errors="replace")
