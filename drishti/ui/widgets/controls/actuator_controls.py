"""Standalone actuator and power controls used by the control panel."""

from PyQt5.QtCore import Qt, pyqtSignal
from PyQt5.QtWidgets import (
    QHBoxLayout,
    QLabel,
    QPushButton,
    QSpinBox,
    QVBoxLayout,
    QWidget,
)
from ui.theme import set_button_variant
from ui.theme.metrics import (
    LED_SEND_BUTTON_WIDTH,
    LED_SPINBOX_WIDTH,
    LIDAR_TOGGLE_WIDTH,
    POWER_ROW_LABEL_WIDTH,
    SPACE_CARD,
    SPACE_SM,
    SPACE_XS,
    ZERO_MARGINS,
)


class LidarControl(QWidget):
    """Widget for toggling lidar power."""

    lidar_toggled = pyqtSignal(bool)

    def __init__(self, parent=None):
        super().__init__(parent)
        self.enabled = False
        self._setup_ui()

    def _setup_ui(self):
        layout = QHBoxLayout(self)
        layout.setContentsMargins(*ZERO_MARGINS)
        layout.setSpacing(SPACE_CARD)

        title = QLabel("Lidar")
        title.setProperty("visualRole", "mutedLabel")
        layout.addWidget(title)

        self.toggle_btn = QPushButton("OFF")
        self.toggle_btn.setCheckable(True)
        self.toggle_btn.setFixedWidth(LIDAR_TOGGLE_WIDTH)
        set_button_variant(self.toggle_btn, "secondary", compact=True)
        self.toggle_btn.clicked.connect(self._on_toggle)
        self._update_toggle_style()
        layout.addWidget(self.toggle_btn)

        layout.addStretch()

    def _on_toggle(self):
        self.enabled = self.toggle_btn.isChecked()
        self._update_toggle_style()
        self.lidar_toggled.emit(self.enabled)

    def _update_toggle_style(self):
        if self.enabled:
            self.toggle_btn.setText("ON")
            set_button_variant(self.toggle_btn, "active", compact=True)
        else:
            self.toggle_btn.setText("OFF")
            set_button_variant(self.toggle_btn, "secondary", compact=True)

    def set_enabled(self, enabled: bool):
        self.enabled = enabled
        self.toggle_btn.setChecked(enabled)
        self._update_toggle_style()


class LEDControl(QWidget):
    """LED mode control."""

    command_changed = pyqtSignal(int)

    def __init__(self, parent=None):
        super().__init__(parent)
        self._setup_ui()

    def _setup_ui(self):
        layout = QHBoxLayout(self)
        layout.setContentsMargins(*ZERO_MARGINS)
        layout.setSpacing(SPACE_CARD)

        title = QLabel("LED")
        title.setProperty("visualRole", "mutedLabel")
        layout.addWidget(title)

        self.spinbox = QSpinBox()
        self.spinbox.setRange(0, 20)
        self.spinbox.setFixedWidth(LED_SPINBOX_WIDTH)
        self.spinbox.setFocusPolicy(Qt.ClickFocus)
        layout.addWidget(self.spinbox)

        self.send_btn = QPushButton("Set")
        self.send_btn.setFixedWidth(LED_SEND_BUTTON_WIDTH)
        set_button_variant(self.send_btn, "secondary", compact=True)
        self.send_btn.clicked.connect(
            lambda: self.command_changed.emit(self.spinbox.value())
        )
        layout.addWidget(self.send_btn)

        hint = QLabel("0=Off 1=Blue 7=Red")
        hint.setProperty("visualRole", "hint")
        layout.addWidget(hint)

        layout.addStretch()

class PowerControl(QWidget):
    """Power management controls."""

    command_requested = pyqtSignal(dict)

    def __init__(self, parent=None):
        super().__init__(parent)
        self._setup_ui()

    def _setup_ui(self):
        layout = QVBoxLayout(self)
        layout.setContentsMargins(*ZERO_MARGINS)
        layout.setSpacing(SPACE_XS)

        # MCU row
        mcu_row = QHBoxLayout()
        mcu_row.setSpacing(SPACE_SM)
        mcu_label = QLabel("MCU")
        mcu_label.setProperty("visualRole", "mutedLabel")
        mcu_label.setFixedWidth(POWER_ROW_LABEL_WIDTH)
        mcu_row.addWidget(mcu_label)

        mcu_wake = QPushButton("Wake")
        set_button_variant(mcu_wake, "secondary", compact=True)
        mcu_wake.clicked.connect(lambda: self._send("mcu", "Enable"))
        mcu_row.addWidget(mcu_wake)

        mcu_sleep = QPushButton("Sleep")
        set_button_variant(mcu_sleep, "secondary", compact=True)
        mcu_sleep.clicked.connect(lambda: self._send("mcu", "Disable"))
        mcu_row.addWidget(mcu_sleep)

        mcu_reset = QPushButton("Rst Err")
        set_button_variant(mcu_reset, "secondary", compact=True)
        mcu_reset.clicked.connect(lambda: self._send("mcu", "Reset"))
        mcu_row.addWidget(mcu_reset)

        layout.addLayout(mcu_row)

        # Charger row
        charger_row = QHBoxLayout()
        charger_row.setSpacing(SPACE_SM)
        charger_label = QLabel("Charger")
        charger_label.setProperty("visualRole", "mutedLabel")
        charger_label.setFixedWidth(POWER_ROW_LABEL_WIDTH)
        charger_row.addWidget(charger_label)

        charger_on = QPushButton("ON")
        set_button_variant(charger_on, "secondary", compact=True)
        charger_on.clicked.connect(lambda: self._send("charger", "Enable"))
        charger_row.addWidget(charger_on)

        charger_off = QPushButton("OFF")
        set_button_variant(charger_off, "secondary", compact=True)
        charger_off.clicked.connect(lambda: self._send("charger", "Disable"))
        charger_row.addWidget(charger_off)

        charger_row.addStretch()
        layout.addLayout(charger_row)

        # Board row
        board_row = QHBoxLayout()
        board_row.setSpacing(SPACE_SM)
        board_label = QLabel("Board")
        board_label.setProperty("visualRole", "mutedLabel")
        board_label.setFixedWidth(POWER_ROW_LABEL_WIDTH)
        board_row.addWidget(board_label)

        board_on = QPushButton("ON")
        set_button_variant(board_on, "secondary", compact=True)
        board_on.clicked.connect(lambda: self._send("main_board", "Enable"))
        board_row.addWidget(board_on)

        board_off = QPushButton("OFF")
        set_button_variant(board_off, "danger", compact=True)
        board_off.clicked.connect(lambda: self._send("main_board", "Disable"))
        board_row.addWidget(board_off)

        board_restart = QPushButton("Restart")
        set_button_variant(board_restart, "danger", compact=True)
        board_restart.clicked.connect(lambda: self._send("main_board", "Reset"))
        board_row.addWidget(board_restart)

        layout.addLayout(board_row)

        # Warning
        warn = QLabel("OFF/Restart terminates daemon!")
        warn.setProperty("visualRole", "warning")
        layout.addWidget(warn)

    def _send(self, component_id: str, action_type: str):
        self.command_requested.emit(
            {
                "type": "ComponentControl",
                "id": component_id,
                "action": {"type": action_type},
            }
        )
