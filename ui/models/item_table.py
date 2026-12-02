from PyQt6.QtCore import (
    QAbstractTableModel,
    Qt,
    QModelIndex,
)
from PyQt6.QtGui import QBrush, QColor
from db.models.item import Item


class ItemTableModel(QAbstractTableModel):
    HEADERS = ["ID", "Name", "Owner", "Container"]

    INCOMPLETE_BG = QBrush(QColor("#ffd6d6"))  # light red
    INCOMPLETE_FG = QBrush(QColor("#a40000"))  #

    def __init__(self, items: list[Item] = []):
        super().__init__()
        self.items = items

    # ---- new: validation helper ----
    @staticmethod
    def _incomplete_reason(item: Item) -> str | None:
        if item.is_incomplete:
            return "Incomplete: item's params are not up-to-date with the mold."
        return None

    def rowCount(self, parent=QModelIndex()):
        return len(self.items)

    def columnCount(self, parent=QModelIndex()):
        return len(self.HEADERS)

    def data(self, index, role):
        if not index.isValid():
            return None
        item = self.items[index.row()]
        col = index.column()
        if role == Qt.ItemDataRole.DisplayRole:
            return [
                item.id,
                item.name,
                item.owner_id,
                item.container_item_id,
            ][col]

        # ---- new: row tint ----
        if role == Qt.ItemDataRole.BackgroundRole:
            return (
                self.INCOMPLETE_BG
                if self._incomplete_reason(item)
                else None
            )

        # ---- new: text color (optional, makes it pop more) ----
        if role == Qt.ItemDataRole.ForegroundRole:
            return (
                self.INCOMPLETE_FG
                if self._incomplete_reason(item)
                else None
            )

        # ---- new: tooltip ----
        if role == Qt.ItemDataRole.ToolTipRole:
            return self._incomplete_reason(item)

        return None

    def headerData(self, section, orientation, role):
        if (
            orientation == Qt.Orientation.Horizontal
            and role == Qt.ItemDataRole.DisplayRole
        ):
            return self.HEADERS[section]
        return None
