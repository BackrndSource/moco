"""Shared selection and scrolling behavior for card-based lists."""

from enum import Enum
from typing import Generic, TypeVar

from PyQt5.QtCore import Qt, pyqtSignal
from PyQt5.QtWidgets import (
    QAbstractButton,
    QButtonGroup,
    QLabel,
    QScrollArea,
    QVBoxLayout,
    QWidget,
)


class CardSelectionMode(str, Enum):
    """Selection modes supported by :class:`AbstractCardList`."""

    NONE = "none"
    SINGLE = "single"
    MULTIPLE = "multiple"


ItemT = TypeVar("ItemT")


class AbstractCardList(QWidget, Generic[ItemT]):
    """Base list for selectable cards with shared selection and scroll logic.

    Subclasses provide a stable string key for each item and a checkable button
    widget that presents it. Selection changes emit a tuple of selected keys.
    """

    selection_changed = pyqtSignal(object)

    def __init_subclass__(cls, **kwargs):
        super().__init_subclass__(**kwargs)
        for method_name in ("_item_key", "_create_card"):
            if getattr(cls, method_name) is getattr(AbstractCardList, method_name):
                raise TypeError(
                    f"{cls.__name__} must implement {method_name}()"
                )

    def __init__(
        self,
        empty_message: str,
        selection_mode: CardSelectionMode = CardSelectionMode.SINGLE,
        allow_empty_selection: bool = False,
        parent=None,
    ):
        if type(self) is AbstractCardList:
            raise TypeError("AbstractCardList must be subclassed")
        if not isinstance(selection_mode, CardSelectionMode):
            raise ValueError(f"Unknown card selection mode: {selection_mode!r}")
        super().__init__(parent)
        self._selection_mode = selection_mode
        self._allow_empty_selection = allow_empty_selection
        self._button_group = QButtonGroup(self)
        self._button_group.setExclusive(selection_mode is CardSelectionMode.SINGLE)
        self._cards: dict[str, QAbstractButton] = {}

        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        self.scroll_area = QScrollArea()
        self.scroll_area.setWidgetResizable(True)
        self.scroll_area.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        self.scroll_area.setStyleSheet("QScrollArea { border: none; }")

        self._container = QWidget()
        self._cards_layout = QVBoxLayout(self._container)
        self._cards_layout.setContentsMargins(0, 2, 0, 2)
        self._cards_layout.setSpacing(8)
        self._empty_label = QLabel(empty_message)
        self._empty_label.setWordWrap(True)
        self.scroll_area.setWidget(self._container)
        layout.addWidget(self.scroll_area)

    @property
    def selected_keys(self) -> tuple[str, ...]:
        return tuple(key for key, card in self._cards.items() if card.isChecked())

    def set_items(
        self,
        items: list[ItemT] | tuple[ItemT, ...],
        selected_keys: tuple[str, ...] | list[str] | None = None,
    ) -> tuple[str, ...]:
        """Replace list contents and restore the requested selection if possible."""
        items = tuple(items)
        keys = tuple(self._item_key(item) for item in items)
        if any(not key for key in keys) or len(set(keys)) != len(keys):
            raise ValueError("Card list item keys must be non-empty and unique.")
        item_keys = set(keys)

        while self._cards_layout.count():
            entry = self._cards_layout.takeAt(0)
            widget = entry.widget()
            if widget is self._empty_label:
                widget.setParent(None)
            elif widget is not None:
                self._button_group.removeButton(widget)
                widget.deleteLater()
        self._cards.clear()

        if not items:
            self._cards_layout.addWidget(self._empty_label)
            self._cards_layout.addStretch(1)
            return ()

        if selected_keys is None:
            selected = (
                {keys[0]}
                if (
                    self._selection_mode is CardSelectionMode.SINGLE
                    and not self._allow_empty_selection
                )
                else set()
            )
        else:
            selected = set(selected_keys) & item_keys
        if self._selection_mode is CardSelectionMode.NONE:
            selected = set()
        if self._selection_mode is CardSelectionMode.SINGLE:
            if selected:
                selected = {next(key for key in keys if key in selected)}
            elif not self._allow_empty_selection:
                selected = {keys[0]}

        for item, key in zip(items, keys):
            card = self._create_card(item)
            if not isinstance(card, QAbstractButton):
                raise TypeError("_create_card() must return a QAbstractButton")
            selectable = self._selection_mode is not CardSelectionMode.NONE
            card.setCheckable(selectable)
            if selectable:
                self._button_group.addButton(card)
            self._cards[key] = card
            if selectable:
                card.clicked.connect(
                    lambda _checked=False: self.selection_changed.emit(
                        self.selected_keys
                    )
                )
            self._cards_layout.addWidget(card)
            if selectable:
                card.setChecked(key in selected)
        self._cards_layout.addStretch(1)
        return self.selected_keys

    def _item_key(self, item: ItemT) -> str:
        raise NotImplementedError

    def _create_card(self, item: ItemT) -> QAbstractButton:
        raise NotImplementedError
