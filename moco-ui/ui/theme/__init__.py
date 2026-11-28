"""Application-wide visual theme API."""

from .helpers import set_button_variant, set_status_state, set_visual_state
from .install import apply_theme
from .palette import PALETTE, ROBOT_VIEW_COLORS

__all__ = [
    "PALETTE",
    "ROBOT_VIEW_COLORS",
    "apply_theme",
    "set_button_variant",
    "set_status_state",
    "set_visual_state",
]
