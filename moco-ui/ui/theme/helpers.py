"""Small helpers for state-based widget styling."""


def set_visual_state(widget, property_name: str, state: str):
    """Set one dynamic property and refresh the widget's QSS style."""
    value = str(state)
    if widget.property(property_name) == value:
        return
    widget.setProperty(property_name, value)
    style = widget.style()
    style.unpolish(widget)
    style.polish(widget)
    widget.update()


def set_button_variant(button, variant: str, compact: bool = False):
    """Choose a shared primary, secondary, active, or danger button style."""
    if variant not in {"primary", "secondary", "active", "danger"}:
        raise ValueError(f"Unknown button variant: {variant}")
    set_visual_state(button, "variant", variant)
    set_visual_state(button, "compact", "true" if compact else "false")


def set_status_state(label, state: str):
    """Apply a semantic status color such as success, warning, or error."""
    if state not in {"success", "warning", "error", "neutral", "disconnected"}:
        raise ValueError(f"Unknown status state: {state}")
    set_visual_state(label, "statusState", state)
