from PyQt6.QtCore import (
    QAbstractTableModel,
    Qt,
    QModelIndex,
)
from PyQt6.QtGui import QBrush, QColor


class MoldTableModel(QAbstractTableModel):
    HEADERS = [
        "ID",
        "Name",
        "Tags",
        "...",
    ]  # keep your existing headers

    INCOMPLETE_BG = QBrush(QColor("#ffd6d6"))  # light red
    INCOMPLETE_FG = QBrush(
        QColor("#a40000")
    )  # dark red text

    def __init__(self, molds: list = None):
        super().__init__()
        self.molds = molds or []

    # ---- new: validation helper ----
    @staticmethod
    def _incomplete_reason(mold) -> str | None:
        tags = [
            t.strip()
            for t in (mold.tags or "").split(",")
            if t.strip()
        ]

        if "to" in tags and not mold.tool_name:
            return "Incomplete: mold has 'to' tag but no tool name is set."
        if "eq" in tags and not mold.occupied_slots:
            return "Incomplete: mold has 'eq' tag but no occupied slots are set."
        return None

    def rowCount(self, parent=QModelIndex()):
        return len(self.molds)

    def columnCount(self, parent=QModelIndex()):
        return len(self.HEADERS)

    def data(self, index, role):
        if not index.isValid():
            return None

        mold = self.molds[index.row()]
        col = index.column()

        if role == Qt.ItemDataRole.DisplayRole:
            # your existing display logic
            return [
                mold.id,
                mold.name,
                mold.tags,
                mold.occupied_slots,
            ][col]

        # ---- new: row tint ----
        if role == Qt.ItemDataRole.BackgroundRole:
            return (
                self.INCOMPLETE_BG
                if self._incomplete_reason(mold)
                else None
            )

        # ---- new: text color (optional, makes it pop more) ----
        if role == Qt.ItemDataRole.ForegroundRole:
            return (
                self.INCOMPLETE_FG
                if self._incomplete_reason(mold)
                else None
            )

        # ---- new: tooltip ----
        if role == Qt.ItemDataRole.ToolTipRole:
            return self._incomplete_reason(mold)

        return None

    def headerData(self, section, orientation, role):
        if (
            orientation == Qt.Orientation.Horizontal
            and role == Qt.ItemDataRole.DisplayRole
        ):
            return self.HEADERS[section]
        return None
