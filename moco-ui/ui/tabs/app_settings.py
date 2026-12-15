"""General application settings page."""

from PyQt5.QtCore import Qt
from PyQt5.QtWidgets import (
    QCheckBox, QDoubleSpinBox, QFormLayout, QGroupBox, QHBoxLayout, QLabel, QListWidget,
    QPushButton, QSpinBox, QStackedWidget, QVBoxLayout, QWidget,
)

from core.settings.model import DEFAULT_SETTINGS, SETTING_FIELDS
from ui.tabs.base import BaseTab
from ui.theme import set_button_variant, set_status_state
from ui.theme.metrics import SPACE_MD, SPACE_SM, ZERO_MARGINS
from ui.widgets.common.scale_slider import ScaleSlider


class AppSettingsTab(BaseTab):
    """Edit general settings; descriptions are available as hover tooltips."""

    def __init__(self, settings_manager, parent=None):
        super().__init__(parent)
        self.settings_manager = settings_manager
        self._editors = {}
        body = QHBoxLayout()
        body.setSpacing(SPACE_MD)
        self.navigation = QListWidget()
        self.navigation.setObjectName("settingsNavigation")
        self.navigation.setFixedWidth(230)
        self.pages = QStackedWidget()
        sections = {}
        for key, definition in SETTING_FIELDS.items():
            sections.setdefault(definition.metadata["section"], []).append(
                (key, definition)
            )
        for title, fields in sections.items():
            self.navigation.addItem(title)
            page = QWidget()
            page_layout = QVBoxLayout(page)
            page_layout.setContentsMargins(*ZERO_MARGINS)
            group = QGroupBox(title)
            form = QFormLayout(group)
            form.setHorizontalSpacing(SPACE_MD)
            form.setVerticalSpacing(SPACE_SM)
            for key, definition in fields:
                metadata = definition.metadata
                default = getattr(DEFAULT_SETTINGS, key)
                description = metadata["description"]
                label = QLabel(metadata["label"])
                label.setToolTip(description)
                label_details = QWidget()
                details_layout = QVBoxLayout(label_details)
                details_layout.setContentsMargins(0, 0, 0, 0)
                details_layout.setSpacing(0)
                details_layout.addWidget(label)
                default_text = QLabel(
                    f"{key} ({default})"
                )
                default_text.setProperty("visualRole", "settingsMetadata")
                default_text.setToolTip(description)
                details_layout.addWidget(default_text)
                if metadata.get("editor") == "slider":
                    editor = ScaleSlider(settings_manager.get(key))
                    editor.value_committed.connect(
                        lambda value, setting_key=key:
                            settings_manager.set(setting_key, value)
                    )
                elif isinstance(default, bool):
                    editor = QCheckBox()
                    editor.setChecked(settings_manager.get(key))
                    editor.toggled.connect(
                        lambda checked, setting_key=key:
                            settings_manager.set(setting_key, checked)
                    )
                elif isinstance(default, int):
                    editor = QSpinBox()
                    editor.setRange(
                        int(metadata["minimum"]), int(metadata["maximum"])
                    )
                else:
                    editor = QDoubleSpinBox()
                    editor.setRange(metadata["minimum"], metadata["maximum"])
                    editor.setDecimals(metadata["decimals"] or 2)
                    editor.setSingleStep(metadata["step"] or 0.1)
                if (
                    not isinstance(default, bool)
                    and metadata.get("editor") != "slider"
                    and metadata["suffix"]
                ):
                    editor.setSuffix(metadata["suffix"])
                editor.setToolTip(description)
                if not isinstance(default, bool) and metadata.get("editor") != "slider":
                    editor.setValue(settings_manager.get(key))
                    editor.valueChanged.connect(
                        lambda value, setting_key=key:
                            settings_manager.set(setting_key, value)
                    )
                self._editors[key] = editor
                form.addRow(label_details, editor)
            page_layout.addWidget(group)
            reset_button = QPushButton("Restaurar valores predeterminados")
            set_button_variant(reset_button, "secondary")
            section_keys = tuple(key for key, _definition in fields)
            reset_button.clicked.connect(
                lambda _checked=False, keys=section_keys:
                    settings_manager.reset_to_defaults(keys)
            )
            page_layout.addWidget(reset_button, 0, Qt.AlignLeft)
            page_layout.addStretch(1)
            self.pages.addWidget(page)
        body.addWidget(self.navigation)
        body.addWidget(self.pages, 1)
        self.content_layout.addLayout(body)
        self.navigation.currentRowChanged.connect(self.pages.setCurrentIndex)
        self.navigation.setCurrentRow(0)
        settings_manager.setting_changed.connect(self._update_editor)
        settings_manager.save_failed.connect(self._show_save_error)

    def _update_editor(self, key, value):
        editor = self._editors.get(key)
        if editor is None:
            return
        if isinstance(editor, QCheckBox):
            if editor.isChecked() == value:
                return
            editor.blockSignals(True)
            editor.setChecked(value)
            editor.blockSignals(False)
            return
        if isinstance(editor, ScaleSlider):
            if editor.value() != value:
                editor.setValue(value)
            return
        if editor.value() == value:
            return
        editor.blockSignals(True)
        editor.setValue(value)
        editor.blockSignals(False)

    def _show_save_error(self, message):
        set_status_state(self.status_label, "error")
        self.status_label.setText(f"No se pudieron guardar los ajustes: {message}")
