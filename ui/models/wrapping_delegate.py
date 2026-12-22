from PyQt6.QtCore import QSize, Qt
from PyQt6.QtWidgets import (
    QStyleOptionViewItem,
    QStyledItemDelegate,
)


class WrappingDelegate(QStyledItemDelegate):
    """Word-wrapping delegate whose row height is capped
    at ``max_lines`` lines of text.

    Attach to one column via
    ``view.setItemDelegateForColumn(col, delegate)``. The delegate
    queries ``view.columnWidth(col)`` so wrapped heights stay correct
    as the user resizes columns.
    """

    HORIZONTAL_PADDING = 8
    VERTICAL_PADDING = 6

    def __init__(
        self, view, max_lines: int = 2, parent=None
    ):
        super().__init__(parent)
        self._view = view
        self._max_lines = max_lines

    # Force the default paint path to wrap.
    def initStyleOption(self, option, index):
        super().initStyleOption(option, index)
        option.features |= (
            QStyleOptionViewItem.ViewItemFeature.WrapText
        )

    def sizeHint(self, option, index):
        text = str(
            index.data(Qt.ItemDataRole.DisplayRole) or ""
        )
        fm = option.fontMetrics
        line_h = fm.lineSpacing()

        width = self._view.columnWidth(index.column())
        if width <= 0:
            width = option.rect.width()
        if width <= 0:
            width = 120

        avail = max(width - self.HORIZONTAL_PADDING, 1)

        if not text:
            return QSize(
                width, line_h + self.VERTICAL_PADDING
            )

        flags = int(Qt.TextFlag.TextWordWrap) | int(
            Qt.AlignmentFlag.AlignLeft
        )
        br = fm.boundingRect(
            0, 0, avail, 10_000, flags, text
        )
        lines = max(1, br.height() // line_h)
        lines = min(lines, self._max_lines)
        return QSize(
            width,
            lines * line_h + self.VERTICAL_PADDING,
        )
