"""Typed controller models and configurable input mappings."""

from dataclasses import dataclass
from enum import Enum
import json

from .motion_ramp import DEFAULT_MOTION_RAMP, MotionRampConfig


class ControllerType(str, Enum):
    KEYBOARD = "keyboard"
    JOYSTICK = "joystick"


class JoystickControlKind(str, Enum):
    BUTTON = "button"
    HAT = "hat"


class JoystickHatDirection(str, Enum):
    UP = "up"
    UP_RIGHT = "up+right"
    RIGHT = "right"
    DOWN_RIGHT = "down+right"
    DOWN = "down"
    DOWN_LEFT = "down+left"
    LEFT = "left"
    UP_LEFT = "up+left"


@dataclass(frozen=True)
class JoystickControl:
    """One currently pressed joystick button or hat direction."""

    kind: JoystickControlKind
    index: int
    direction: JoystickHatDirection | None = None

    def __post_init__(self):
        if not isinstance(self.kind, JoystickControlKind):
            raise ValueError("Unknown joystick control kind")
        if not isinstance(self.index, int) or isinstance(self.index, bool):
            raise ValueError("Joystick control indexes must be integers")
        if self.index < 0:
            raise ValueError("Joystick control indexes cannot be negative")
        if (self.kind is JoystickControlKind.HAT) != (self.direction is not None):
            raise ValueError("Only hat controls have a direction")
        if self.direction is not None and not isinstance(
            self.direction, JoystickHatDirection
        ):
            raise ValueError("Unknown joystick hat direction")

    def to_config(self) -> dict:
        return {
            "kind": self.kind.value,
            "index": self.index,
            "direction": self.direction.value if self.direction else None,
        }

    @classmethod
    def from_config(cls, value: dict) -> "JoystickControl":
        if not isinstance(value, dict):
            raise ValueError("Joystick control binding must be an object")
        try:
            return cls(
                JoystickControlKind(value["kind"]),
                value["index"],
                (
                    JoystickHatDirection(value["direction"])
                    if value.get("direction") is not None
                    else None
                ),
            )
        except (KeyError, TypeError, ValueError) as error:
            raise ValueError("Invalid joystick control binding") from error


class Controller:
    """Base model shared by local keyboard and joystick input sources."""

    controller_type: ControllerType

    def __init__(
        self,
        controller_id: str,
        name: str,
        vendor_id: int | None = None,
        product_id: int | None = None,
        input_id: str | None = None,
        max_linear_velocity: float = 5.0,
        max_angular_velocity: float = 5.0,
        linear_ramp: MotionRampConfig = DEFAULT_MOTION_RAMP,
        angular_ramp: MotionRampConfig = DEFAULT_MOTION_RAMP,
    ):
        self.id = controller_id
        self.name = name
        self.custom_name: str | None = None
        self.vendor_id = vendor_id
        self.product_id = product_id
        self.input_id = input_id
        self.available_axes: tuple[str, ...] = ()
        self.connected = False
        self.set_velocity_limits(max_linear_velocity, max_angular_velocity)
        self.set_motion_ramps(linear_ramp, angular_ramp)

    def set_velocity_limits(self, linear: float, angular: float):
        """Set this controller's linear and angular speed ceilings."""
        limits = (linear, angular)
        if any(
            isinstance(value, bool)
            or not isinstance(value, (int, float))
            or not 0.1 <= float(value) <= 50.0
            for value in limits
        ):
            raise ValueError("Controller velocity limits must be between 0.1 and 50")
        self.max_linear_velocity = float(linear)
        self.max_angular_velocity = float(angular)

    def set_motion_ramps(self, linear: MotionRampConfig, angular: MotionRampConfig):
        if not isinstance(linear, MotionRampConfig) or not isinstance(
            angular, MotionRampConfig
        ):
            raise ValueError("Controller motion ramps must be valid ramp profiles")
        self.linear_ramp = linear
        self.angular_ramp = angular

    @property
    def display_name(self) -> str:
        return self.custom_name or self.name

    def update_device(
        self,
        name: str,
        vendor_id: int | None,
        product_id: int | None,
        available_axes: tuple[str, ...] = (),
        input_id: str | None = None,
    ) -> bool:
        changed = (
            self.name != name
            or self.vendor_id != vendor_id
            or self.product_id != product_id
            or self.available_axes != available_axes
            or self.input_id != input_id
            or not self.connected
        )
        self.name = name
        self.vendor_id = vendor_id
        self.product_id = product_id
        self.available_axes = available_axes
        self.input_id = input_id
        self.connected = True
        return changed


class KeyboardController(Controller):
    """Shared Qt keyboard input while app is focused."""

    controller_type = ControllerType.KEYBOARD


class JoystickController(Controller):
    """SDL joystick with per-device axis configuration."""

    controller_type = ControllerType.JOYSTICK
    LEGACY_AXIS_INDEXES = {
        "x": 0,
        "y": 1,
        "z": 2,
        "rx": 3,
        "ry": 4,
        "rz": 5,
    }

    @classmethod
    def _allowed_axes(cls) -> set[str]:
        return {f"axis_{index}" for index in range(32)}

    @classmethod
    def _migrate_legacy_axis(
        cls, axis: str, available_axes: tuple[str, ...]
    ) -> str | None:
        index = cls.LEGACY_AXIS_INDEXES[axis]
        if axis == "rz" and len(available_axes) == 4:
            index = 3
        migrated_axis = f"axis_{index}"
        return migrated_axis if migrated_axis in available_axes else None

    def __init__(
        self,
        controller_id: str,
        name: str,
        vendor_id: int | None = None,
        product_id: int | None = None,
        axis_mapping: dict[str, str | None] | None = None,
        inverted_axes: set[str] | None = None,
        available_axes: tuple[str, ...] = (),
        input_id: str | None = None,
        action_bindings: (
            dict[
                "ControllerAction",
                tuple[JoystickControl, ...] | list[JoystickControl] | JoystickControl,
            ]
            | None
        ) = None,
        max_linear_velocity: float = 5.0,
        max_angular_velocity: float = 5.0,
        linear_ramp: MotionRampConfig = DEFAULT_MOTION_RAMP,
        angular_ramp: MotionRampConfig = DEFAULT_MOTION_RAMP,
    ):
        super().__init__(
            controller_id,
            name,
            vendor_id,
            product_id,
            input_id,
            max_linear_velocity,
            max_angular_velocity,
            linear_ramp,
            angular_ramp,
        )
        allowed_axes = self._allowed_axes()
        self.available_axes = tuple(
            axis for axis in dict.fromkeys(available_axes) if axis in allowed_axes
        )
        if self.available_axes:
            default_mapping = {
                "forward": self.available_axes[min(1, len(self.available_axes) - 1)],
                "turn": self.available_axes[0],
                "speed": self.available_axes[min(2, len(self.available_axes) - 1)],
            }
        else:
            default_mapping = {
                "forward": "axis_1",
                "turn": "axis_0",
                "speed": "axis_2",
            }
        default_mapping["turn_secondary"] = None
        self.axis_mapping = dict(default_mapping)
        if axis_mapping is not None:
            if not isinstance(axis_mapping, dict):
                raise ValueError("Joystick axis mapping must be an object")
            for action, axis in axis_mapping.items():
                if action not in default_mapping or (
                    axis is not None
                    and axis not in allowed_axes
                    and axis not in self.LEGACY_AXIS_INDEXES
                ):
                    raise ValueError(
                        f"Invalid joystick mapping: {action!r} -> {axis!r}"
                    )
                if axis is None:
                    self.axis_mapping[action] = None
                    continue
                if axis in self.LEGACY_AXIS_INDEXES and self.available_axes:
                    axis = self._migrate_legacy_axis(axis, self.available_axes)
                    if axis is None:
                        continue
                if self.available_axes and axis not in self.available_axes:
                    continue
                self.axis_mapping[action] = axis
        self.inverted_axes = set(inverted_axes or ())
        if not self.inverted_axes.issubset(default_mapping):
            raise ValueError("Joystick inversion contains an unknown axis mapping")
        self.action_bindings: dict[ControllerAction, tuple[JoystickControl, ...]] = {}
        assigned_controls = set()
        for action, action_controls in (action_bindings or {}).items():
            action = ControllerAction(action)
            if isinstance(action_controls, JoystickControl):
                action_controls = (action_controls,)
            elif isinstance(action_controls, (list, tuple)):
                action_controls = tuple(action_controls)
            else:
                raise ValueError("Joystick action bindings must be control lists")
            if not action_controls or any(
                not isinstance(control, JoystickControl) for control in action_controls
            ):
                raise ValueError("Joystick action bindings contain invalid controls")
            if len(set(action_controls)) != len(action_controls):
                raise ValueError("A joystick action cannot repeat a control")
            if assigned_controls.intersection(action_controls):
                raise ValueError("A joystick control cannot be assigned twice")
            self.action_bindings[action] = action_controls
            assigned_controls.update(action_controls)

    def set_mapping(self, axis_mapping: dict[str, str | None], inverted_axes: set[str]):
        updated = JoystickController(
            self.id,
            self.name,
            self.vendor_id,
            self.product_id,
            axis_mapping,
            inverted_axes,
            self.available_axes,
            self.input_id,
            max_linear_velocity=self.max_linear_velocity,
            max_angular_velocity=self.max_angular_velocity,
            linear_ramp=self.linear_ramp,
            angular_ramp=self.angular_ramp,
        )
        self.axis_mapping = updated.axis_mapping
        self.inverted_axes = updated.inverted_axes

    def set_action_bindings(
        self,
        action_bindings: dict[
            "ControllerAction",
            tuple[JoystickControl, ...] | list[JoystickControl] | JoystickControl,
        ],
    ):
        updated = JoystickController(
            self.id,
            self.name,
            self.vendor_id,
            self.product_id,
            self.axis_mapping,
            self.inverted_axes,
            self.available_axes,
            self.input_id,
            action_bindings,
            self.max_linear_velocity,
            self.max_angular_velocity,
            self.linear_ramp,
            self.angular_ramp,
        )
        self.action_bindings = updated.action_bindings

    def update_device(
        self,
        name: str,
        vendor_id: int | None,
        product_id: int | None,
        available_axes: tuple[str, ...] = (),
        input_id: str | None = None,
    ) -> bool:
        changed = super().update_device(
            name, vendor_id, product_id, available_axes, input_id
        )
        if available_axes:
            for action, axis in self.axis_mapping.items():
                if axis in self.LEGACY_AXIS_INDEXES:
                    migrated_axis = self._migrate_legacy_axis(axis, self.available_axes)
                    if migrated_axis is not None:
                        self.axis_mapping[action] = migrated_axis
                        changed = True
            defaults = {
                "forward": self.available_axes[min(1, len(self.available_axes) - 1)],
                "turn": self.available_axes[0],
                "speed": self.available_axes[min(2, len(self.available_axes) - 1)],
            }
            for action, default_axis in defaults.items():
                if (
                    self.axis_mapping[action] is not None
                    and self.axis_mapping[action] not in self.available_axes
                ):
                    self.axis_mapping[action] = default_axis
            if (
                self.axis_mapping["turn_secondary"] is not None
                and self.axis_mapping["turn_secondary"] not in available_axes
            ):
                self.axis_mapping["turn_secondary"] = None
        return changed


class ControllerAction(str, Enum):
    MOVE_FORWARD = "move_forward"
    MOVE_BACKWARD = "move_backward"
    TURN_LEFT = "turn_left"
    TURN_RIGHT = "turn_right"
    STOP = "stop"
    EMERGENCY_STOP = "emergency_stop"
    MOTOR_TOGGLE = "motor_toggle"
    LIDAR_TOGGLE = "lidar_toggle"
    SPEED_INCREASE = "speed_increase"
    SPEED_DECREASE = "speed_decrease"
    VACUUM_TOGGLE = "vacuum_toggle"
    MAIN_BRUSH_TOGGLE = "main_brush_toggle"
    SIDE_BRUSH_TOGGLE = "side_brush_toggle"


CONTROLLER_ACTION_LABELS = {
    ControllerAction.MOVE_FORWARD: "Avanzar",
    ControllerAction.MOVE_BACKWARD: "Retroceder",
    ControllerAction.TURN_LEFT: "Girar a la izquierda",
    ControllerAction.TURN_RIGHT: "Girar a la derecha",
    ControllerAction.STOP: "Parar",
    ControllerAction.EMERGENCY_STOP: "Parada de emergencia",
    ControllerAction.MOTOR_TOGGLE: "Alternar motor",
    ControllerAction.LIDAR_TOGGLE: "Alternar lidar",
    ControllerAction.SPEED_INCREASE: "Aumentar velocidad",
    ControllerAction.SPEED_DECREASE: "Disminuir velocidad",
    ControllerAction.VACUUM_TOGGLE: "Alternar aspiradora",
    ControllerAction.MAIN_BRUSH_TOGGLE: "Alternar cepillo principal",
    ControllerAction.SIDE_BRUSH_TOGGLE: "Alternar cepillo lateral",
}

DEFAULT_KEY_BINDINGS = {
    ControllerAction.MOVE_FORWARD: json.dumps(["Up"]),
    ControllerAction.MOVE_BACKWARD: json.dumps(["Down"]),
    ControllerAction.TURN_LEFT: json.dumps(["Left"]),
    ControllerAction.TURN_RIGHT: json.dumps(["Right"]),
    ControllerAction.STOP: json.dumps(["X"]),
    ControllerAction.EMERGENCY_STOP: json.dumps(["Space"]),
    ControllerAction.MOTOR_TOGGLE: json.dumps(["M"]),
    ControllerAction.LIDAR_TOGGLE: "[]",
    ControllerAction.SPEED_INCREASE: "[]",
    ControllerAction.SPEED_DECREASE: "[]",
    ControllerAction.VACUUM_TOGGLE: "[]",
    ControllerAction.MAIN_BRUSH_TOGGLE: "[]",
    ControllerAction.SIDE_BRUSH_TOGGLE: "[]",
}
