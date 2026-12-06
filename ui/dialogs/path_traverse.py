from contextlib import contextmanager
from PyQt6.QtWidgets import (
    QVBoxLayout,
    QDialog,
    QPushButton,
    QHBoxLayout,
    QMessageBox,
    QApplication,
)
from db.models.location import SegmentCondition
from db.repository.location import LocationRepository
from ui.widgets.pathline import PathlineWidget
from ui.dialogs.path_condition_editor import (
    ConditionEditorDialog,
)
from ui.dialogs.fork_editor import ForkEditorDialog


class PathTraverseDialog(QDialog):
    def __init__(
        self,
        repo: LocationRepository,
        path,
        viewing_locality,
        parent=None,
    ):
        super().__init__(parent)
        self.repo = repo
        self.path = path

        self.setWindowTitle(f"Traverse Path {path.id}")
        self.setModal(True)
        screen = (
            self.screen() or QApplication.primaryScreen()
        )
        avail = screen.availableGeometry()
        self.resize(
            min(640, int(avail.width() * 0.9)),
            min(760, int(avail.height() * 0.9)),
        )
        layout = QVBoxLayout(self)
        self.timeline = PathlineWidget(
            repo, path, viewing_locality, parent=self
        )
        layout.addWidget(self.timeline, 1)

        # -- Fork actions --
        self.add_fork_btn = QPushButton("Add Fork")
        self.add_fork_btn.clicked.connect(self._add_fork)
        self.delete_fork_btn = QPushButton("Delete Fork")
        self.delete_fork_btn.clicked.connect(
            self._delete_fork
        )

        # -- Condition actions --
        self.add_condition_btn = QPushButton(
            "Add Condition"
        )
        self.add_condition_btn.clicked.connect(
            self._add_condition
        )
        self.delete_condition_btn = QPushButton(
            "Delete Condition"
        )
        self.delete_condition_btn.clicked.connect(
            self._delete_condition
        )

        close_btn = QPushButton("Close")
        close_btn.clicked.connect(self.accept)

        btn_row = QHBoxLayout()
        btn_row.addWidget(self.add_fork_btn)
        btn_row.addWidget(self.delete_fork_btn)
        btn_row.addSpacing(16)
        btn_row.addWidget(self.add_condition_btn)
        btn_row.addWidget(self.delete_condition_btn)
        btn_row.addStretch()
        btn_row.addWidget(close_btn)
        layout.addLayout(btn_row)

        self.timeline.selection_changed.connect(
            self._update_delete_state
        )
        self._update_delete_state()

    @contextmanager
    def transaction(self):
        try:
            yield
            self.repo.session.commit()
        except Exception:
            self.repo.session.rollback()
            raise

    def _update_delete_state(self):
        self.delete_condition_btn.setEnabled(
            self.timeline.has_condition_selected()
        )
        self.delete_fork_btn.setEnabled(
            self.timeline.has_fork_selected()
        )

    # ------------------------------------------------------------------
    # Fork CRUD
    # ------------------------------------------------------------------

    def _add_fork(self):
        dialog = ForkEditorDialog(
            self.repo, self.path, parent=self
        )
        if not dialog.exec():
            return
        data = dialog.get_data()
        try:
            with self.transaction():
                self.repo.add_fork(
                    parent_path=self.path, **data
                )
        except Exception as e:
            QMessageBox.critical(self, "Error", str(e))
            return
        self.timeline.refresh()

    def _delete_fork(self):
        fork = self.timeline.selected_fork()
        if fork is None:
            return
        confirm = QMessageBox.question(
            self,
            "Delete Fork",
            "Delete this fork AND the child path it spawned?\n\n"
            "Deleting only the fork would leave the child path "
            "unreachable, so the whole branch is removed.",
            QMessageBox.StandardButton.Yes
            | QMessageBox.StandardButton.No,
            QMessageBox.StandardButton.No,
        )
        if confirm != QMessageBox.StandardButton.Yes:
            return
        try:
            with self.transaction():
                # Deleting the child path cascades back to the fork
                # via Path.fork_origin (cascade="all, delete-orphan").
                self.repo.delete_path(fork.child_path_id)
        except Exception as e:
            QMessageBox.critical(self, "Error", str(e))
            return
        self.timeline.refresh()

    # ------------------------------------------------------------------
    # Condition CRUD
    # ------------------------------------------------------------------

    def _add_condition(self):
        dialog = ConditionEditorDialog(
            self.path, parent=self
        )
        if not dialog.exec():
            return
        data = dialog.get_data()
        is_segment = dialog.is_segment()
        try:
            with self.transaction():
                if is_segment:
                    self.repo.add_segment_condition(**data)
                else:
                    self.repo.add_point_condition(**data)
        except Exception as e:
            QMessageBox.critical(self, "Error", str(e))
            return
        self.timeline.refresh()

    def _delete_condition(self):
        condition = self.timeline.selected_condition()
        if condition is None:
            return
        is_segment = isinstance(condition, SegmentCondition)
        kind = type(condition).__name__
        confirm = QMessageBox.question(
            self,
            "Delete Condition",
            f"Delete this {kind}?",
            QMessageBox.StandardButton.Yes
            | QMessageBox.StandardButton.No,
            QMessageBox.StandardButton.No,
        )
        if confirm != QMessageBox.StandardButton.Yes:
            return
        try:
            with self.transaction():
                if is_segment:
                    self.repo.delete_segment_condition(
                        condition
                    )
                else:
                    self.repo.delete_point_condition(
                        condition
                    )
        except Exception as e:
            QMessageBox.critical(self, "Error", str(e))
            return
        self.timeline.refresh()
