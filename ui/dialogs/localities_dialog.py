from contextlib import contextmanager

from PyQt6.QtWidgets import (
    QDialog,
    QLabel,
    QPushButton,
    QTableWidget,
    QTableWidgetItem,
    QHBoxLayout,
    QVBoxLayout,
    QMessageBox,
    QHeaderView,
    QAbstractItemView,
)
from PyQt6.QtCore import Qt

from db.models.location import Locality
from db.repository.location import LocationRepository
from ui.dialogs.locality_editor import LocalityEditorDialog


class LocalitiesDialog(QDialog):
    """Standalone manager for Localities."""

    def __init__(
        self, repo: LocationRepository, parent=None
    ):
        super().__init__(parent)
        self.repo = repo
        self._localities = []
        self.viewed_locality: Locality | None = None

        self.setWindowTitle("Localities")
        self.setModal(True)
        self.resize(600, 420)

        layout = QVBoxLayout(self)

        title = QLabel("Localities")
        title.setAlignment(Qt.AlignmentFlag.AlignCenter)
        layout.addWidget(title)

        self.table = QTableWidget()
        self.table.setColumnCount(3)
        self.table.setHorizontalHeaderLabels(
            ["ID", "Name", "Description"]
        )
        self.table.setEditTriggers(
            QAbstractItemView.EditTrigger.NoEditTriggers
        )
        self.table.setSelectionBehavior(
            QAbstractItemView.SelectionBehavior.SelectRows
        )
        self.table.setSelectionMode(
            QAbstractItemView.SelectionMode.SingleSelection
        )
        self.table.itemSelectionChanged.connect(
            self._update_button_states
        )
        self.table.itemDoubleClicked.connect(
            lambda *_: self.edit_selected()
        )
        header = self.table.horizontalHeader()
        header.setSectionResizeMode(
            0, QHeaderView.ResizeMode.ResizeToContents
        )
        header.setSectionResizeMode(
            1, QHeaderView.ResizeMode.ResizeToContents
        )
        header.setSectionResizeMode(
            2, QHeaderView.ResizeMode.Stretch
        )
        layout.addWidget(self.table)

        self.create_btn = QPushButton("Create")
        self.create_btn.clicked.connect(
            self.create_locality
        )
        self.update_btn = QPushButton("Update")
        self.update_btn.clicked.connect(self.edit_selected)
        self.delete_btn = QPushButton("Delete")
        self.delete_btn.clicked.connect(
            self.delete_selected
        )
        self.view_btn = QPushButton(
            "View Selected Locality"
        )
        self.view_btn.clicked.connect(self.view_selected)
        self.close_btn = QPushButton("Close")
        self.close_btn.clicked.connect(self.accept)

        btns = QHBoxLayout()
        btns.addWidget(self.create_btn)
        btns.addWidget(self.update_btn)
        btns.addWidget(self.delete_btn)
        btns.addWidget(self.view_btn)
        btns.addStretch()
        btns.addWidget(self.close_btn)
        layout.addLayout(btns)

        self.refresh()
        self._update_button_states()

    # ------------------------------------------------------------------
    # Unit of work
    # ------------------------------------------------------------------

    @contextmanager
    def transaction(self):
        try:
            yield
            self.repo.session.commit()
        except Exception:
            self.repo.session.rollback()
            raise

    # ------------------------------------------------------------------
    # Selection / state
    # ------------------------------------------------------------------

    def get_selected(self):
        row = self.table.currentRow()
        if row < 0 or row >= len(self._localities):
            return None
        return self._localities[row]

    def view_selected(self):
        locality = self.get_selected()
        if locality is None:
            return
        self.viewed_locality = locality
        self.accept()

    def _update_button_states(self):
        has_selection = self.get_selected() is not None
        self.update_btn.setEnabled(has_selection)
        self.delete_btn.setEnabled(has_selection)
        self.view_btn.setEnabled(has_selection)

    def refresh(self):
        self._localities = self.repo.get_all_localities()
        self.table.blockSignals(True)
        self.table.setRowCount(len(self._localities))
        for row, loc in enumerate(self._localities):
            self.table.setItem(
                row, 0, QTableWidgetItem(str(loc.id))
            )
            self.table.setItem(
                row, 1, QTableWidgetItem(loc.name)
            )
            self.table.setItem(
                row,
                2,
                QTableWidgetItem(loc.description or ""),
            )
        self.table.clearSelection()
        self.table.blockSignals(False)
        self._update_button_states()

    # ------------------------------------------------------------------
    # CRUD
    # ------------------------------------------------------------------

    def create_locality(self):
        dialog = LocalityEditorDialog(
            self.repo, parent=self
        )
        if not dialog.exec():
            return
        data = dialog.get_data()
        try:
            with self.transaction():
                self.repo.add_locality(**data)
        except Exception as e:
            QMessageBox.critical(self, "Error", str(e))
            return
        self.refresh()

    def edit_selected(self):
        locality = self.get_selected()
        if locality is None:
            return
        dialog = LocalityEditorDialog(
            self.repo, locality=locality, parent=self
        )
        if not dialog.exec():
            return
        data = dialog.get_data()
        try:
            with self.transaction():
                self.repo.update_locality(
                    locality.id, **data
                )
        except Exception as e:
            QMessageBox.critical(self, "Error", str(e))
            return
        self.refresh()

    def delete_selected(self):
        locality = self.get_selected()
        if locality is None:
            return
        confirm = QMessageBox.question(
            self,
            "Delete Locality",
            f"Delete locality {locality.name!r}?\n\n"
            "This deletes all its sites. Paths still referencing "
            "those sites will cause this to fail — remove them "
            "first.",
            QMessageBox.StandardButton.Yes
            | QMessageBox.StandardButton.No,
            QMessageBox.StandardButton.No,
        )
        if confirm != QMessageBox.StandardButton.Yes:
            return
        try:
            with self.transaction():
                self.repo.delete_locality(locality.id)
        except Exception as e:
            QMessageBox.critical(self, "Error", str(e))
            return
        self.refresh()
