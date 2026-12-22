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
from PyQt6.QtCore import QModelIndex
from db.models.task import Task
from db.repository.task import TaskRepository
from db.repository.item import ItemRepository
from db.repository.location import LocationRepository
from systems.task_service.classes import TaskStatus
from ui.models.task_table import TaskTableModel
from ui.widgets.task_info_panel import TaskInfoPanel
from ui.dialogs.new_task import NewTaskDialog
from ui.dialogs.assign_participant import (
    AssignParticipantDialog,
)

# from ..dialogs.remove_participant import RemoveParticipantDialog


class TaskTab(QWidget):
    def __init__(
        self,
        task_repo: TaskRepository,
        item_repo: ItemRepository,
        loc_repo: LocationRepository,
        parent=None,
    ):
        super().__init__(parent)
        self.task_repo = task_repo
        self.item_repo = item_repo
        self.loc_repo = loc_repo

        self.search_task = QLineEdit()
        self.search_task.setPlaceholderText("Search tasks…")
        self.search_task.textChanged.connect(
            self.on_search_task
        )

        self.task_table_model = TaskTableModel()
        self.task_table = QTableView()
        self.task_table.setModel(self.task_table_model)
        header = self.task_table.horizontalHeader()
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
            3, QHeaderView.ResizeMode.ResizeToContents
        )
        header.setSectionResizeMode(
            4, QHeaderView.ResizeMode.ResizeToContents
        )
        header.setSectionResizeMode(
            5, QHeaderView.ResizeMode.Stretch
        )
        self.task_table.setSelectionBehavior(
            QTableView.SelectionBehavior.SelectRows
        )
        self.task_table.setSelectionMode(
            QTableView.SelectionMode.SingleSelection
        )
        self.task_table.verticalHeader().setVisible(False)
        self.task_table.selectionModel().selectionChanged.connect(
            self.on_task_selected
        )
        self.task_table.doubleClicked.connect(
            self.on_task_double_clicked
        )

        self.new_task_btn = QPushButton("New Task")
        self.new_task_btn.clicked.connect(self.new_task)

        self.assign_btn = QPushButton("Assign Participant")
        self.assign_btn.setEnabled(False)
        self.assign_btn.clicked.connect(
            self.assign_participant
        )

        self.remove_btn = QPushButton("Remove Participant")
        self.remove_btn.setEnabled(False)
        self.remove_btn.clicked.connect(
            self.remove_participant
        )

        self.pause_btn = QPushButton("Pause")
        self.pause_btn.setEnabled(False)
        self.pause_btn.clicked.connect(self.pause_task)

        self.resume_btn = QPushButton("Resume")
        self.resume_btn.setEnabled(False)
        self.resume_btn.clicked.connect(self.resume_task)

        self.info_panel = TaskInfoPanel(
            self.item_repo, parent=self
        )

        btn_layout = QHBoxLayout()
        btn_layout.addWidget(self.new_task_btn)
        btn_layout.addWidget(self.assign_btn)
        btn_layout.addWidget(self.remove_btn)
        btn_layout.addWidget(self.pause_btn)
        btn_layout.addWidget(self.resume_btn)

        left = QVBoxLayout()
        left.addWidget(self.search_task)
        left.addWidget(self.task_table)
        left.addLayout(btn_layout)

        layout = QHBoxLayout()
        layout.addLayout(left, 3)
        layout.addWidget(self.info_panel, 2)
        self.setLayout(layout)

        self.refresh_tasks()

    @contextmanager
    def transaction(self):
        try:
            yield
            self.task_repo.session.commit()
        except Exception:
            self.task_repo.session.rollback()
            raise

    # --- Refresh / selection ---------------------------------------------

    def refresh_tasks(self, search: str | None = None):
        tasks = self.task_repo.get_unfinished_tasks(
            search=search
        )
        self.task_table_model = TaskTableModel(tasks)
        self.task_table.setModel(self.task_table_model)
        self.task_table.selectionModel().selectionChanged.connect(
            self.on_task_selected
        )
        self.task_table.doubleClicked.connect(
            self.on_task_double_clicked
        )
        self.on_task_selected()

    def on_search_task(self, text: str):
        self.refresh_tasks(search=text)

    def _get_selected_task(self) -> Task | None:
        selection = (
            self.task_table.selectionModel().selectedRows()
        )
        if not selection:
            return None
        return self.task_table_model.tasks[
            selection[0].row()
        ]

    def on_task_selected(self):
        task = self._get_selected_task()
        has_selection = task is not None
        self.assign_btn.setEnabled(has_selection)
        self.remove_btn.setEnabled(has_selection)
        self.pause_btn.setEnabled(has_selection)
        self.resume_btn.setEnabled(has_selection)
        self.info_panel.set_task(task)

    def on_task_double_clicked(self, index: QModelIndex):
        if not index.isValid():
            return
        # open a task-detail dialog here later
        pass

    # --- Actions ---------------------------------------------------------

    def new_task(self):
        dlg = NewTaskDialog(
            self.task_repo,
            self.item_repo,
            self.loc_repo,
            participant_ids=[],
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
        self.refresh_tasks()

    def assign_participant(self):
        task = self._get_selected_task()
        if not task:
            return

        dlg = AssignParticipantDialog(
            self.task_repo,
            self.item_repo,
            task,
            player_fetch_fn=getattr(
                self, "player_fetch_fn", None
            ),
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
        self.refresh_tasks()

    def remove_participant(self):
        task = self._get_selected_task()
        if not task:
            return
        # dlg = RemoveParticipantDialog(task, self.task_repo, parent=self)
        # if dlg.exec():
        #     self.refresh_tasks()

    def pause_task(self):
        task = self._get_selected_task()
        if not task:
            return
        if task.status != TaskStatus.RUNNING.value:
            QMessageBox.warning(
                self,
                "Cannot pause",
                "Only running tasks can be paused.",
            )
            return
        try:
            with self.transaction():
                self.task_repo.set_task_status(
                    task, TaskStatus.PAUSED
                )
        except Exception as e:
            QMessageBox.critical(self, "Error", str(e))
            return
        self.refresh_tasks()

    def resume_task(self):
        task = self._get_selected_task()
        if not task:
            return
        if task.status != TaskStatus.PAUSED.value:
            QMessageBox.warning(
                self,
                "Cannot resume",
                "Only paused tasks can be resumed.",
            )
            return
        try:
            with self.transaction():
                self.task_repo.set_task_status(
                    task, TaskStatus.RUNNING
                )
        except Exception as e:
            QMessageBox.critical(self, "Error", str(e))
            return
        self.refresh_tasks()
