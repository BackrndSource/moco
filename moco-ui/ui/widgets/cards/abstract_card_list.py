"""Shared selection and scrolling behavior for card-based lists."""

from enum import Enum
from typing import Callable, Generic, TypeVar

from PyQt5.QtCore import Qt, pyqtSignal
from PyQt5.QtWidgets import (
    QAbstractButton,
    QLabel,
    QGridLayout,
    QScrollArea,
    QStyle,
    QVBoxLayout,
    QWidget,
)

from ui.theme.metrics import CARD_LIST_GAP, CARD_LIST_MARGINS, ZERO_MARGINS
from ui.theme.layouts import configure_layout


class CardSelectionMode(str, Enum):
    """Selection modes supported by :class:`AbstractCardList`."""

    NONE = "none"
    SINGLE = "single"
    MULTIPLE = "multiple"


ItemT = TypeVar("ItemT")


class AbstractCardList(QWidget, Generic[ItemT]):
    """Base list for selectable cards with shared selection and scroll logic.

    Subclasses provide a stable string key for each item and a button widget
    that presents it. Selection changes emit a tuple of selected keys; cards
    receive a ``selected`` dynamic property for their visual state.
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
        column_count: int = 1,
        sort_key: Callable[[ItemT], object] | None = None,
        parent=None,
    ):
        if type(self) is AbstractCardList:
            raise TypeError("AbstractCardList must be subclassed")
        if not isinstance(selection_mode, CardSelectionMode):
            raise ValueError(f"Unknown card selection mode: {selection_mode!r}")
        if (
            not isinstance(column_count, int)
            or isinstance(column_count, bool)
            or column_count < 1
        ):
            raise ValueError("Card list column count must be a positive integer.")
        super().__init__(parent)
        self._selection_mode = selection_mode
        self._allow_empty_selection = allow_empty_selection
        self._column_count = column_count
        self._sort_key = sort_key
        self._cards: dict[str, QWidget] = {}
        self._selected_keys: set[str] = set()

        layout = QVBoxLayout(self)
        configure_layout(layout, margins=ZERO_MARGINS)
        self.scroll_area = QScrollArea()
        self.scroll_area.setWidgetResizable(True)
        self.scroll_area.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)

        self._container = QWidget()
        self._cards_layout = QGridLayout(self._container)
        configure_layout(
            self._cards_layout,
            margins=CARD_LIST_MARGINS,
            spacing=CARD_LIST_GAP,
        )
        for column in range(column_count):
            self._cards_layout.setColumnStretch(column, 1)
        self._empty_label = QLabel(empty_message)
        self._empty_label.setWordWrap(True)
        self.scroll_area.setWidget(self._container)
        self.scroll_area.verticalScrollBar().rangeChanged.connect(
            self._update_scrollbar_margin
        )
        layout.addWidget(self.scroll_area)

    def _update_scrollbar_margin(self, minimum: int, maximum: int):
        left, top, base_right, bottom = CARD_LIST_MARGINS
        scrollbar_margin = (
            self.scroll_area.style().pixelMetric(QStyle.PM_ScrollBarExtent)
            if maximum > minimum
            else 0
        )
        self._cards_layout.setContentsMargins(
            left, top, base_right + scrollbar_margin, bottom
        )

    @property
    def selected_keys(self) -> tuple[str, ...]:
        return tuple(key for key in self._cards if key in self._selected_keys)

    def set_items(
        self,
        items: list[ItemT] | tuple[ItemT, ...],
        selected_keys: tuple[str, ...] | list[str] | None = None,
    ) -> tuple[str, ...]:
        """Replace list contents and restore the requested selection if possible."""
        items = self._sort_items(items)
        keys = tuple(self._item_key(item) for item in items)
        if any(not key for key in keys) or len(set(keys)) != len(keys):
            raise ValueError("Card list item keys must be non-empty and unique.")
        item_keys = set(keys)

        for row in range(self._cards_layout.rowCount()):
            self._cards_layout.setRowStretch(row, 0)
        while self._cards_layout.count():
            entry = self._cards_layout.takeAt(0)
            widget = entry.widget()
            if widget is self._empty_label:
                widget.setParent(None)
            elif widget is not None:
                widget.deleteLater()
        self._cards.clear()
        self._selected_keys.clear()

        if not items:
            self._cards_layout.addWidget(
                self._empty_label, 0, 0, 1, self._column_count
            )
            self._cards_layout.setRowStretch(1, 1)
            return ()

        if selected_keys is None:
            selected = (
                {keys[0]}
                if self._selection_mode is not CardSelectionMode.NONE
                and not self._allow_empty_selection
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
        elif (
            self._selection_mode is CardSelectionMode.MULTIPLE
            and not self._allow_empty_selection
            and not selected
        ):
            selected = {keys[0]}

        for index, (item, key) in enumerate(zip(items, keys)):
            card = self._create_card(item)
            if not isinstance(card, QWidget):
                raise TypeError("_create_card() must return a QWidget")
            selectable = self._selection_mode is not CardSelectionMode.NONE
            if selectable and not isinstance(card, QAbstractButton):
                raise TypeError("Selectable cards must be QAbstractButton widgets")
            if isinstance(card, QAbstractButton):
                card.setCheckable(False)
            self._cards[key] = card
            if selectable:
                card.clicked.connect(
                    lambda _checked=False, card_key=key: self._handle_card_clicked(
                        card_key
                    )
                )
            row, column = divmod(index, self._column_count)
            self._cards_layout.addWidget(card, row, column)
            if isinstance(card, QAbstractButton):
                self._set_card_selected(card, key in selected)
        self._selected_keys = set(selected)
        self._cards_layout.setRowStretch(
            (len(items) + self._column_count - 1) // self._column_count,
            1,
        )
        return self.selected_keys

    def _sort_items(self, items) -> tuple[ItemT, ...]:
        """Apply this list's optional ordering whenever its items are replaced."""
        items = tuple(items)
        if self._sort_key is None:
            return items
        return tuple(sorted(items, key=self._sort_key))

    def set_column_count(self, column_count: int):
        """Reflow existing cards into a different number of grid columns."""
        if not isinstance(column_count, int) or isinstance(column_count, bool) or column_count < 1:
            raise ValueError("Card list column count must be a positive integer.")
        if column_count == self._column_count:
            return

        self._column_count = column_count
        for column in range(max(column_count, self._cards_layout.columnCount())):
            self._cards_layout.setColumnStretch(column, int(column < column_count))
        for row in range(self._cards_layout.rowCount()):
            self._cards_layout.setRowStretch(row, 0)

        if not self._cards:
            self._cards_layout.removeWidget(self._empty_label)
            self._cards_layout.addWidget(
                self._empty_label, 0, 0, 1, self._column_count
            )
            self._cards_layout.setRowStretch(1, 1)
            return

        cards = tuple(self._cards.values())
        for card in cards:
            self._cards_layout.removeWidget(card)
        for index, card in enumerate(cards):
            row, column = divmod(index, self._column_count)
            self._cards_layout.addWidget(card, row, column)
        self._cards_layout.setRowStretch(
            (len(cards) + self._column_count - 1) // self._column_count,
            1,
        )

    def _handle_card_clicked(self, key: str):
        if self._selection_mode is CardSelectionMode.NONE:
            return

        if self._selection_mode is CardSelectionMode.SINGLE:
            if key in self._selected_keys:
                if self._allow_empty_selection:
                    self._selected_keys.clear()
            else:
                self._selected_keys = {key}
        elif key in self._selected_keys:
            if self._allow_empty_selection or len(self._selected_keys) > 1:
                self._selected_keys.remove(key)
        else:
            self._selected_keys.add(key)

        for card_key, card in self._cards.items():
            self._set_card_selected(card, card_key in self._selected_keys)

        self.selection_changed.emit(self.selected_keys)

    @staticmethod
    def _set_card_selected(card: QAbstractButton, selected: bool):
        if card.property("selected") == selected:
            return
        card.setProperty("selected", selected)
        card.style().unpolish(card)
        card.style().polish(card)
        card.update()

    def _item_key(self, item: ItemT) -> str:
        raise NotImplementedError

    def _create_card(self, item: ItemT) -> QAbstractButton:
        raise NotImplementedError
