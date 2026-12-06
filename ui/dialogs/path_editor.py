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

from db.models.location import Locality, Path


class PathEditorDialog(QDialog):
    """Data-collector dialog for a single Path. Persistence is the
    caller's job (see LocationTab.add_path / edit_selected_path).

    Only the path's basic fields are edited here -- forks and
    conditions live in the traverse dialog.

    Origin / destination:
      - A new path always gets a real origin site (chosen from the
        passed-in `origin` locality's site list).
      - An edited path may be fork-spawned (`origin_site_id is None`);
        then the origin fields are shown read-only and `origin_site`
        is omitted from `get_data()`, so `update_path` won't try to
        write to that column.
    """

    def __init__(
        self,
        repo,
        origin: Locality,
        path: Path = None,
        parent=None,
    ):
        super().__init__(parent)
        self.repo = repo
        self.path = path

        if path is not None:
            self.is_fork_spawned = (
                path.origin_site_id is None
            )
            self.origin = path.origin_locality
        else:
            self.is_fork_spawned = False
            self.origin = origin

        self.setWindowTitle(
            "Edit Path" if self.path else "Add Path"
        )
        self.setModal(True)
        self.resize(460, 340)

        layout = QVBoxLayout(self)
        form = QFormLayout()

        # -- Origin site -------------------------------------------------
        if self.is_fork_spawned:
            self.origin_site_combo = None
            form.addRow(
                "Origin site:", QLabel("(spawned by fork)")
            )
        else:
            self.origin_site_combo = QComboBox()
            origin_locality = self.origin or origin
            for site in origin_locality.sites:
                self.origin_site_combo.addItem(
                    site.name, site
                )
            form.addRow(
                "Origin site:", self.origin_site_combo
            )

        # -- Destination locality (only used to filter dest sites) -----
        self.dest_combo = QComboBox()
        for loc in self.repo.get_all_localities():
            if (
                self.origin is not None
                and loc.id == self.origin.id
            ):
                continue
            self.dest_combo.addItem(loc.name, loc)
        form.addRow(
            "Destination locality:", self.dest_combo
        )

        self.dest_site_combo = QComboBox()
        form.addRow(
            "Destination site:", self.dest_site_combo
        )

        self.length_spin = QSpinBox()
        self.length_spin.setRange(1, 500_000)
        self.length_spin.setValue(1000)
        form.addRow("Length (m):", self.length_spin)

        layout.addLayout(form)

        layout.addWidget(QLabel("Description:"))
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

        if self.path:
            self._populate_fields()

    # ------------------------------------------------------------------
    # Population / validation
    # ------------------------------------------------------------------

    def _reload_destination_sites(self):
        self.dest_site_combo.clear()
        destination = self.dest_combo.currentData()
        if destination is None:
            return
        for site in destination.sites:
            self.dest_site_combo.addItem(site.name, site)

    def _populate_fields(self):
        # Destination locality (may trigger a reload of dest sites).
        if self.path.destination_locality is not None:
            idx = self.dest_combo.findData(
                self.path.destination_locality
            )
            if idx >= 0:
                self.dest_combo.setCurrentIndex(idx)

        # Origin site.
        if (
            self.origin_site_combo is not None
            and self.path.origin_site is not None
        ):
            idx = self.origin_site_combo.findData(
                self.path.origin_site
            )
            if idx < 0:
                # Not in the expected origin locality's site list
                # (e.g. path-anchored). Add it so we don't silently
                # change the field on save.
                self.origin_site_combo.addItem(
                    f"{self.path.origin_site.name} (unlisted)",
                    self.path.origin_site,
                )
                idx = self.origin_site_combo.count() - 1
            self.origin_site_combo.setCurrentIndex(idx)

        # Destination site -- same safety net.
        if self.path.destination_site is not None:
            idx = self.dest_site_combo.findData(
                self.path.destination_site
            )
            if idx < 0:
                self.dest_site_combo.addItem(
                    f"{self.path.destination_site.name} (unlisted)",
                    self.path.destination_site,
                )
                idx = self.dest_site_combo.count() - 1
            self.dest_site_combo.setCurrentIndex(idx)

        self.length_spin.setValue(self.path.length_m)
        self.desc_edit.setText(self.path.description or "")

    def _validate_and_accept(self):
        if (
            self.origin_site_combo is not None
            and self.origin_site_combo.currentData() is None
        ):
            QMessageBox.warning(
                self,
                "Missing Origin Site",
                "This locality has no sites. Add one before "
                "creating a path from it.",
            )
            return
        if self.dest_site_combo.currentData() is None:
            dest = self.dest_combo.currentData()
            name = dest.name if dest else "The destination"
            QMessageBox.warning(
                self,
                "Missing Destination Site",
                f"{name} has no sites. Add one before creating "
                "a path to it.",
            )
            return
        self.accept()

    def get_data(self) -> dict:
        data = {
            "destination_site": self.dest_site_combo.currentData(),
            "length_m": self.length_spin.value(),
            "description": self.desc_edit.text().strip()
            or None,
        }
        if self.origin_site_combo is not None:
            data["origin_site"] = (
                self.origin_site_combo.currentData()
            )
        return data
