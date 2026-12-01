from PyQt6.QtCore import (
    QAbstractTableModel,
    QModelIndex,
    Qt,
)
from db.models.task import Task


class TaskTableModel(QAbstractTableModel):
    HEADERS = (
        "ID",
        "Preset",
        "Status",
        "Participants",
        "Workload",
        "Location",
    )

    def __init__(self, tasks: list[Task] | None = None):
        super().__init__()
        self.tasks = tasks or []

    def rowCount(self, parent=QModelIndex()) -> int:
        return len(self.tasks)

    def columnCount(self, parent=QModelIndex()) -> int:
        return len(self.HEADERS)

    def data(self, index, role=Qt.ItemDataRole.DisplayRole):
        if (
            not index.isValid()
            or role != Qt.ItemDataRole.DisplayRole
        ):
            return None
        task = self.tasks[index.row()]
        col = index.column()
        if col == 0:
            return str(task.id)
        if col == 1:
            return task.task_preset_key
        if col == 2:
            return task.status
        if col == 3:
            return str(len(task.participants))
        if col == 4:
            return f"{task.workload_done}/{task.workload_total}"
        if col == 5:
            return str(task.location)
        return None

    def headerData(
        self,
        section,
        orientation,
        role=Qt.ItemDataRole.DisplayRole,
    ):
        if role != Qt.ItemDataRole.DisplayRole:
            return None
        if orientation == Qt.Orientation.Horizontal:
            return self.HEADERS[section]
        return None
