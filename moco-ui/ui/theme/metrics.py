"""Shared layout measurements for the application interface."""

from types import MappingProxyType

SPACE_TIGHT = 2
SPACE_XS = 4
SPACE_SM = 6
SPACE_CARD = 8
SPACE_MD = 10
SPACE_XL = 12
SPACE_LG = 16
SPACE_NONE = 0

ZERO_MARGINS = (0, 0, 0, 0)
CONTENT_MARGINS = (22, 18, 22, 10)
STATUS_BAR_MARGINS = (22, 4, 22, 4)
STATUS_BAR_SPACING = SPACE_LG
CARD_MARGINS = (SPACE_CARD, SPACE_CARD, SPACE_CARD, SPACE_CARD)
COMPACT_CARD_MARGINS = (SPACE_CARD, SPACE_XS, SPACE_CARD, SPACE_XS)
MANAGED_CARD_MARGINS = (SPACE_CARD, SPACE_SM, SPACE_CARD, SPACE_SM)
CONTROLLER_ASSIGNMENT_MARGINS = (SPACE_CARD, 7, SPACE_CARD, 7)
CARD_LIST_MARGINS = (0, 2, 0, 2)
CARD_LIST_GAP = SPACE_CARD
OVERLAY_MARGINS = (SPACE_CARD, SPACE_CARD, SPACE_CARD, SPACE_CARD)
OVERLAY_COUNTER_MARGINS = (SPACE_MD, SPACE_CARD, SPACE_MD, SPACE_CARD)
CONTROL_PANEL_CONTENT_MARGINS = (5, 5, 5, 5)
CONTROLLER_DEVICE_PANEL_MARGINS = (5, 8, 5, 8)
ICON_BUTTON_SIZE = 32
ACTUATOR_LABEL_WIDTH = 74
ACTUATOR_TOGGLE_WIDTH = 52
ACTUATOR_SLIDER_MIN_WIDTH = 90
POWER_ROW_LABEL_WIDTH = 45
LIDAR_TOGGLE_WIDTH = 45
LED_SPINBOX_WIDTH = 50
LED_SEND_BUTTON_WIDTH = 35

CONTROL_PANEL_WIDTH = 300
CONTROL_PANEL_CONTENT_WIDTH = 292
MANAGED_MOTION_PANEL_WIDTH = 242
MANAGED_MOTION_BUTTON_HEIGHT = 24
MOTION_JOYSTICK_SIZE = 96
MOTION_BUTTON_HEIGHT = 28
ROBOT_VIEW_SELECTOR_SIZE = (96, 172)
ROBOT_BUTTON_COUNTER_SIZE = (120, 70)
ROBOT_OVERLAY_INSET = 10
DISCOVERY_CARD_ICON_SIZE = (54, 54)
CONTROLLER_CARD_IMAGE_SIZE = (66, 66)
CONTROLLER_CARD_IMAGE_PIXMAP_SIZE = (62, 62)
CONTROLLER_LIST_MIN_WIDTH = 300
MANAGED_ROBOT_CARD_MIN_WIDTH = 410
DISCOVERY_BADGE_HEIGHT = 16
ROBOT_CONNECTION_LABEL_SIZE = (86, 18)
ROBOT_REMOVE_BUTTON_SIZE = (25, 25)
BATTERY_CHARGING_LABEL_WIDTH = 14
VALUE_SLIDER_LABEL_EXTRA_WIDTH = 8
JOYSTICK_PREVIEW_SIZE = 90

BATTERY_BAR_HEIGHT = 16
BATTERY_COMPACT_HEIGHT = 22
BATTERY_COMPACT_BAR_WIDTH = 48
BATTERY_REGULAR_SIZE = (130, 48)
BATTERY_COMPACT_MARGINS = (5, 3, 5, 3)
BATTERY_REGULAR_MARGINS = (8, 5, 8, 5)
BATTERY_COMPACT_SPACING = SPACE_TIGHT
BATTERY_REGULAR_SPACING = SPACE_XS

QSS_METRICS = MappingProxyType(
    {
        "font_tiny": "9px",
        "font_small": "10px",
        "font_regular": "11px",
        "font_detail": "12px",
        "font_card_title": "14px",
        "font_large": "18px",
        "font_icon": "20px",
        "font_overlay_value": "14px",
        "font_remove": "15px",
        "font_icon_button": "14px",
        "radius_tiny": "3px",
        "radius_small": "4px",
        "radius_medium": "5px",
        "radius_badge": "6px",
        "radius_overlay": "7px",
        "radius_large": "8px",
        "radius_card": "9px",
        "radius_icon": "11px",
        "border_width": "1px",
        "padding_group": "14px 12px 12px 12px",
        "padding_title": "0 6px",
        "padding_input": "7px",
        "padding_button": "8px 14px",
        "padding_button_compact": "4px 8px",
        "padding_button_icon": "0",
        "padding_card": "6px",
        "padding_badge": "0 6px",
        "padding_image": "2px",
        "padding_header": "8px",
        "padding_menu_item": "6px 22px 6px 10px",
        "padding_tooltip": "4px 7px",
        "padding_capture": "6px",
        "group_title_offset": "12px",
        "group_top_margin": "12px",
        "tab_min_width": "124px",
        "tab_padding": "4px 14px",
        "tab_edge": "4px",
        "indicator_size": "16px",
        "icon_button_size": "14px",
        "slider_groove": "6px",
        "slider_handle": "14px",
        "slider_handle_margin": "-4px 0",
        "scrollbar_width": "8px",
        "scrollbar_min_handle": "20px",
        "scrollbar_handle_radius": "4px",
        "capture_border": "2px",
        "table_border_radius": "5px",
        "combo_drop_width": "22px",
        "padding_popup": "2px",
        "padding_navigation_item": "9px 10px",
        "navigation_item_margin": "2px",
        "widget_spacing": "5px",
    }
)
