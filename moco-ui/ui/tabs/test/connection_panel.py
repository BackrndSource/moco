"""Robot and controller selectors used by the Test tab."""

from PyQt5.QtWidgets import (
    QComboBox,
    QGroupBox,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QSpinBox,
    QSizePolicy,
    QVBoxLayout,
    QWidget,
)

from ui.theme.layouts import configure_layout
from ui.theme.metrics import SPACE_MD, ZERO_MARGINS


class ConnectionPanel(QWidget):
    """Present robot connection settings beside the active controller choice."""

    def __init__(self, port: int, parent=None):
        super().__init__(parent)
        self.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Maximum)
        row = QHBoxLayout(self)
        configure_layout(row, margins=ZERO_MARGINS, spacing=SPACE_MD)

        robot_group = QGroupBox("Conexión del robot", self)
        robot_layout = QVBoxLayout(robot_group)
        robot_row = QHBoxLayout()
        robot_row.addWidget(QLabel("Robot IPv4:"))
        self.robot_selector = QComboBox()
        self.robot_selector.setObjectName("robotSelector")
        self.robot_selector.setEditable(True)
        self.robot_selector.setInsertPolicy(QComboBox.NoInsert)
        self.robot_selector.setPlaceholderText("Selecciona un robot o escribe una IP")
        self.robot_selector.setToolTip("Elige un robot del manager o escribe cualquier IP IPv4")
        robot_row.addWidget(self.robot_selector, 1)
        robot_row.addWidget(QLabel("Puerto:"))
        self.port_selector = QSpinBox()
        self.port_selector.setObjectName("portSelector")
        self.port_selector.setRange(1, 65535)
        self.port_selector.setValue(port)
        self.port_selector.setToolTip("Puerto TCP de SangamIO")
        robot_row.addWidget(self.port_selector)
        self.connect_button = QPushButton("Conectar")
        self.connect_button.setObjectName("testConnectionButton")
        robot_row.addWidget(self.connect_button)
        robot_layout.addLayout(robot_row)

        controller_group = QGroupBox("Conexión del controlador", self)
        controller_row = QHBoxLayout(controller_group)
        controller_row.addWidget(QLabel("Controlador:"))
        self.controller_selector = QComboBox()
        self.controller_selector.setObjectName("robotSelector")
        self.controller_selector.setToolTip("Controlador que manejará el robot")
        controller_row.addWidget(self.controller_selector, 1)

        row.addWidget(robot_group, 2)
        row.addWidget(controller_group, 1)
