"""
ItemPickerDialog: pick a single spawned Item, optionally filtered by a
mold tag.

- Empty `tag` disables filtering: all molds and all extant items shown.
- Non-empty `tag` (e.g. "mt"): molds whose comma-separated tags include
  it are shown, and items are restricted to those whose `original_mold_id`
  points at one of those molds.
- Search box filters both tables by name.
- "Spawn item": opens SpawnItemDialog on the selected mold; the returned
  Item becomes the selected row in the item table.
- "Select item": accepts the dialog and returns the selected item.
- Double-clicking an item also accepts.
"""

from contextlib import contextmanager

from PyQt6.QtWidgets import (
    QDialog,
    QVBoxLayout,
    QHBoxLayout,
    QLineEdit,
    QTableView,
    QPushButton,
    QMessageBox,
)

from db.repository.item import ItemRepository
from ui.models.item_table import ItemTableModel
from ui.models.mold_table import MoldTableModel
from .spawn_item import SpawnItemDialog


class ItemPickerDialog(QDialog):
    def __init__(
        self,
        item_repo: ItemRepository,
        tag: str = "",
        parent=None,
    ):
        super().__init__(parent)
        self.repo = item_repo
        self.tag = (tag or "").strip()
        self._result_item = None

        title = (
            "Pick Item"
            if not self.tag
            else f"Pick Item (tag: {self.tag})"
        )
        self.setWindowTitle(title)
        self.setModal(True)
        self.resize(900, 500)

        # --- Search bar (filters both tables) ------------------------
        self.search = QLineEdit()
        self.search.setPlaceholderText("Search by name…")
        self.search.textChanged.connect(self._refresh)

        # --- Molds table (left) --------------------------------------
        self.mold_table = QTableView()
        self.mold_table.setSelectionBehavior(
            QTableView.SelectionBehavior.SelectRows
        )
        self.mold_table.setSelectionMode(
            QTableView.SelectionMode.SingleSelection
        )
        self.mold_table.verticalHeader().setVisible(False)

        # --- Items table (right) -------------------------------------
        self.item_table = QTableView()
        self.item_table.setSelectionBehavior(
            QTableView.SelectionBehavior.SelectRows
        )
        self.item_table.setSelectionMode(
            QTableView.SelectionMode.SingleSelection
        )
        self.item_table.verticalHeader().setVisible(False)
        self.item_table.doubleClicked.connect(
            self._on_item_double_clicked
        )

        # --- Buttons -------------------------------------------------
        self.spawn_btn = QPushButton("Spawn item")
        self.spawn_btn.clicked.connect(self._on_spawn)
        self.spawn_btn.setEnabled(False)

        self.select_btn = QPushButton("Select item")
        self.select_btn.clicked.connect(self._on_select)
        self.select_btn.setEnabled(False)

        self.cancel_btn = QPushButton("Cancel")
        self.cancel_btn.clicked.connect(self.reject)

        # --- Layout --------------------------------------------------
        tables = QHBoxLayout()
        tables.addWidget(self.mold_table, 1)
        tables.addWidget(self.item_table, 1)

        buttons = QHBoxLayout()
        buttons.addWidget(self.spawn_btn)
        buttons.addStretch()
        buttons.addWidget(self.select_btn)
        buttons.addWidget(self.cancel_btn)

        layout = QVBoxLayout(self)
        layout.addWidget(self.search)
        layout.addLayout(tables, 1)
        layout.addLayout(buttons)

        # Placeholder models so selection helpers are safe pre-refresh.
        self.mold_model = MoldTableModel()
        self.item_model = ItemTableModel()

        self._refresh()

    # --- Convenience entry point ---------------------------------------

    @classmethod
    def get_item(
        cls,
        item_repo: ItemRepository,
        tag: str = "",
        parent=None,
    ):
        """Show the dialog and return the picked item, or None."""
        dlg = cls(item_repo, tag, parent)
        if dlg.exec():
            return dlg.selected_item()
        return None

    # --- Result --------------------------------------------------------

    def selected_item(self):
        return self._result_item

    # --- Tag filtering -------------------------------------------------

    def _mold_has_tag(self, mold) -> bool:
        if not self.tag:
            return True
        tags = getattr(mold, "tags", None) or ""
        return self.tag in [
            t.strip() for t in tags.split(",") if t.strip()
        ]

    # --- Refresh -------------------------------------------------------

    def _refresh(self, *_args):
        text = self.search.text().strip() or None
        prev_mold_id = self._selected_mold_id()

        # --- Molds -----------------------------------------------------
        all_molds = self.repo.get_all_molds(search=text)
        if self.tag:
            molds = [
                m
                for m in all_molds
                if self._mold_has_tag(m)
            ]
            mold_ids = {m.id for m in molds}
        else:
            molds = all_molds
            mold_ids = (
                None  # sentinel: no item filtering by mold
            )

        # --- Items -----------------------------------------------------
        all_items = self.repo.get_extant_items(search=text)
        if mold_ids is None:
            items = all_items
        else:
            items = [
                i
                for i in all_items
                if i.original_mold_id in mold_ids
            ]

        # --- Swap models & reconnect selection signals -----------------
        self.mold_model = MoldTableModel(molds)
        self.mold_table.setModel(self.mold_model)
        self.mold_table.selectionModel().selectionChanged.connect(
            self._on_selection_changed
        )

        self.item_model = ItemTableModel(items)
        self.item_table.setModel(self.item_model)
        self.item_table.selectionModel().selectionChanged.connect(
            self._on_selection_changed
        )

        # Preserve mold selection across refreshes so repeated spawns
        # from the same mold feel natural.
        if prev_mold_id is not None:
            for row, mold in enumerate(molds):
                if mold.id == prev_mold_id:
                    self.mold_table.selectRow(row)
                    break

        self._update_buttons()

    # --- Selection helpers ---------------------------------------------

    def _selected_mold(self):
        sm = self.mold_table.selectionModel()
        if sm is None:
            return None
        rows = sm.selectedRows()
        if not rows:
            return None
        return self.mold_model.molds[rows[0].row()]

    def _selected_mold_id(self):
        mold = self._selected_mold()
        return mold.id if mold is not None else None

    def _selected_item(self):
        sm = self.item_table.selectionModel()
        if sm is None:
            return None
        rows = sm.selectedRows()
        if not rows:
            return None
        return self.item_model.items[rows[0].row()]

    def _on_selection_changed(self, *_):
        self._update_buttons()

    def _update_buttons(self):
        self.spawn_btn.setEnabled(
            self._selected_mold() is not None
        )
        self.select_btn.setEnabled(
            self._selected_item() is not None
        )

    def _select_item_by_id(self, item_id: int) -> bool:
        for row, item in enumerate(self.item_model.items):
            if item.id == item_id:
                self.item_table.selectRow(row)
                return True
        return False

    # --- Actions -------------------------------------------------------

    def _on_spawn(self):
        mold = self._selected_mold()
        if mold is None:
            return
        reason = self.mold_model._incomplete_reason(mold)
        if reason:
            QMessageBox.warning(
                self,
                "Cannot spawn",
                f"Cannot spawn from this mold.\n\n{reason}",
            )
            return

        dlg = SpawnItemDialog(self.repo, mold, self)
        if not dlg.exec():
            return
        manual_params = dlg.get_manual_params()

        try:
            with self._transaction():
                new_item = self.repo.spawn(
                    mold, 666, manual_params
                )
        except Exception as e:
            QMessageBox.critical(self, "Error", str(e))
            return

        # Clear the search so the new item is guaranteed visible under
        # the current tag filter, then refresh and select it.
        self.search.blockSignals(True)
        self.search.clear()
        self.search.blockSignals(False)

        self._refresh()
        self._select_item_by_id(new_item.id)

    def _on_select(self):
        item = self._selected_item()
        if item is None:
            return
        self._result_item = item
        self.accept()

    def _on_item_double_clicked(self, index):
        if not index.isValid():
            return
        item = self.item_model.items[index.row()]
        self._result_item = item
        self.accept()

    @contextmanager
    def _transaction(self):
        try:
            yield
            self.repo.session.commit()
        except Exception:
            self.repo.session.rollback()
            raise
