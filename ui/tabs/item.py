from contextlib import contextmanager
from PyQt6.QtWidgets import (
    QWidget,
    QVBoxLayout,
    QHBoxLayout,
    QLineEdit,
    QTableView,
    QPushButton,
    QMessageBox,
    QHeaderView,
)
from PyQt6.QtCore import (
    QModelIndex,
)
from db.models.item import Item
from db.repository.item import ItemRepository
from ..models.item_table import ItemTableModel
from ..models.mold_table import MoldTableModel
from ..dialogs.slot_editor import OccupiedSlotsEditorDialog
from ..dialogs.spawn_item import SpawnItemDialog
from ..dialogs.mold_editor import MoldEditor
from ..dialogs.item_editor import ItemEditorDialog
from ..dialogs.tool_name import ToolNameDialog


class ItemTab(QWidget):
    def __init__(
        self,
        item_repo: ItemRepository,
        parent=None,
    ):
        super().__init__(parent)
        self.repo = item_repo
        self.search_mold = QLineEdit()
        self.search_mold.setPlaceholderText("Search molds…")
        self.search_mold.textChanged.connect(
            self.on_search_mold
        )
        self.mold_table_model = MoldTableModel()
        self.mold_table = QTableView()
        self.mold_table.setModel(self.mold_table_model)
        header = self.mold_table.horizontalHeader()
        header.setSectionResizeMode(
            0, QHeaderView.ResizeMode.ResizeToContents
        )
        header.setSectionResizeMode(
            1, QHeaderView.ResizeMode.ResizeToContents
        )
        header.setSectionResizeMode(
            2, QHeaderView.ResizeMode.ResizeToContents
        )
        header.setSectionResizeMode(
            3, QHeaderView.ResizeMode.Stretch
        )
        self.mold_table.setSelectionBehavior(
            QTableView.SelectionBehavior.SelectRows
        )
        self.mold_table.setSelectionMode(
            QTableView.SelectionMode.SingleSelection
        )
        self.mold_table.verticalHeader().setVisible(False)
        (
            self.mold_table.selectionModel().selectionChanged.connect(
                self.on_mold_selected
            )
        )
        self.mold_table.doubleClicked.connect(
            self.on_mold_double_clicked
        )
        self.add_mold_btn = QPushButton("Add")
        self.add_mold_btn.clicked.connect(self.add_mold)
        self.edit_mold_btn = QPushButton("Edit")
        self.edit_mold_btn.clicked.connect(self.edit_mold)
        self.edit_mold_btn.setEnabled(False)
        self.del_mold_btn = QPushButton("Delete")
        self.del_mold_btn.clicked.connect(self.delete_mold)
        self.del_mold_btn.setEnabled(False)
        self.set_tool_btn = QPushButton("Tool")
        self.set_tool_btn.clicked.connect(self.on_set_tool)
        self.set_tool_btn.setEnabled(False)
        self.edit_slots_btn = QPushButton("Slots")
        self.edit_slots_btn.clicked.connect(
            self.on_edit_occupied_slots
        )
        left_btn_layout = QHBoxLayout()
        left_btn_layout.addWidget(self.add_mold_btn)
        left_btn_layout.addWidget(self.edit_mold_btn)
        left_btn_layout.addWidget(self.del_mold_btn)
        left_btn_layout.addWidget(self.edit_slots_btn)
        left_btn_layout.addWidget(self.set_tool_btn)
        left = QVBoxLayout()
        left.addWidget(self.search_mold)
        left.addWidget(self.mold_table)
        left.addLayout(left_btn_layout)
        right = QVBoxLayout()
        self.search_item = QLineEdit()
        self.search_item.setPlaceholderText("Search items…")
        self.search_item.textChanged.connect(
            self.on_search_item
        )
        self.item_table = QTableView()
        self.item_table_model = ItemTableModel()
        self.item_table.setModel(self.item_table_model)
        header = self.item_table.horizontalHeader()
        header.setSectionResizeMode(
            0, QHeaderView.ResizeMode.ResizeToContents
        )
        header.setSectionResizeMode(
            1, QHeaderView.ResizeMode.ResizeToContents
        )
        header.setSectionResizeMode(
            2, QHeaderView.ResizeMode.ResizeToContents
        )
        header.setSectionResizeMode(
            3, QHeaderView.ResizeMode.Stretch
        )
        self.item_table.setSelectionBehavior(
            QTableView.SelectionBehavior.SelectRows
        )
        self.item_table.setSelectionMode(
            QTableView.SelectionMode.SingleSelection
        )
        (
            self.item_table.selectionModel().selectionChanged.connect(
                self.on_item_selected
            )
        )
        self.item_table.verticalHeader().setVisible(False)
        self.item_table.doubleClicked.connect(
            self.on_item_double_clicked
        )
        self.spawn_item_btn = QPushButton("SPAWN")
        self.spawn_item_btn.setEnabled(False)
        self.spawn_item_btn.clicked.connect(self.spawn_item)
        self.edit_item_btn = QPushButton("EDIT ITEM")
        self.edit_item_btn.clicked.connect(
            self.on_edit_clicked
        )
        self.edit_item_btn.setEnabled(False)
        self.item_table.selectionModel().selectionChanged.connect(
            lambda *_: self.edit_item_btn.setEnabled(
                bool(
                    self.item_table.selectionModel().selectedRows()
                )
            )
        )
        self.destroy_item_btn = QPushButton("DESTROY")
        self.destroy_item_btn.setEnabled(False)
        self.destroy_item_btn.clicked.connect(
            self.destroy_item
        )
        right_btn_layout = QHBoxLayout()
        right_btn_layout.addWidget(self.spawn_item_btn)
        right_btn_layout.addWidget(self.edit_item_btn)
        right_btn_layout.addWidget(self.destroy_item_btn)
        right.addWidget(self.search_item)
        right.addWidget(self.item_table)
        right.addLayout(right_btn_layout)
        layout = QHBoxLayout()
        layout.addLayout(left, 1)
        layout.addLayout(right, 1)
        self.setLayout(layout)
        self.refresh_items()
        self.refresh_molds()

    @contextmanager
    def transaction(self):
        """Unit-of-work: commit on success, roll back on error."""
        try:
            yield
            self.repo.session.commit()
        except Exception:
            self.repo.session.rollback()
            raise

    def on_edit_occupied_slots(self):
        indexes = (
            self.mold_table.selectionModel().selectedRows()
        )
        if not indexes:
            self._warn("Select a mold first.")
            return
        mold = self.mold_table_model.molds[indexes[0].row()]
        if not mold:
            self._warn("Select a mold first.")
            return
        if not self._mold_has_tag(mold, "eq"):
            self._warn("This mold has no 'eq' tag.")
            return
        dlg = OccupiedSlotsEditorDialog(
            mold, self.repo, self
        )
        if not dlg.exec():
            return
        try:
            with self.transaction():
                dlg.apply()
        except Exception as e:
            QMessageBox.critical(self, "Error", str(e))
            return

    def on_set_tool(self):
        indexes = (
            self.mold_table.selectionModel().selectedRows()
        )
        if not indexes:
            self._warn("Select a mold first.")
            return
        mold = self.mold_table_model.molds[indexes[0].row()]
        if not self._mold_has_tag(mold, "to"):
            self._warn("This mold has no 'to' tag.")
            return
        dlg = ToolNameDialog(mold, self.repo, self)
        if not dlg.exec():
            return
        try:
            with self.transaction():
                dlg.apply()
        except Exception as e:
            QMessageBox.critical(self, "Error", str(e))
            return

    def refresh_molds(self, search: str | None = None):
        molds = self.repo.get_all_molds(search=search)
        self.mold_table_model = MoldTableModel(molds)
        self.mold_table.setModel(self.mold_table_model)
        (
            self.mold_table.selectionModel().selectionChanged.connect(
                self.on_mold_selected
            )
        )
        self.mold_table.setColumnWidth(0, 5)

    def refresh_items(self, search: str | None = None):
        items = self.repo.get_extant_items(search=search)
        self.item_table_model = ItemTableModel(items)
        self.item_table.setModel(self.item_table_model)
        (
            self.item_table.selectionModel().selectionChanged.connect(
                self.on_item_selected
            )
        )
        self.item_table.setColumnWidth(0, 5)

    def _get_selected_item(self) -> Item | None:
        selection = (
            self.item_table.selectionModel().selectedRows()
        )
        if not selection:
            return None

        row = selection[0].row()
        return self.item_table_model.items[row]

    def on_edit_clicked(self):
        item = self._get_selected_item()
        if not item:
            QMessageBox.warning(
                self,
                "No selection",
                "Select an item to edit.",
            )
            return
        self.edit_item(item)

    def on_item_double_clicked(self, index: QModelIndex):
        item = self.item_table_model.items[index.row()]
        self.edit_item(item)

    def spawn_item(self):
        index = (
            self.mold_table.selectionModel().selectedRows()[
                0
            ]
        )
        mold = self.mold_table_model.molds[index.row()]
        reason = self.mold_table_model._incomplete_reason(
            mold
        )
        if reason:
            self._warn(
                f"Cannot spawn with this mold.\n\n{reason}"
            )
            return
        dlg = SpawnItemDialog(self.repo, mold, self)
        if not dlg.exec():
            return
        manual_params = dlg.get_manual_params()
        try:
            with self.transaction():
                self.repo.spawn(
                    mold,
                    666,
                    manual_params,
                )
        except Exception as e:
            QMessageBox.critical(self, "Error", str(e))
            return
        self.refresh_items()

    def destroy_item(self):
        index = (
            self.item_table.selectionModel().selectedRows()[
                0
            ]
        )
        item = self.item_table_model.items[index.row()]
        confirm = QMessageBox.question(
            self,
            "Destroy Item",
            f"Destroy item with ID {item.id}?",
            QMessageBox.StandardButton.Yes
            | QMessageBox.StandardButton.No,
        )
        if confirm != QMessageBox.StandardButton.Yes:
            return
        try:
            with self.transaction():
                self.repo.destroy_item(item)
        except Exception as e:
            QMessageBox.critical(self, "Error", str(e))
            return
        self.refresh_items()

    def edit_item(self, item: Item):
        dlg = ItemEditorDialog(item, self.repo, parent=self)
        if not dlg.exec():
            return
        try:
            with self.transaction():
                dlg.apply()
        except Exception as e:
            QMessageBox.critical(self, "Error", str(e))
            return
        self.refresh_items()

    def on_search_mold(self, text: str):
        self.refresh_molds(search=text)

    def on_search_item(self, text: str):
        self.refresh_items(search=text)

    def delete_mold(self):
        indexes = (
            self.mold_table.selectionModel().selectedRows()
        )
        if not indexes:
            return
        mold = self.mold_table_model.molds[indexes[0].row()]
        if not self.confirm_delete(
            "Delete Item Mold",
            "Are you sure you want to delete"
            f"'{mold.name}'?\n\n"
            "This action cannot be undone.",
        ):
            return
        try:
            with self.transaction():
                self.repo.delete_mold(mold)
        except Exception as e:
            QMessageBox.critical(self, "Error", str(e))
            return
        self.refresh_molds()

    def add_mold(self):
        dlg = MoldEditor(self.repo, parent=self)
        if not dlg.exec():
            return
        try:
            with self.transaction():
                dlg.apply()
        except Exception as e:
            QMessageBox.critical(self, "Error", str(e))
            return
        self.refresh_molds()

    def on_mold_double_clicked(self, index: QModelIndex):
        if not index.isValid():
            return
        mold = self.mold_table_model.molds[index.row()]
        if mold is None:
            self._warn("Select a mold first.")
            return
        dlg = MoldEditor(self.repo, mold=mold)
        if not dlg.exec():
            return
        try:
            with self.transaction():
                dlg.apply()
        except Exception as e:
            QMessageBox.critical(self, "Error", str(e))
            return
        self.refresh_molds()
        self.refresh_items()

    def edit_mold(self):
        indexes = (
            self.mold_table.selectionModel().selectedRows()
        )
        if not indexes:
            return
        mold = self.mold_table_model.molds[indexes[0].row()]
        if mold is None:
            self._warn("Select a mold first.")
            return
        dlg = MoldEditor(
            self.repo,
            mold,
            parent=self,
        )
        if not dlg.exec():
            return
        try:
            with self.transaction():
                dlg.apply()
        except Exception as e:
            QMessageBox.critical(self, "Error", str(e))
            return
        self.refresh_molds()
        self.refresh_items()

    def confirm_delete(
        self, title: str, message: str
    ) -> bool:
        reply = QMessageBox.question(
            self,
            title,
            message,
            QMessageBox.StandardButton.Yes
            | QMessageBox.StandardButton.Cancel,
            QMessageBox.StandardButton.Cancel,
        )
        return reply == QMessageBox.StandardButton.Yes

    def on_mold_selected(self):
        has_selection = bool(
            self.mold_table.selectionModel().selectedRows()
        )
        self.spawn_item_btn.setEnabled(has_selection)
        self.edit_mold_btn.setEnabled(has_selection)
        self.del_mold_btn.setEnabled(has_selection)
        self.set_tool_btn.setEnabled(has_selection)

    def on_item_selected(self):
        has_selection = bool(
            self.item_table.selectionModel().selectedRows()
        )
        self.edit_item_btn.setEnabled(has_selection)
        self.destroy_item_btn.setEnabled(has_selection)

    def _mold_has_tag(self, mold, tag: str) -> bool:
        tags = [
            t.strip() for t in (mold.tags or "").split(",")
        ]
        return tag in tags

    def _warn(self, message: str):
        QMessageBox.warning(
            self,
            "Not available",
            message,
            QMessageBox.StandardButton.Ok,
        )
