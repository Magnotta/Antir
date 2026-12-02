from PyQt6.QtWidgets import (
    QDialog,
    QVBoxLayout,
    QLabel,
    QComboBox,
    QDialogButtonBox,
)
from db.models.item import Mold
from db.repository.item import ItemRepository
from systems.item_service.classes import ToolName


class ToolNameDialog(QDialog):
    def __init__(
        self,
        mold: Mold,
        item_repo: ItemRepository,
        parent=None,
    ):
        super().__init__(parent)
        self.mold = mold
        self.item_repo = item_repo
        self.setWindowTitle("Set Tool Name")
        self.setMinimumWidth(280)

        layout = QVBoxLayout(self)
        layout.addWidget(
            QLabel(f"Mold: <b>{mold.name}</b>")
        )
        layout.addWidget(QLabel("Tool name:"))

        self.combo = QComboBox()
        self.combo.addItem("(none)", None)
        for tool in ToolName:
            self.combo.addItem(tool.value, tool.value)

        if mold.tool_name is not None:
            idx = self.combo.findData(mold.tool_name)
            if idx >= 0:
                self.combo.setCurrentIndex(idx)

        layout.addWidget(self.combo)

        buttons = QDialogButtonBox(
            QDialogButtonBox.StandardButton.Ok
            | QDialogButtonBox.StandardButton.Cancel
        )
        buttons.accepted.connect(self.accept)
        buttons.rejected.connect(self.reject)
        layout.addWidget(buttons)

    def apply(self):
        """Stage the tool_name change. Called by the tab
        inside a transaction — do NOT commit here."""
        self.item_repo.update_mold(
            self.mold, tool_name=self.combo.currentData()
        )
