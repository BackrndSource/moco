"""Translate Qt key events into configured controller actions."""

from PyQt5.QtGui import QKeyEvent

from core.controllers.manager import ControllerManager
from core.controllers.models import ControllerAction


class KeyboardInputRouter:
    """Track held keys so multiple keys can safely share one action."""

    def __init__(self, controller_manager: ControllerManager | None, action_handler):
        self.controller_manager = controller_manager
        self.action_handler = action_handler
        self._actions_by_key: dict[int, set[ControllerAction]] = {}
        self._active_key_count: dict[ControllerAction, int] = {}

    def handle_event(
        self,
        event: QKeyEvent,
        pressed: bool,
        controller_id: str = "system:keyboard",
    ) -> bool:
        key = event.key()
        if (
            not key
            or self.controller_manager is None
            or controller_id != "system:keyboard"
            or event.isAutoRepeat()
        ):
            return False

        if pressed:
            actions = self.controller_manager.keyboard_actions_for_key(key)
            self._actions_by_key[key] = actions
            for action in actions:
                count = self._active_key_count.get(action, 0)
                self._active_key_count[action] = count + 1
                if count == 0:
                    self.action_handler(action, True)
            return bool(actions)

        actions = self._actions_by_key.pop(key, set())
        for action in actions:
            count = self._active_key_count.get(action, 0)
            if count <= 1:
                self._active_key_count.pop(action, None)
                self.action_handler(action, False)
            else:
                self._active_key_count[action] = count - 1
        return bool(actions)

    def clear(self):
        self._actions_by_key.clear()
        self._active_key_count.clear()
