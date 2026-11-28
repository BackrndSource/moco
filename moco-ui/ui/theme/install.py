"""Install the shared theme on the Qt application."""

from .qss import APP_STYLESHEET


def apply_theme(application):
    """Apply the single application-wide Qt style sheet."""
    application.setStyleSheet(APP_STYLESHEET)
