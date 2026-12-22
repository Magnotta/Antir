from PyQt6.QtCore import (
    QAbstractTableModel,
    Qt,
    QModelIndex,
)
from db.models.item import Item
from ui.style import INCOMPLETE_BG, INCOMPLETE_FG


class ItemTableModel(QAbstractTableModel):
    HEADERS = ["ID", "Name", "Owner", "Location", "Notes"]

    def __init__(self, items: list[Item] = []):
        super().__init__()
        self.items = items

    @staticmethod
    def _incomplete_reason(item: Item) -> str | None:
        if item.is_incomplete:
            return (
                "Incomplete: item's params are not "
                "up-to-date with the mold."
            )
        return None

    @staticmethod
    def _location(item: Item) -> str:
        # 1) site_id present → site name
        if item.site_id is not None:
            return (
                item.site.name
                if item.site is not None
                else f"Site #{item.site_id}"
            )

        # 2) container_item_id present → container name
        if item.container_item_id is not None:
            return (
                item.container_item.name
                if item.container_item is not None
                else f"Item #{item.container_item_id}"
            )

        # 3) both FKs null → the occupancy table is the truth:
        #    an ItemSlotOccupancy row means "equipped on a body
        #    node"; no row means "void".
        if item.slot_occupancies:
            parts = []
            for occ in item.slot_occupancies:
                node_name = (
                    occ.body_node.name
                    if occ.body_node is not None
                    else f"BodyNode #{occ.body_node_id}"
                )
                slot = occ.slot_type
                if occ.slot_index:
                    slot = f"{slot}[{occ.slot_index}]"
                parts.append(f"{node_name} — {slot}")
            return "; ".join(parts)

        return "Void"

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
                self._location(item),
                item.notes or "",
            ][col]

        if role == Qt.ItemDataRole.BackgroundRole:
            return (
                INCOMPLETE_BG
                if self._incomplete_reason(item)
                else None
            )

        if role == Qt.ItemDataRole.ForegroundRole:
            return (
                INCOMPLETE_FG
                if self._incomplete_reason(item)
                else None
            )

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
