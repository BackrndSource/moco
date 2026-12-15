"""Shared Qt style sheet for application and reusable visual components."""

from .metrics import QSS_METRICS
from .palette import PALETTE


_STYLESHEET_TEMPLATE = """
QWidget {
    color: $text;
    font-size: $font_regular;
}
QMainWindow, QDialog, QTabWidget, QScrollArea,
QScrollArea > QWidget > QWidget {
    background-color: $window;
}
QScrollArea { border: none; }
QMenu {
    background-color: $surface;
    color: $text;
    border: $border_width solid $border;
    padding: 3px;
}
QMenu::item { padding: $padding_menu_item; }
QMenu::item:selected {
    background-color: $accent_soft;
    color: $text_inverse;
}
QToolTip {
    background-color: $surface_header;
    color: $text;
    border: $border_width solid $border_hover;
    padding: $padding_tooltip;
}

QLabel, QGroupBox, QCheckBox, QComboBox, QPushButton,
QLineEdit, QSpinBox, QDoubleSpinBox, QTableWidget, QPlainTextEdit, QTextEdit,
QHeaderView::section {
    color: $text;
}

QGroupBox {
    border: $border_width solid $border;
    border-radius: $radius_large;
    margin-top: $group_top_margin;
    padding: $padding_group;
    font-weight: bold;
}
QGroupBox::title {
    subcontrol-origin: margin;
    left: $group_title_offset;
    padding: $padding_title;
}

QLineEdit, QSpinBox, QDoubleSpinBox, QComboBox {
    background-color: $surface_input;
    border: $border_width solid $border_input;
    border-radius: $radius_medium;
    padding: $padding_input;
    selection-background-color: $accent;
}
QPlainTextEdit, QTextEdit {
    background-color: $surface_input;
    color: $text;
    border: $border_width solid $border_input;
    border-radius: $radius_medium;
    padding: $padding_input;
    selection-background-color: $accent;
}
QComboBox::drop-down { border: none; width: $combo_drop_width; }
QComboBox { combobox-popup: 0; }
QComboBox QAbstractItemView {
    background-color: $surface_table;
    color: $text;
    border: $border_width solid $border_strong;
    border-radius: $radius_small;
    outline: 0;
    padding: $padding_popup;
    selection-background-color: $accent_soft;
}
QComboBox QAbstractItemView::item { color: $text; border: none; }
QComboBox QAbstractItemView::item:selected,
QComboBox QAbstractItemView::item:focus {
    color: $text_inverse;
    background-color: $accent_soft;
    border: none;
    outline: 0;
}

QPushButton {
    background-color: $accent_hover;
    border: $border_width solid $accent_border;
    border-radius: $radius_medium;
    padding: $padding_button;
    font-weight: bold;
}
QPushButton:hover { background-color: $accent; }
QPushButton:pressed { background-color: $accent_soft; }
QPushButton[variant="primary"] {
    background-color: $accent_hover;
    border-color: $accent_border;
    color: $text_inverse;
}
QPushButton[variant="primary"]:hover { background-color: $accent; }
QPushButton[variant="secondary"] {
    background-color: $surface_raised;
    border-color: $border;
    color: $text;
}
QPushButton[variant="secondary"]:hover {
    background-color: $surface_hover;
    border-color: $border_hover;
}
QPushButton[variant="secondary"]:pressed,
QPushButton[variant="secondary"][controllerActive="true"] {
    background-color: $accent_soft;
    border-color: $accent;
    color: $text_inverse;
}
QPushButton[variant="active"] {
    background-color: $accent_soft;
    border-color: $accent;
    color: $text_inverse;
}
QPushButton[variant="active"]:hover { background-color: $accent_hover; }
QPushButton[variant="danger"] {
    background-color: $surface_danger_button;
    border-color: $border_danger;
    color: $text_on_danger;
}
QPushButton[variant="danger"]:hover {
    background-color: $surface_danger_hover;
    border-color: $border_danger_hover;
}
QPushButton[variant="danger"]:pressed {
    background-color: $surface_danger_pressed;
    border-color: $border_danger_hover;
}
QPushButton[variant="danger"][controllerActive="true"] {
    background-color: $surface_danger_pressed;
    border-color: $border_danger_hover;
}
QPushButton[compact="true"] { padding: $padding_button_compact; }
QPushButton[iconButton="true"] { padding: $padding_button_icon; font-size: $font_icon_button; }
QPushButton:disabled {
    background-color: $surface_disabled;
    border-color: $border_disabled;
    color: $text_disabled;
}

QPushButton#lanDeviceCard,
QPushButton#miioDeviceCard,
QPushButton#sangamDeviceCard,
QPushButton#controllerCard {
    text-align: left;
    background-color: $surface_card;
    border: $border_width solid $border;
    border-radius: $radius_card;
    padding: $padding_card;
}
QWidget#wifiNetworkCard {
    background-color: $surface_card;
    border: $border_width solid $border;
    border-radius: $radius_card;
}
QPushButton#lanDeviceCard:hover,
QPushButton#miioDeviceCard:hover,
QPushButton#sangamDeviceCard:hover,
QPushButton#controllerCard:hover {
    background-color: $surface_card_hover;
    border-color: $border_hover;
}
QPushButton#lanDeviceCard[selected="true"],
QPushButton#miioDeviceCard[selected="true"],
QPushButton#sangamDeviceCard[selected="true"],
QPushButton#controllerCard[selected="true"] {
    background-color: $surface_selected;
    border-color: $accent;
}
QLabel[visualRole="cardIcon"] {
    background-color: $surface_icon;
    color: $accent_text;
    border: $border_width solid $accent_card_border;
    border-radius: $radius_icon;
    font-size: $font_icon;
    font-weight: bold;
}
QLabel[visualRole="cardTitle"] {
    color: $text_strong;
    font-size: $font_card_title;
    font-weight: bold;
}
QLineEdit[visualRole="managedRobotName"] {
    color: $text;
    background: transparent;
    border: none;
    padding: 0;
    font-size: $font_card_title;
    font-weight: bold;
}
QLabel[visualRole="managedRobotIp"] {
    color: $text_muted;
    font-size: $font_small;
    font-weight: normal;
}
QLabel[visualRole="cardSubtitle"] {
    color: $text_muted;
    font-size: $font_small;
}
QLabel[visualRole="valueSliderTitle"] { color: $text_muted; font-size: $font_small; }
QLabel[visualRole="valueSliderValue"] {
    color: $accent_text;
    font-size: $font_small;
    font-weight: bold;
}
QLabel[visualRole="controllerCardImage"] {
    background-color: $surface_disabled;
    border-radius: $radius_badge;
    padding: $padding_image;
}
QLabel[visualRole="controllerStatus"] { font-size: $font_small; }
QLabel[visualRole="cardDetail"] { color: $text_muted; font-size: $font_regular; }
QLabel[visualRole="cardHighlight"] { color: $accent_text; font-size: $font_regular; }
QLabel[visualRole="cardSeparator"] { color: $text_subtle; font-size: $font_detail; }
QLabel[visualRole="mutedLabel"] { color: $text_muted; }
QLabel[visualRole="networkInfo"] { font-weight: bold; }
QLabel[visualRole="cardBadge"] {
    background-color: $surface_disabled;
    color: $text_subtle;
    border: none;
    border-radius: $radius_badge;
    padding: $padding_badge;
    font-size: $font_tiny;
}
QLabel[visualRole="cardBadge"][statusState="success"] {
    background-color: $surface_success;
    color: $success_bright;
}

QFrame#managedRobotCard {
    background-color: $surface_card;
    border: $border_width solid $border_hover;
    border-radius: $radius_large;
}
QCheckBox#controllerAssignmentCard {
    background-color: $surface_table;
    color: $text;
    border: $border_width solid $border;
    border-radius: $radius_medium;
    padding: 0;
    spacing: $widget_spacing;
    font-size: $font_regular;
}
QCheckBox#controllerAssignmentCard:hover {
    background-color: $surface_card_hover;
    border-color: $border_hover;
}
QCheckBox#controllerAssignmentCard:checked {
    background-color: $surface_selected;
    border-color: $accent;
}
QCheckBox#controllerAssignmentCard::indicator {
    width: 0;
    height: 0;
    image: none;
    border: none;
}
QLabel#batteryUnknownLabel { color: $text_muted; }
QLabel[visualRole="robotConnection"][statusState="success"] {
    background-color: $surface_success;
    color: $success;
}
QLabel[visualRole="robotConnection"][statusState="warning"] {
    background-color: $surface_warning;
    color: $warning;
}
QLabel[visualRole="robotConnection"][statusState="error"] {
    background-color: $surface_danger;
    color: $danger;
}
QLabel[visualRole="robotConnection"] {
    border-radius: $radius_medium;
    font-size: $font_small;
    font-weight: 600;
}
QFrame#managedRobotCard QLabel[visualRole="controllerAssignmentLabel"] {
    color: $text;
    background: transparent;
    font-size: $font_regular;
}
QPushButton#removeRobotButton {
    background-color: $surface_raised;
    color: $text_muted;
    border: $border_width solid $border_input;
    border-radius: $radius_medium;
    padding: 0;
    font-size: $font_remove;
}
QPushButton#removeRobotButton:hover {
    background-color: $surface_danger;
    color: $text_danger;
    border-color: $border_danger_hover;
}

QLabel[statusState="success"] { color: $success; font-weight: bold; }
QLabel[statusState="warning"] { color: $warning; font-weight: bold; }
QLabel[statusState="error"] { color: $danger; font-weight: bold; }
QLabel[statusState="neutral"] { color: $text_muted; font-weight: bold; }
QLabel[statusState="disconnected"] { color: $text_subtle; font-weight: bold; }

QWidget#statusBar {
    background-color: $surface;
    color: $text;
    border: none;
}
QLabel[visualRole="statusBar"] {
    background-color: $surface;
    color: $text;
    border: none;
}
QStatusBar { background-color: $surface; color: $text; border: none; }

QTabWidget::pane {
    background-color: $window;
    border: none;
    border-top: $border_width solid $accent;
}
QTabBar::tab {
    background-color: $surface;
    color: $text;
    font-size: $font_regular;
    font-weight: bold;
    min-width: $tab_min_width;
    padding: $tab_padding;
    border-top: $tab_edge solid transparent;
    border-bottom: $tab_edge solid transparent;
    text-align: center;
}
QTabBar::tab:hover { background-color: $surface_hover; }
QTabBar::tab:selected {
    background-color: $window;
    color: $text_inverse;
    border-bottom-color: $accent;
}

QTableWidget {
    background-color: $surface_table;
    alternate-background-color: $surface_table_alternate;
    border: $border_width solid $border;
    border-radius: $table_border_radius;
    gridline-color: $grid;
    selection-background-color: $accent_soft;
}
QTableWidget::item { color: $text; }
QTableWidget::item:selected { color: $text_inverse; background-color: $accent_soft; }
QHeaderView::section {
    background-color: $surface_header;
    border: none;
    border-bottom: $border_width solid $border_hover;
    padding: $padding_header;
    font-weight: bold;
}

QListWidget#settingsNavigation {
    background-color: $surface_table;
    border: $border_width solid $border;
    border-radius: $radius_medium;
    outline: none;
    padding: $padding_popup;
}
QListWidget#settingsNavigation::item {
    color: $text;
    background-color: transparent;
    border: $border_width solid transparent;
    border-radius: $radius_small;
    margin: $navigation_item_margin;
    padding: $padding_navigation_item;
}
QListWidget#settingsNavigation::item:hover {
    background-color: $surface_hover;
    border-color: $border_hover;
}
QListWidget#settingsNavigation::item:selected {
    color: $accent_text;
    background-color: $surface_selected;
    border-color: $accent_border;
    font-weight: bold;
}

QCheckBox::indicator { width: $indicator_size; height: $indicator_size; }
QCheckBox::indicator:unchecked {
    background-color: $surface_input;
    border: $border_width solid $border_strong;
    border-radius: $radius_tiny;
}
QCheckBox::indicator:checked {
    background-color: $accent;
    border: $border_width solid $border_accent_bright;
    border-radius: $radius_tiny;
}

QSlider[visualRole="valueSlider"]::groove:horizontal {
    background: $grid;
    height: $slider_groove;
    border-radius: $radius_tiny;
}
QSlider[visualRole="valueSlider"]::handle:horizontal {
    background: $accent;
    width: $slider_handle;
    margin: $slider_handle_margin;
    border-radius: $radius_overlay;
}
QSlider[visualRole="valueSlider"]::handle:horizontal:hover { background: $accent_hover; }
QSlider[visualRole="valueSlider"]::sub-page:horizontal {
    background: $accent_hover;
    border-radius: $radius_tiny;
}
QPushButton[visualRole="directionalPad"] {
    background-color: $surface_raised;
    color: $text;
    border: $border_width solid $border_input;
    border-radius: $radius_medium;
    padding: 0;
}
QPushButton[visualRole="directionalPad"]:hover {
    background-color: $surface_hover;
    border-color: $border_hover;
}
QPushButton[visualRole="directionalPad"]:pressed,
QPushButton[visualRole="directionalPad"][controllerActive="true"] {
    background-color: $accent_soft;
    border-color: $accent;
    color: $text_inverse;
}
QScrollBar:vertical { background-color: $window; width: $scrollbar_width; }
QScrollBar::handle:vertical {
    background-color: $border;
    border-radius: $scrollbar_handle_radius;
    min-height: $scrollbar_min_handle;
}
QScrollBar::handle:vertical:hover { background-color: $scrollbar_hover; }
QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical { height: 0; }
QScrollBar:horizontal { background-color: $window; height: $scrollbar_width; }
QScrollBar::handle:horizontal {
    background-color: $border;
    border-radius: $scrollbar_handle_radius;
    min-width: $scrollbar_min_handle;
}
QScrollBar::handle:horizontal:hover { background-color: $scrollbar_hover; }
QScrollBar::add-line:horizontal, QScrollBar::sub-line:horizontal { width: 0; }

QWidget#robotViewOverlay, QWidget#robotButtonOverlay {
    background-color: $surface_overlay;
    border: $border_width solid $border;
    border-radius: $radius_overlay;
}
QLabel[visualRole="overlayTitle"] { color: $text; font-weight: bold; }
QLabel[visualRole="overlayTitleSmall"] {
    color: $text;
    font-size: $font_regular;
    font-weight: bold;
}
QLabel[visualRole="overlayLabel"] { color: $text_muted; }
QLabel[visualRole="overlayLabelSmall"] { color: $text_muted; font-size: $font_regular; }
QLabel[visualRole="overlayValue"] {
    color: $accent_text;
    font-size: $font_overlay_value;
    font-weight: bold;
}

QWidget#batteryIndicator[density="compact"],
QWidget#batteryIndicator[density="regular"] {
    background-color: $surface_overlay;
    border-radius: $radius_overlay;
}
QLabel[visualRole="batteryPercent"] { font-weight: bold; }
QLabel[visualRole="batteryPercent"][density="compact"] { font-size: $font_small; }
QLabel[visualRole="batteryPercent"][density="regular"] { font-size: $font_large; }
QLabel[visualRole="batteryPercent"][batteryLevel="high"] { color: $battery_high; }
QLabel[visualRole="batteryPercent"][batteryLevel="medium"] { color: $battery_medium; }
QLabel[visualRole="batteryPercent"][batteryLevel="low"] { color: $battery_low; }
QLabel[visualRole="batteryPercent"][batteryLevel="unknown"] { color: $battery_unknown; }
QLabel[visualRole="batteryPercent"][density="compact"] { color: $text_strong; }
QLabel[visualRole="batteryVoltage"] { color: $text_muted; font-size: $font_regular; }
QLabel[visualRole="chargingIndicator"] { background: transparent; }
QLabel[visualRole="chargingIndicator"][density="compact"] { font-size: $font_regular; }
QLabel[visualRole="chargingIndicator"][density="regular"] { font-size: $font_icon_button; }
QLabel[visualRole="chargingIndicator"][charging="true"] { color: $battery_charging; }
QLineEdit[captureActive="true"] { border: $capture_border solid $accent; padding: $padding_capture; }
QLabel[visualRole="hint"] { color: $text_muted; font-size: $font_tiny; }
QLabel[visualRole="settingsMetadata"] { color: $text_muted; font-size: $font_tiny; }
QLabel[visualRole="warning"] { color: $danger; font-size: $font_tiny; }
"""


def build_stylesheet(font_scale: float = 1.0) -> str:
    """Build the app stylesheet, scaling typography exactly once at its source."""
    stylesheet = _STYLESHEET_TEMPLATE
    tokens = dict(PALETTE)
    for name, value in QSS_METRICS.items():
        if name.startswith("font_"):
            # Fractional point sizes preserve small scale increments that integer
            # pixel sizes can quantize to the same rendered size.
            points = float(value.removesuffix("px")) * 0.75 * font_scale
            tokens[name] = f"{points:.3f}pt"
        else:
            tokens[name] = value
    for name, value in sorted(tokens.items(), key=lambda item: len(item[0]), reverse=True):
        stylesheet = stylesheet.replace(f"${name}", value)
    return stylesheet


APP_STYLESHEET = build_stylesheet()
