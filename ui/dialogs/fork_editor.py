from PyQt6.QtWidgets import (
    QComboBox,
    QDialog,
    QFormLayout,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QMessageBox,
    QPushButton,
    QSpinBox,
    QVBoxLayout,
)

from db.models.location import Fork, Path


class ForkEditorDialog(QDialog):
    """Data-collector dialog for a Fork plus the child Path it spawns.

    Fork owns: position_m, description (on the Fork).
    Child Path owns: destination site, length_m.

    `get_data()` returns all four so the caller can update both
    models in one transaction.
    """

    def __init__(
        self,
        repo,
        parent_path: Path,
        fork: Fork = None,
        parent=None,
    ):
        super().__init__(parent)
        self.repo = repo
        self.parent_path = parent_path
        self.fork = fork

        self.setWindowTitle(
            "Edit Fork" if fork else "Add Fork"
        )
        self.setModal(True)
        self.resize(480, 360)

        layout = QVBoxLayout(self)
        form = QFormLayout()

        self.position_spin = QSpinBox()
        self.position_spin.setRange(0, parent_path.length_m)
        form.addRow(
            "Position on parent path (m):",
            self.position_spin,
        )

        self.dest_combo = QComboBox()
        for loc in self.repo.get_all_localities():
            self.dest_combo.addItem(loc.name, loc)
        form.addRow(
            "Child destination locality:", self.dest_combo
        )

        self.dest_site_combo = QComboBox()
        form.addRow(
            "Child destination site:", self.dest_site_combo
        )

        self.child_length_spin = QSpinBox()
        self.child_length_spin.setRange(1, 500_000)
        self.child_length_spin.setValue(1000)
        form.addRow(
            "Child length (m):", self.child_length_spin
        )

        layout.addLayout(form)

        layout.addWidget(QLabel("Fork description:"))
        self.desc_edit = QLineEdit()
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

        self.dest_combo.currentIndexChanged.connect(
            self._reload_destination_sites
        )
        self._reload_destination_sites()

        if fork:
            self._populate_fields()

    def _reload_destination_sites(self):
        self.dest_site_combo.clear()
        loc = self.dest_combo.currentData()
        if loc is None:
            return
        for site in loc.sites:
            self.dest_site_combo.addItem(site.name, site)

    def _populate_fields(self):
        fork = self.fork
        self.position_spin.setValue(fork.position_m)
        self.desc_edit.setText(fork.description or "")

        child = fork.child_path
        if child is None:
            return
        self.child_length_spin.setValue(child.length_m)
        dest = child.destination_site
        if dest is None:
            return
        if dest.locality is not None:
            idx = self.dest_combo.findData(dest.locality)
            if idx >= 0:
                self.dest_combo.setCurrentIndex(idx)
        site_idx = self.dest_site_combo.findData(dest)
        if site_idx < 0:
            self.dest_site_combo.addItem(
                f"{dest.name} (unlisted)", dest
            )
            site_idx = self.dest_site_combo.count() - 1
        self.dest_site_combo.setCurrentIndex(site_idx)

    def _validate_and_accept(self):
        if self.dest_site_combo.currentData() is None:
            dest = self.dest_combo.currentData()
            name = dest.name if dest else "The destination"
            QMessageBox.warning(
                self,
                "Missing Destination Site",
                f"{name} has no sites. Add one first.",
            )
            return
        self.accept()

    def get_data(self) -> dict:
        return {
            "position_m": self.position_spin.value(),
            "child_destination_site": (
                self.dest_site_combo.currentData()
            ),
            "child_length_m": self.child_length_spin.value(),
            "description": self.desc_edit.text().strip()
            or None,
        }
