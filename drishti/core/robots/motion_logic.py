"""Per-robot motion priority and safety behavior shared by motion panels."""

import time

from PyQt5.QtCore import QObject, QTimer, pyqtSignal

from core.controllers.motion_ramp import DEFAULT_MOTION_RAMP, MotionRampConfig
from core.settings.model import DEFAULT_SETTINGS
from ..controllers.models import ControllerAction


class MotionControlLogic(QObject):
    """Resolve movement inputs and stop actions for one robot target.

    Create one instance per robot control panel. Inputs are keyed by source so
    releasing one keyboard, controller, or panel input cannot cancel another.
    """

    velocity_changed = pyqtSignal(float, float)
    motor_state_changed = pyqtSignal(bool)
    motor_command_requested = pyqtSignal(bool)
    emergency_stop_requested = pyqtSignal()
    direction_state_changed = pyqtSignal(str, bool)
    stop_state_changed = pyqtSignal(bool)
    emergency_stop_state_changed = pyqtSignal(bool)
    speed_percent_changed = pyqtSignal(int)
    joystick_input_changed = pyqtSignal(float, float)

    MOVEMENT_ACTIONS = (
        ControllerAction.MOVE_FORWARD,
        ControllerAction.MOVE_BACKWARD,
        ControllerAction.TURN_LEFT,
        ControllerAction.TURN_RIGHT,
    )
    MAX_LINEAR_VELOCITY = DEFAULT_SETTINGS.max_linear_velocity_default
    MAX_ANGULAR_VELOCITY = DEFAULT_SETTINGS.max_angular_velocity_default
    DEFAULT_SPEED_PERCENT = DEFAULT_SETTINGS.default_speed_percent
    DEFAULT_COMMAND_STOP_REPEAT_INTERVAL_MS = (
        DEFAULT_SETTINGS.command_stop_repeat_interval_ms
    )
    RAMP_UPDATE_INTERVAL_MS = 20

    def __init__(
        self,
        parent=None,
        command_stop_repeat_interval_ms: int | None = None,
        max_linear_velocity: float | None = None,
        max_angular_velocity: float | None = None,
        default_speed_percent: int | None = None,
    ):
        command_stop_repeat_interval_ms = (
            DEFAULT_SETTINGS.command_stop_repeat_interval_ms
            if command_stop_repeat_interval_ms is None
            else command_stop_repeat_interval_ms
        )
        max_linear_velocity = (DEFAULT_SETTINGS.max_linear_velocity_default if max_linear_velocity is None else max_linear_velocity)
        max_angular_velocity = (DEFAULT_SETTINGS.max_angular_velocity_default if max_angular_velocity is None else max_angular_velocity)
        default_speed_percent = (DEFAULT_SETTINGS.default_speed_percent if default_speed_percent is None else default_speed_percent)
        if command_stop_repeat_interval_ms <= 0:
            raise ValueError("command_stop_repeat_interval_ms must be greater than zero")
        super().__init__(parent)
        self.MAX_LINEAR_VELOCITY = float(max_linear_velocity)
        self.MAX_ANGULAR_VELOCITY = float(max_angular_velocity)
        self.DEFAULT_SPEED_PERCENT = int(default_speed_percent)
        self.motor_enabled = False
        self.speed_percent = self.DEFAULT_SPEED_PERCENT
        self._action_sources: dict[ControllerAction, set[str]] = {}
        self._stop_sources: set[str] = set()
        self._emergency_stop_sources: set[str] = set()
        self._joystick_inputs: dict[str, tuple[int, float, float]] = {}
        self._source_velocity_limits: dict[str, tuple[float, float]] = {}
        self._source_ramp_configs: dict[
            str, tuple[MotionRampConfig, MotionRampConfig]
        ] = {}
        self._ramp_started_at: dict[tuple[str, str], float] = {}
        self._input_order = 0
        self._velocity = (0.0, 0.0)

        self._stop_timer = QTimer(self)
        self._stop_timer.setInterval(command_stop_repeat_interval_ms)
        self._stop_timer.timeout.connect(self._send_repeated_stop)

        self._ramp_timer = QTimer(self)
        self._ramp_timer.setInterval(self.RAMP_UPDATE_INTERVAL_MS)
        self._ramp_timer.timeout.connect(self._resolve_movement)

    @property
    def velocity(self) -> tuple[float, float]:
        return self._velocity

    @property
    def active_actions(self) -> frozenset[ControllerAction]:
        return frozenset(self._action_sources)

    @property
    def stop_active(self) -> bool:
        return bool(self._stop_sources)

    @property
    def emergency_stop_active(self) -> bool:
        return bool(self._emergency_stop_sources)

    @property
    def joystick_input(self) -> tuple[float, float]:
        if not self._joystick_inputs:
            return 0.0, 0.0
        _, turn, forward = max(
            self._joystick_inputs.values(), key=lambda input_state: input_state[0]
        )
        return turn, forward

    def set_action(self, action: ControllerAction | str, source: str, pressed: bool):
        """Apply a digital controller or panel action from a named source."""
        source = str(source).strip()
        if not source:
            return False
        try:
            action = ControllerAction(action)
        except (TypeError, ValueError):
            return False

        if action in self.MOVEMENT_ACTIONS:
            if self._emergency_stop_sources:
                return True
            axis = self._axis_for_action(action)
            previous_direction = self._source_axis_direction(source, axis)
            sources = self._action_sources.setdefault(action, set())
            was_active = bool(sources)
            source_was_active = source in sources
            if pressed:
                sources.add(source)
            else:
                sources.discard(source)
            source_is_active = source in sources
            is_active = bool(sources)
            if not sources:
                self._action_sources.pop(action, None)
            current_direction = self._source_axis_direction(source, axis)
            if previous_direction != current_direction:
                self._set_ramp_start(source, axis, current_direction)
            if was_active != is_active:
                self.direction_state_changed.emit(action.value, is_active)
            if source_was_active != source_is_active:
                self._resolve_movement()
            return True

        if action is ControllerAction.STOP:
            self._set_source_state(
                self._stop_sources,
                source,
                pressed,
                self.stop_state_changed,
                self._on_stop_state_changed,
            )
            return True

        if action is ControllerAction.EMERGENCY_STOP:
            self._set_source_state(
                self._emergency_stop_sources,
                source,
                pressed,
                self.emergency_stop_state_changed,
                self._on_emergency_stop_state_changed,
            )
            return True

        if action is ControllerAction.MOTOR_TOGGLE and pressed:
            self.set_motor_enabled(not self.motor_enabled)
            return True
        return False

    def _set_source_state(self, sources, source, pressed, state_signal, on_change):
        was_active = bool(sources)
        if pressed:
            sources.add(source)
        else:
            sources.discard(source)
        is_active = bool(sources)
        if was_active != is_active:
            state_signal.emit(is_active)
            on_change(is_active)

    def _on_stop_state_changed(self, active: bool):
        if active:
            self._pause_digital_ramps()
            if not self._emergency_stop_sources:
                self._emit_velocity(0.0, 0.0, force=True)
                self._stop_timer.start()
        else:
            self._stop_timer.stop()
            self._resolve_movement()

    def _on_emergency_stop_state_changed(self, active: bool):
        if active:
            self._stop_timer.stop()
            self._pause_digital_ramps()
            self._clear_directions()
            self._joystick_inputs.clear()
            self.joystick_input_changed.emit(0.0, 0.0)
            if self.motor_enabled:
                self.motor_enabled = False
                self.motor_state_changed.emit(False)
            self._emit_velocity(0.0, 0.0, force=True)
            self.emergency_stop_requested.emit()
        elif self._stop_sources:
            self._emit_velocity(0.0, 0.0, force=True)
            self._stop_timer.start()

    def _send_repeated_stop(self):
        if self._stop_sources and not self._emergency_stop_sources:
            self._emit_velocity(0.0, 0.0, force=True)

    def set_joystick_input(self, source: str, turn: float, forward: float):
        """Store normalized analog movement; digital directions take priority."""
        source = str(source).strip()
        if not source or self._emergency_stop_sources:
            return
        self._input_order += 1
        turn = max(-1.0, min(1.0, float(turn)))
        forward = max(-1.0, min(1.0, float(forward)))
        self._joystick_inputs[source] = (self._input_order, turn, forward)
        self.joystick_input_changed.emit(turn, forward)
        self._resolve_movement()

    def clear_input_source(self, source: str):
        """Release every action and analog input owned by one source."""
        source = str(source).strip()
        if not source:
            return
        self._ramp_started_at = {
            key: started_at
            for key, started_at in self._ramp_started_at.items()
            if key[0] != source
        }
        for action in self.MOVEMENT_ACTIONS:
            sources = self._action_sources.get(action)
            if not sources or source not in sources:
                continue
            sources.remove(source)
            if not sources:
                self._action_sources.pop(action, None)
                self.direction_state_changed.emit(action.value, False)

        stop_was_active = bool(self._stop_sources)
        self._stop_sources.discard(source)
        if stop_was_active and not self._stop_sources:
            self.stop_state_changed.emit(False)
            self._on_stop_state_changed(False)

        emergency_was_active = bool(self._emergency_stop_sources)
        self._emergency_stop_sources.discard(source)
        if emergency_was_active and not self._emergency_stop_sources:
            self.emergency_stop_state_changed.emit(False)
            self._on_emergency_stop_state_changed(False)

        had_joystick_input = self._joystick_inputs.pop(source, None) is not None
        if had_joystick_input:
            self.joystick_input_changed.emit(*self.joystick_input)
        self._resolve_movement()

    def set_speed_percent(self, value: int):
        value = max(0, min(100, int(value)))
        if value == self.speed_percent:
            return
        self.speed_percent = value
        self.speed_percent_changed.emit(value)
        self._resolve_movement()

    def set_stop_repeat_interval(self, interval_ms: int):
        if interval_ms <= 0:
            raise ValueError("stop repeat interval must be greater than zero")
        self._stop_timer.setInterval(interval_ms)

    def set_velocity_limits(self, linear: float, angular: float):
        """Set the fallback limits used by direct panel inputs."""
        self.MAX_LINEAR_VELOCITY = float(linear)
        self.MAX_ANGULAR_VELOCITY = float(angular)
        self._resolve_movement()

    def set_source_velocity_limits(self, source: str, linear: float, angular: float):
        """Set speed ceilings for one controller input source."""
        source = str(source).strip()
        if not source:
            return
        limits = (float(linear), float(angular))
        if self._source_velocity_limits.get(source) == limits:
            return
        self._source_velocity_limits[source] = limits
        self._resolve_movement()

    def set_source_ramp_configs(
        self,
        source: str,
        linear: MotionRampConfig,
        angular: MotionRampConfig,
    ):
        """Set per-axis digital ramp profiles for one controller source."""
        source = str(source).strip()
        if not source:
            return
        configs = (linear, angular)
        if any(not isinstance(config, MotionRampConfig) for config in configs):
            raise ValueError("Source ramp profiles must be valid motion ramp configs")
        if self._source_ramp_configs.get(source) == configs:
            return
        self._source_ramp_configs[source] = configs
        now = time.monotonic() * 1000.0
        for axis in ("linear", "angular"):
            if self._source_axis_direction(source, axis):
                self._ramp_started_at[(source, axis)] = now
        self._resolve_movement()

    @staticmethod
    def _axis_for_action(action: ControllerAction) -> str:
        if action in (
            ControllerAction.MOVE_FORWARD,
            ControllerAction.MOVE_BACKWARD,
        ):
            return "linear"
        return "angular"

    def _source_axis_direction(self, source: str, axis: str) -> int:
        positive, negative = (
            (ControllerAction.MOVE_FORWARD, ControllerAction.MOVE_BACKWARD)
            if axis == "linear"
            else (ControllerAction.TURN_LEFT, ControllerAction.TURN_RIGHT)
        )
        return int(source in self._action_sources.get(positive, ())) - int(
            source in self._action_sources.get(negative, ())
        )

    def _set_ramp_start(self, source: str, axis: str, direction: int):
        key = (source, axis)
        if direction:
            self._ramp_started_at[key] = time.monotonic() * 1000.0
        else:
            self._ramp_started_at.pop(key, None)

    def _ramp_config_for(self, source: str, axis: str) -> MotionRampConfig:
        configs = self._source_ramp_configs.get(source)
        if configs is None:
            return DEFAULT_MOTION_RAMP
        return configs[0] if axis == "linear" else configs[1]

    def _ramp_multiplier(self, source: str, axis: str, now: float) -> float:
        config = self._ramp_config_for(source, axis)
        if not config.enabled:
            return 1.0
        started_at = self._ramp_started_at.setdefault((source, axis), now)
        return config.value_at(now - started_at)

    def _pause_digital_ramps(self):
        self._ramp_timer.stop()
        self._ramp_started_at.clear()

    def _velocity_limits_for(self, source: str) -> tuple[float, float]:
        return self._source_velocity_limits.get(
            source, (self.MAX_LINEAR_VELOCITY, self.MAX_ANGULAR_VELOCITY)
        )

    def set_motor_enabled(self, enabled: bool):
        enabled = bool(enabled)
        if enabled and (self._stop_sources or self._emergency_stop_sources):
            return
        if self.motor_enabled == enabled:
            return

        self.motor_enabled = enabled
        self.motor_state_changed.emit(enabled)
        if not enabled:
            self._pause_digital_ramps()
            self._emit_velocity(0.0, 0.0, force=True)
            self.motor_command_requested.emit(False)
        else:
            self.motor_command_requested.emit(True)
            self._resolve_movement()

    def _clear_directions(self):
        self._pause_digital_ramps()
        active = set(self._action_sources)
        self._action_sources.clear()
        for action in active:
            self.direction_state_changed.emit(action.value, False)

    def _resolve_movement(self):
        if self._stop_sources or self._emergency_stop_sources or not self.motor_enabled:
            self._pause_digital_ramps()
            return

        linear = 0.0
        angular = 0.0
        if self._action_sources:
            now = time.monotonic() * 1000.0
            active_sources = set().union(*self._action_sources.values())
            for source in active_sources:
                max_linear, max_angular = self._velocity_limits_for(source)
                max_linear *= self.speed_percent / 100.0
                max_angular *= self.speed_percent / 100.0
                if source in self._action_sources.get(ControllerAction.MOVE_FORWARD, ()):
                    linear += max_linear * self._ramp_multiplier(source, "linear", now)
                if source in self._action_sources.get(ControllerAction.MOVE_BACKWARD, ()):
                    linear -= max_linear * self._ramp_multiplier(source, "linear", now)
                if source in self._action_sources.get(ControllerAction.TURN_LEFT, ()):
                    angular += max_angular * self._ramp_multiplier(source, "angular", now)
                if source in self._action_sources.get(ControllerAction.TURN_RIGHT, ()):
                    angular -= max_angular * self._ramp_multiplier(source, "angular", now)
        elif self._joystick_inputs:
            source, (_order, turn, forward) = max(
                self._joystick_inputs.items(), key=lambda item: item[1][0]
            )
            max_linear, max_angular = self._velocity_limits_for(source)
            max_linear *= self.speed_percent / 100.0
            max_angular *= self.speed_percent / 100.0
            linear = forward * max_linear
            angular = -turn * max_angular

        self._emit_velocity(linear, angular)
        self._sync_ramp_timer()

    def _sync_ramp_timer(self):
        if not self._action_sources or not self.motor_enabled:
            self._ramp_timer.stop()
            return
        now = time.monotonic() * 1000.0
        active_sources = set().union(*self._action_sources.values())
        for source in active_sources:
            for axis in ("linear", "angular"):
                if not self._source_axis_direction(source, axis):
                    continue
                config = self._ramp_config_for(source, axis)
                if not config.enabled:
                    continue
                started_at = self._ramp_started_at.setdefault((source, axis), now)
                if now - started_at < config.duration_ms:
                    if not self._ramp_timer.isActive():
                        self._ramp_timer.start()
                    return
        self._ramp_timer.stop()

    def _emit_velocity(self, linear: float, angular: float, force: bool = False):
        velocity = (float(linear), float(angular))
        if force or velocity != self._velocity:
            self._velocity = velocity
            self.velocity_changed.emit(*velocity)

    def reset(self):
        """Clear this robot's control state without requesting robot commands."""
        self._stop_timer.stop()
        self._ramp_timer.stop()
        self._clear_directions()
        self._stop_sources.clear()
        self._emergency_stop_sources.clear()
        self._joystick_inputs.clear()
        self.joystick_input_changed.emit(0.0, 0.0)
        self.stop_state_changed.emit(False)
        self.emergency_stop_state_changed.emit(False)
        if self.motor_enabled:
            self.motor_enabled = False
            self.motor_state_changed.emit(False)
        # Reset is used when detaching a panel from a robot. Keep it local and
        # silent: the owner decides whether a stop command should be sent first.
        self._velocity = (0.0, 0.0)
