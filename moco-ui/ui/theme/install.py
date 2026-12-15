"""Install the shared theme on the Qt application."""

from .qss import build_stylesheet


def apply_theme(application, font_scale: float = 1.0):
    """Apply the shared stylesheet with one global typography scale."""
    application.setStyleSheet(build_stylesheet(font_scale))
