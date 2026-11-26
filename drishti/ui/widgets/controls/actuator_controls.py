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

class LidarControl(QWidget):
    """Widget for toggling lidar power."""

    lidar_toggled = pyqtSignal(bool)

    def __init__(self, parent=None):
        super().__init__(parent)
        self.enabled = False
        self._setup_ui()

    def _setup_ui(self):
        layout = QHBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(8)

        title = QLabel("Lidar")
        title.setStyleSheet("color: #aaa;")
        layout.addWidget(title)

        self.toggle_btn = QPushButton("OFF")
        self.toggle_btn.setCheckable(True)
        self.toggle_btn.setFixedWidth(45)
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
            self.toggle_btn.setStyleSheet(
                "background-color: #4CAF50; color: white; font-weight: bold;"
            )
        else:
            self.toggle_btn.setText("OFF")
            self.toggle_btn.setStyleSheet("background-color: #555; color: #ccc;")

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
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(8)

        title = QLabel("LED")
        title.setStyleSheet("color: #aaa;")
        layout.addWidget(title)

        self.spinbox = QSpinBox()
        self.spinbox.setRange(0, 20)
        self.spinbox.setFixedWidth(50)
        self.spinbox.setFocusPolicy(Qt.ClickFocus)
        self.spinbox.setStyleSheet(
            "QSpinBox { background-color: #3a3a3a; color: #e0e0e0; border: 1px solid #555; }"
        )
        layout.addWidget(self.spinbox)

        self.send_btn = QPushButton("Set")
        self.send_btn.setFixedWidth(35)
        self.send_btn.setStyleSheet("background-color: #555; color: #e0e0e0;")
        self.send_btn.clicked.connect(
            lambda: self.command_changed.emit(self.spinbox.value())
        )
        layout.addWidget(self.send_btn)

        hint = QLabel("0=Off 1=Blue 7=Red")
        hint.setStyleSheet("color: #666; font-size: 8px;")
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
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(4)

        btn_style = "background-color: #555; color: #e0e0e0; padding: 3px 6px;"
        btn_warn = "background-color: #8B4513; color: #e0e0e0; padding: 3px 6px;"

        # MCU row
        mcu_row = QHBoxLayout()
        mcu_label = QLabel("MCU")
        mcu_label.setStyleSheet("color: #aaa;")
        mcu_label.setFixedWidth(45)
        mcu_row.addWidget(mcu_label)

        mcu_wake = QPushButton("Wake")
        mcu_wake.setStyleSheet(btn_style)
        mcu_wake.clicked.connect(lambda: self._send("mcu", "Enable"))
        mcu_row.addWidget(mcu_wake)

        mcu_sleep = QPushButton("Sleep")
        mcu_sleep.setStyleSheet(btn_style)
        mcu_sleep.clicked.connect(lambda: self._send("mcu", "Disable"))
        mcu_row.addWidget(mcu_sleep)

        mcu_reset = QPushButton("Rst Err")
        mcu_reset.setStyleSheet(btn_style)
        mcu_reset.clicked.connect(lambda: self._send("mcu", "Reset"))
        mcu_row.addWidget(mcu_reset)

        layout.addLayout(mcu_row)

        # Charger row
        charger_row = QHBoxLayout()
        charger_label = QLabel("Charger")
        charger_label.setStyleSheet("color: #aaa;")
        charger_label.setFixedWidth(45)
        charger_row.addWidget(charger_label)

        charger_on = QPushButton("ON")
        charger_on.setStyleSheet(btn_style)
        charger_on.clicked.connect(lambda: self._send("charger", "Enable"))
        charger_row.addWidget(charger_on)

        charger_off = QPushButton("OFF")
        charger_off.setStyleSheet(btn_style)
        charger_off.clicked.connect(lambda: self._send("charger", "Disable"))
        charger_row.addWidget(charger_off)

        charger_row.addStretch()
        layout.addLayout(charger_row)

        # Board row
        board_row = QHBoxLayout()
        board_label = QLabel("Board")
        board_label.setStyleSheet("color: #aaa;")
        board_label.setFixedWidth(45)
        board_row.addWidget(board_label)

        board_on = QPushButton("ON")
        board_on.setStyleSheet(btn_style)
        board_on.clicked.connect(lambda: self._send("main_board", "Enable"))
        board_row.addWidget(board_on)

        board_off = QPushButton("OFF")
        board_off.setStyleSheet(btn_warn)
        board_off.clicked.connect(lambda: self._send("main_board", "Disable"))
        board_row.addWidget(board_off)

        board_restart = QPushButton("Restart")
        board_restart.setStyleSheet(btn_warn)
        board_restart.clicked.connect(lambda: self._send("main_board", "Reset"))
        board_row.addWidget(board_restart)

        layout.addLayout(board_row)

        # Warning
        warn = QLabel("OFF/Restart terminates daemon!")
        warn.setStyleSheet("color: #ff6b6b; font-size: 8px;")
        layout.addWidget(warn)

    def _send(self, component_id: str, action_type: str):
        self.command_requested.emit(
            {
                "type": "ComponentControl",
                "id": component_id,
                "action": {"type": action_type},
            }
        )
