from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QAbstractItemView, QHeaderView, QPushButton, QStyledItemDelegate, QStyleOptionViewItem, QTableWidget,
)


class FirstColumnPaddingDelegate(QStyledItemDelegate):
    def paint(self, painter, option, index) -> None:
        padded_option = QStyleOptionViewItem(option)
        padded_option.rect.adjust(10, 0, 0, 0)
        super().paint(painter, padded_option, index)


def set_primary_button(button: QPushButton) -> None:
    button.setProperty("primary", True)
    button.style().unpolish(button)
    button.style().polish(button)


def configure_data_table(
    table: QTableWidget,
    column_widths: list[int],
    stretch_column: int | None = None,
) -> None:
    table.setAlternatingRowColors(True)
    table.setShowGrid(False)
    table.setWordWrap(False)
    table.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
    table.setSelectionMode(QAbstractItemView.SelectionMode.SingleSelection)
    table.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
    table.setHorizontalScrollMode(QAbstractItemView.ScrollMode.ScrollPerPixel)
    table.setVerticalScrollMode(QAbstractItemView.ScrollMode.ScrollPerPixel)
    table.verticalHeader().setVisible(False)
    table.verticalHeader().setDefaultSectionSize(42)
    table.setItemDelegateForColumn(0, FirstColumnPaddingDelegate(table))
    header = table.horizontalHeader()
    header.setMinimumHeight(40)
    header.setMinimumSectionSize(90)
    header.setDefaultAlignment(Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter)
    for column, width in enumerate(column_widths):
        table.setColumnWidth(column, width)
        header.setSectionResizeMode(column, QHeaderView.ResizeMode.Interactive)
    if stretch_column is not None:
        header.setSectionResizeMode(stretch_column, QHeaderView.ResizeMode.Stretch)
