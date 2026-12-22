from PyQt6.QtWidgets import (
    QVBoxLayout,
    QHBoxLayout,
    QLineEdit,
    QPushButton,
    QDialog,
    QTextEdit,
    QMessageBox,
    QFormLayout,
    QDoubleSpinBox,
)
from db.models.item import Item
from db.repository.item import ItemRepository


class ItemEditorDialog(QDialog):
    def __init__(
        self, item: Item, repo: ItemRepository, parent=None
    ):
        super().__init__(parent)
        self.item = item
        self.repo = repo
        self.inputs: dict[str, QDoubleSpinBox] = {}
        self.setWindowTitle(f"Edit Item #{item.id}")
        self.setModal(True)
        self._build_ui()

    def _build_ui(self):
        layout = QVBoxLayout(self)
        form = QFormLayout()
        self.name_edit = QLineEdit()
        self.name_edit.setText(self.item.name)
        form.addRow("Name", self.name_edit)

        caps = self._caps_by_param()
        for param in self.item.param_list:
            spin = QDoubleSpinBox()
            spin.setDecimals(0)
            spin.setMinimum(0)
            spin.setMaximum(
                caps.get(param.name)
                or self.repo.get_param_max(param)
            )
            spin.setValue(param.value)
            self.inputs[param.name] = spin
            form.addRow(param.name, spin)

        self.notes_edit = QTextEdit()
        self.notes_edit.setFixedHeight(80)
        self.notes_edit.setText(self.item.notes or "")
        form.addRow("Notes", self.notes_edit)
        layout.addLayout(form)

        btns = QHBoxLayout()
        btns.addStretch()
        cancel = QPushButton("Cancel")
        save = QPushButton("Save")
        cancel.clicked.connect(self.reject)
        save.clicked.connect(self.on_save)
        btns.addWidget(cancel)
        btns.addWidget(save)
        layout.addLayout(btns)

    def _caps_by_param(self) -> dict[str, int]:
        """Per-mold caps for this item. Only includes rows
        where cap was actually set (cap > 0)."""
        caps: dict[str, int] = {}
        if self.item.mold:
            for spec in self.item.mold.param_specs:
                if spec.cap > 0:
                    caps[spec.param] = spec.cap
        return caps

    def _read_values(self) -> dict:
        return {
            "name": self.name_edit.text().strip(),
            "notes": (
                self.notes_edit.toPlainText().strip()
                or None
            ),
            "param_values": {
                name: widget.value()
                for name, widget in self.inputs.items()
            },
        }

    def on_save(self):
        values = self._read_values()
        if not values["name"]:
            QMessageBox.warning(
                self, "Invalid", "Name is required."
            )
            return
        errors = self.repo.update_item(self.item, **values)
        if errors:
            QMessageBox.critical(
                self,
                "Cannot save item",
                "\n".join(errors),
            )
            return
        self.accept()

    def apply(self):
        """Re-stage the (already-validated) values inside the
        tab's transaction. Idempotent — no commit here."""
        self.repo.update_item(
            self.item, **self._read_values()
        )
