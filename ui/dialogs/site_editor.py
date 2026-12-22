from PyQt6.QtWidgets import (
    QDialog,
    QLabel,
    QLineEdit,
    QComboBox,
    QSpinBox,
    QTextEdit,
    QCheckBox,
    QPushButton,
    QHBoxLayout,
    QVBoxLayout,
    QFormLayout,
    QMessageBox,
)

from db.models.location import Locality, Path, Site
from db.repository.location import LocationRepository


class SiteEditorDialog(QDialog):
    """Create or edit a Site. Pure data collector -- persistence is
    the caller's job (see LocationTab.add_site / edit_selected_site).

    The anchor is determined by `path`:
      - `path` given    -> path-anchored; user picks a position.
      - `path` is None  -> locality-anchored; user picks from a
                           dropdown, optionally preselected to
                           `locality`.
    Editing an existing `site` takes its anchor from the site.
    """

    def __init__(
        self,
        repo: LocationRepository,
        locality: Locality = None,
        path: Path = None,
        site: Site = None,
        parent=None,
    ):
        super().__init__(parent)
        self.repo = repo
        self.site = site

        if site is not None:
            self.path = site.path
            self.initial_locality = site.locality
        else:
            self.path = path
            self.initial_locality = locality

        self.setWindowTitle(
            "Edit Site" if self.site else "Add Site"
        )
        self.setModal(True)
        self.resize(440, 440)

        layout = QVBoxLayout(self)
        self.setLayout(layout)

        layout.addWidget(QLabel("Name:"))
        self.name_edit = QLineEdit()
        layout.addWidget(self.name_edit)

        form = QFormLayout()
        if self.path is not None:
            self.position_spin = QSpinBox()
            self.position_spin.setRange(
                0, self.path.length_m
            )
            form.addRow("Position (m):", self.position_spin)
        else:
            self.locality_combo = QComboBox()
            for loc in self.repo.get_all_localities():
                self.locality_combo.addItem(loc.name, loc)
            form.addRow("Locality:", self.locality_combo)
        layout.addLayout(form)

        layout.addWidget(QLabel("Description:"))
        self.desc_edit = QTextEdit()
        layout.addWidget(self.desc_edit)

        layout.addWidget(QLabel("Specs:"))
        specs_row = QHBoxLayout()
        self.rain_shelter_check = QCheckBox("Rain shelter")
        self.sun_shelter_check = QCheckBox("Sun shelter")
        self.insulation_check = QCheckBox("Insulation")
        self.ventilated_check = QCheckBox("Ventilated")
        self.ventilated_check.setChecked(True)
        specs_row.addWidget(self.rain_shelter_check)
        specs_row.addWidget(self.sun_shelter_check)
        specs_row.addWidget(self.insulation_check)
        specs_row.addWidget(self.ventilated_check)
        specs_row.addStretch()
        layout.addLayout(specs_row)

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

        if self.site:
            self._populate_fields()
        elif (
            self.path is None
            and self.initial_locality is not None
        ):
            idx = self.locality_combo.findData(
                self.initial_locality
            )
            if idx >= 0:
                self.locality_combo.setCurrentIndex(idx)

    def _populate_fields(self):
        self.name_edit.setText(self.site.name)
        self.desc_edit.setText(self.site.description or "")
        self.rain_shelter_check.setChecked(
            self.site.rain_shelter
        )
        self.sun_shelter_check.setChecked(
            self.site.sun_shelter
        )
        self.insulation_check.setChecked(
            self.site.insulation
        )
        self.ventilated_check.setChecked(
            self.site.ventilated
        )
        if self.path is not None:
            self.position_spin.setValue(
                self.site.position_along_path or 0
            )
        elif self.site.locality is not None:
            idx = self.locality_combo.findData(
                self.site.locality
            )
            if idx >= 0:
                self.locality_combo.setCurrentIndex(idx)

    def _validate_and_accept(self):
        if not self.name_edit.text().strip():
            QMessageBox.warning(
                self,
                "Missing Name",
                "A site must have a name.",
            )
            return
        if (
            self.path is None
            and self.locality_combo.currentData() is None
        ):
            QMessageBox.warning(
                self,
                "No Locality",
                "Create a locality before adding a site.",
            )
            return
        self.accept()

    def get_data(self) -> dict:
        data = {
            "name": self.name_edit.text().strip(),
            "description": (
                self.desc_edit.toPlainText().strip() or None
            ),
            "rain_shelter": self.rain_shelter_check.isChecked(),
            "sun_shelter": self.sun_shelter_check.isChecked(),
            "insulation": self.insulation_check.isChecked(),
            "ventilated": self.ventilated_check.isChecked(),
        }
        if self.path is not None:
            data["path"] = self.path
            data["position_along_path"] = (
                self.position_spin.value()
            )
        else:
            data["locality"] = (
                self.locality_combo.currentData()
            )
        return data
