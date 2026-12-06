from PyQt6.QtWidgets import (
    QDialog,
    QLabel,
    QLineEdit,
    QTextEdit,
    QPushButton,
    QHBoxLayout,
    QVBoxLayout,
    QMessageBox,
)

from db.models.location import Locality


class LocalityEditorDialog(QDialog):
    """Data-collector dialog for a single Locality. Persistence is
    the caller's job (see LocalitiesDialog.create_locality /
    edit_selected)."""

    def __init__(
        self, repo, locality: Locality = None, parent=None
    ):
        super().__init__(parent)
        self.repo = repo
        self.locality = locality

        self.setWindowTitle(
            "Edit Locality"
            if self.locality
            else "New Locality"
        )
        self.setModal(True)
        self.resize(420, 300)

        layout = QVBoxLayout(self)

        layout.addWidget(QLabel("Name:"))
        self.name_edit = QLineEdit()
        layout.addWidget(self.name_edit)

        layout.addWidget(QLabel("Description:"))
        self.desc_edit = QTextEdit()
        layout.addWidget(self.desc_edit)

        btn_layout = QHBoxLayout()
        self.save_btn = QPushButton("Save")
        self.cancel_btn = QPushButton("Cancel")
        btn_layout.addWidget(self.save_btn)
        btn_layout.addWidget(self.cancel_btn)
        layout.addLayout(btn_layout)

        self.save_btn.clicked.connect(
            self._validate_and_accept
        )
        self.cancel_btn.clicked.connect(self.reject)

        if self.locality:
            self._populate_fields()

    def _populate_fields(self):
        self.name_edit.setText(self.locality.name)
        self.desc_edit.setText(
            self.locality.description or ""
        )

    def _validate_and_accept(self):
        if not self.name_edit.text().strip():
            QMessageBox.warning(
                self,
                "Missing Name",
                "A locality must have a name.",
            )
            return
        self.accept()

    def get_data(self) -> dict:
        return {
            "name": self.name_edit.text().strip(),
            "description": (
                self.desc_edit.toPlainText().strip() or None
            ),
        }
