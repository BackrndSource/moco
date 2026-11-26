"""Helpers for applying shared layout spacing and alignment conventions."""

from PyQt5.QtCore import Qt

from .metrics import SPACE_SM, ZERO_MARGINS


ALIGN_CENTER = Qt.AlignCenter
ALIGN_HCENTER = Qt.AlignHCenter
ALIGN_VCENTER = Qt.AlignVCenter
ALIGN_LEFT_CENTER = Qt.AlignLeft | Qt.AlignVCenter
ALIGN_RIGHT_CENTER = Qt.AlignRight | Qt.AlignVCenter
ALIGN_RIGHT = Qt.AlignRight
ALIGN_TOP = Qt.AlignTop


def configure_layout(
    layout,
    *,
    margins: tuple[int, int, int, int] = ZERO_MARGINS,
    spacing: int = SPACE_SM,
    alignment: int | None = None,
):
    """Set consistent layout margins, gaps, and optional content alignment."""
    layout.setContentsMargins(*margins)
    layout.setSpacing(spacing)
    if alignment is not None:
        layout.setAlignment(alignment)
