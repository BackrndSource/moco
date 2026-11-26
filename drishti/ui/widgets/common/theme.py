"""Shared widget styles for the discovery and controller settings views."""

DARK_WIDGET_STYLESHEET = """
    QWidget {
        color: #e6e8e8;
    }
    QMainWindow, QTabWidget, QScrollArea,
    QScrollArea > QWidget > QWidget {
        background-color: #181a1b;
    }
    QScrollArea {
        border: none;
    }
    QLabel, QGroupBox, QCheckBox, QComboBox,
    QPushButton, QLineEdit, QSpinBox, QDoubleSpinBox, QTableWidget, QHeaderView::section {
        color: #e6e8e8;
    }
    QGroupBox {
        border: 1px solid #3a4042;
        border-radius: 8px;
        margin-top: 12px;
        padding: 14px 12px 12px 12px;
        font-weight: bold;
    }
    QGroupBox::title {
        subcontrol-origin: margin;
        left: 12px;
        padding: 0 6px;
    }
    QLineEdit, QSpinBox, QDoubleSpinBox, QComboBox {
        background-color: #141617;
        border: 1px solid #41494b;
        border-radius: 5px;
        padding: 7px;
        selection-background-color: #238a78;
    }
    QComboBox::drop-down {
        border: none;
        width: 22px;
    }
    QComboBox {
        combobox-popup: 0;
    }
    QComboBox QAbstractItemView {
        background-color: #191c1d;
        color: #e6e8e8;
        border: 1px solid #596162;
        border-radius: 4px;
        outline: 0;
        padding: 2px;
        selection-background-color: #285d56;
    }
    QComboBox QAbstractItemView::item {
        color: #e6e8e8;
        border: none;
    }
    QComboBox QAbstractItemView::item:selected,
    QComboBox QAbstractItemView::item:focus {
        color: #ffffff;
        background-color: #285d56;
        border: none;
        outline: 0;
    }
    QPushButton {
        background-color: #287c70;
        border: 1px solid #369889;
        border-radius: 5px;
        padding: 8px 14px;
        font-weight: bold;
    }
    QPushButton:hover { background-color: #329586; }
    QPushButton[variant="secondary"] {
        background-color: #252a2b;
        border: 1px solid #3a4042;
        color: #e6e8e8;
    }
    QPushButton[variant="secondary"]:hover { background-color: #2d3435; }
    QPushButton[variant="secondary"]:pressed { background-color: #285d56; }
    QPushButton[variant="secondary"]:disabled {
        background-color: #343a3b;
        border-color: #454b4d;
        color: #b0b6b7;
    }
    QPushButton[variant="active"] {
        background-color: #285d56;
        border: 1px solid #329586;
        color: #ffffff;
    }
    QPushButton[variant="active"]:hover { background-color: #287c70; }
    QPushButton[variant="danger"] {
        background-color: #342323;
        border: 1px solid #613637;
        color: #f0e6e6;
    }
    QPushButton[variant="danger"]:hover { background-color: #462b2b; }
    QPushButton[variant="danger"]:pressed { background-color: #612f30; }
    QPushButton[compact="true"] { padding: 4px 8px; }
    QPushButton:disabled {
        background-color: #343a3b;
        border-color: #454b4d;
        color: #b0b6b7;
    }
    QTableWidget {
        background-color: #191c1d;
        alternate-background-color: #202425;
        border: 1px solid #3a4042;
        border-radius: 5px;
        gridline-color: #343a3b;
        selection-background-color: #285d56;
    }
    QTableWidget::item {
        color: #e6e8e8;
    }
    QTableWidget::item:selected {
        color: #ffffff;
        background-color: #285d56;
    }
    QHeaderView::section {
        background-color: #2a3031;
        border: 0;
        border-bottom: 1px solid #434a4b;
        padding: 8px;
        font-weight: bold;
    }
    QCheckBox::indicator {
        width: 16px;
        height: 16px;
    }
    QCheckBox::indicator:unchecked {
        background-color: #141617;
        border: 1px solid #596162;
        border-radius: 3px;
    }
    QCheckBox::indicator:checked {
        background-color: #329586;
        border: 1px solid #48b5a2;
        border-radius: 3px;
    }
"""


def set_button_variant(button, variant: str, compact: bool = False):
    """Apply a shared application button style variant."""
    if variant not in {"secondary", "active", "danger"}:
        raise ValueError(f"Unknown button variant: {variant}")
    button.setProperty("variant", variant)
    button.setProperty("compact", "true" if compact else "false")
    button.style().unpolish(button)
    button.style().polish(button)
