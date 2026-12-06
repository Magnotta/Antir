from contextlib import contextmanager

from PyQt6.QtGui import QFont, QIcon, QPixmap, QPainter
from PyQt6.QtWidgets import (
    QWidget,
    QLabel,
    QPushButton,
    QTableWidget,
    QTableWidgetItem,
    QHBoxLayout,
    QVBoxLayout,
    QMessageBox,
    QHeaderView,
    QSplitter,
    QAbstractItemView,
)
from PyQt6.QtCore import Qt, QSize

from db.models.location import Locality
from db.repository.location import LocationRepository
from core.game_state import GameState
from ui.style import INCOMPLETE_BG, INCOMPLETE_FG
from ui.dialogs.site_editor import SiteEditorDialog
from ui.dialogs.path_editor import PathEditorDialog
from ui.dialogs.localities_dialog import LocalitiesDialog
from ui.dialogs.path_traverse import PathTraverseDialog


_SPEC_ICON_SIZE = 24


_SPEC_ICON_GAP = 2


_SPECS_COLS = 2


_SPECS_ROWS = 2


_SPEC_ICONS = (
    ("./ui/icons/ventilated.png", "ventilated"),
    ("./ui/icons/rain_shelter.png", "rain_shelter"),
    ("./ui/icons/sun_shelter.png", "sun_shelter"),
    ("./ui/icons/insulation.png", "insulation"),
)


_SPECS_WIDTH = (
    _SPECS_COLS * _SPEC_ICON_SIZE
    + (_SPECS_COLS - 1) * _SPEC_ICON_GAP
)  # 50

_SPECS_HEIGHT = (
    _SPECS_ROWS * _SPEC_ICON_SIZE
    + (_SPECS_ROWS - 1) * _SPEC_ICON_GAP
)  # 50

_MAX_SITE_ROW_HEIGHT = 100


def _is_path_terrain_complete(
    path, terrain_conditions
) -> bool:
    """True iff `terrain_conditions` tile [0, path.length_m]
    exactly: no gap, no overlap.

    `terrain_conditions` must already be the path's
    SegmentCondition rows with kind == "terrain".
    """
    if not terrain_conditions:
        return False
    sorted_conds = sorted(
        terrain_conditions, key=lambda c: c.start
    )
    cursor = 0
    for cond in sorted_conds:
        if cond.start > cursor:
            return False  # gap
        if cond.start < cursor:
            return False  # overlap
        cursor = cond.end
    return cursor >= path.length_m


class LocationTab(QWidget):
    def __init__(
        self, repo: LocationRepository, state: GameState
    ):
        super().__init__()
        self.repo = repo
        # `state` is no longer read anywhere in this tab -- the tab is
        # purely a viewing utility and owns its own `viewing_locality`
        # rather than reflecting `state.locality`. Kept on the
        # signature so existing call sites don't need to change.
        self.game_state = state
        self.viewing_locality: Locality | None = None
        self._current_sites = []
        self._current_paths = []

        self.setWindowTitle("Location Viewer")
        self.resize(1100, 750)

        self.localities_btn = QPushButton("Localities")
        self.localities_btn.clicked.connect(
            self.open_localities_dialog
        )

        # --------------------------------------------------------------
        # Left panel: sites in the viewing locality
        # --------------------------------------------------------------
        self.sites_label = QLabel("Sites")
        self.sites_label.setAlignment(
            Qt.AlignmentFlag.AlignCenter
        )

        self.sites_table = self._make_table(
            ["ID", "Name", "Description", "Specs"],
            stretch_col=2,
        )
        self.sites_table.setIconSize(
            QSize(_SPECS_WIDTH, _SPECS_HEIGHT)
        )
        self.sites_table.itemSelectionChanged.connect(
            self._update_button_states
        )
        self.sites_table.itemDoubleClicked.connect(
            lambda *_: self.edit_selected_site()
        )

        left_layout = QVBoxLayout()
        left_layout.addWidget(self.sites_label)
        left_layout.addWidget(self.sites_table)

        # --------------------------------------------------------------
        # Right panel: paths touching this locality + forks on the
        # currently selected path
        # --------------------------------------------------------------
        self.paths_label = QLabel("Paths")
        self.paths_label.setAlignment(
            Qt.AlignmentFlag.AlignCenter
        )

        self.paths_table = self._make_table(
            [
                "ID",
                "Direction",
                "Other End",
                "Length (m)",
                "Description",
            ],
            stretch_col=4,
        )
        self.paths_table.itemSelectionChanged.connect(
            self.on_path_selected
        )
        self.paths_table.itemDoubleClicked.connect(
            lambda *_: self.edit_selected_path()
        )

        self.forks_label = QLabel("Forks on Selected Path")
        self.forks_label.setAlignment(
            Qt.AlignmentFlag.AlignCenter
        )

        self.forks_table = self._make_table(
            [
                "ID",
                "Position (m)",
                "Destination",
                "Description",
            ],
            stretch_col=3,
        )

        right_layout = QVBoxLayout()
        right_layout.addWidget(self.paths_label)
        right_layout.addWidget(self.paths_table)
        right_layout.addWidget(self.forks_label)
        right_layout.addWidget(self.forks_table)

        left_widget = QWidget()
        left_widget.setLayout(left_layout)
        right_widget = QWidget()
        right_widget.setLayout(right_layout)

        splitter = QSplitter(Qt.Orientation.Horizontal)
        splitter.addWidget(left_widget)
        splitter.addWidget(right_widget)
        splitter.setStretchFactor(0, 1)
        splitter.setStretchFactor(1, 1)
        splitter.setSizes([550, 550])

        # --------------------------------------------------------------
        # Bottom: viewing locality label (big, bold, centered)
        # --------------------------------------------------------------
        self.viewing_locality_label = QLabel(
            "Viewing locality: None"
        )
        self.viewing_locality_label.setAlignment(
            Qt.AlignmentFlag.AlignCenter
        )
        label_font = QFont()
        label_font.setPointSize(14)
        label_font.setBold(True)
        self.viewing_locality_label.setFont(label_font)

        # --------------------------------------------------------------
        # Bottom: unified button row (sites | localities | paths)
        # --------------------------------------------------------------
        self.add_site_btn = QPushButton("Add Site")
        self.add_site_btn.clicked.connect(self.add_site)
        self.edit_site_btn = QPushButton("Edit Site")
        self.edit_site_btn.clicked.connect(
            self.edit_selected_site
        )
        self.delete_site_btn = QPushButton("Delete Site")
        self.delete_site_btn.clicked.connect(
            self.delete_selected_site
        )

        self.new_path_btn = QPushButton("New Path")
        self.new_path_btn.clicked.connect(self.add_path)
        self.edit_path_btn = QPushButton("Edit Path")
        self.edit_path_btn.clicked.connect(
            self.edit_selected_path
        )
        self.delete_path_btn = QPushButton("Delete Path")
        self.delete_path_btn.clicked.connect(
            self.delete_selected_path
        )
        self.traverse_path_btn = QPushButton(
            "Traverse Path"
        )
        self.traverse_path_btn.clicked.connect(
            self.traverse_selected_path
        )
        # Intentionally not connected -- forks and conditions will be
        # handled inside a dedicated path-traversing dialog.

        buttons_row = QHBoxLayout()
        buttons_row.addWidget(self.add_site_btn)
        buttons_row.addWidget(self.edit_site_btn)
        buttons_row.addWidget(self.delete_site_btn)
        buttons_row.addStretch()
        buttons_row.addWidget(self.localities_btn)
        buttons_row.addStretch()
        buttons_row.addWidget(self.new_path_btn)
        buttons_row.addWidget(self.edit_path_btn)
        buttons_row.addWidget(self.delete_path_btn)
        buttons_row.addWidget(self.traverse_path_btn)

        # --------------------------------------------------------------
        # Assemble
        # --------------------------------------------------------------
        main_layout = QVBoxLayout(self)
        main_layout.addWidget(splitter, 1)
        main_layout.addWidget(self.viewing_locality_label)
        main_layout.addLayout(buttons_row)

        self.refresh_viewing_locality_panels()
        self._update_button_states()

    # ==================================================================
    # Helpers
    # ==================================================================

    def _make_table(
        self, headers: list[str], stretch_col: int
    ) -> QTableWidget:
        table = QTableWidget()
        table.setColumnCount(len(headers))
        table.setHorizontalHeaderLabels(headers)
        table.setEditTriggers(
            QAbstractItemView.EditTrigger.NoEditTriggers
        )
        table.setSelectionBehavior(
            QAbstractItemView.SelectionBehavior.SelectRows
        )
        table.setSelectionMode(
            QAbstractItemView.SelectionMode.SingleSelection
        )
        table.verticalHeader().setVisible(False)
        header = table.horizontalHeader()
        for col in range(len(headers)):
            if col == stretch_col:
                header.setSectionResizeMode(
                    col, QHeaderView.ResizeMode.Stretch
                )
            else:
                header.setSectionResizeMode(
                    col,
                    QHeaderView.ResizeMode.ResizeToContents,
                )
        return table

    def open_localities_dialog(self):
        dialog = LocalitiesDialog(self.repo, parent=self)
        dialog.exec()

        # The dialog can hand back a locality the user explicitly
        # asked to view. If they didn't, keep whatever we were already
        # viewing -- but re-fetch in case it was renamed, and drop it
        # if it was deleted.
        if dialog.viewed_locality is not None:
            self.viewing_locality = dialog.viewed_locality
        else:
            current = self.viewing_locality
            if current is not None:
                still_exists = any(
                    loc.id == current.id
                    for loc in self.repo.get_all_localities()
                )
                if not still_exists:
                    self.viewing_locality = None
                else:
                    self.viewing_locality = (
                        self.repo.get_locality_by_id(
                            current.id
                        )
                    )

        self.refresh_viewing_locality_panels()
        self._update_button_states()

    def traverse_selected_path(self):
        path = self.get_selected_path()
        if path is None:
            return
        dialog = PathTraverseDialog(
            self.repo,
            path,
            self.viewing_locality,
            parent=self,
        )
        dialog.exec()
        # The timeline may have edited forks/conditions -- refresh so
        # the forks table on the tab reflects any changes.
        self.refresh_viewing_locality_panels()

    @staticmethod
    def _specs_icon(site) -> QIcon:
        """Compose the three spec icons into a 2×2 grid.
        Inactive specs are drawn at 15% opacity; active ones at
        100%. The fourth cell stays transparent."""
        combined = QPixmap(_SPECS_WIDTH, _SPECS_HEIGHT)
        combined.fill(Qt.GlobalColor.transparent)
        painter = QPainter(combined)
        for index, (path, attr) in enumerate(_SPEC_ICONS):
            src = QPixmap(path).scaled(
                _SPEC_ICON_SIZE,
                _SPEC_ICON_SIZE,
                Qt.AspectRatioMode.KeepAspectRatio,
                Qt.TransformationMode.SmoothTransformation,
            )
            col = index % _SPECS_COLS
            row = index // _SPECS_COLS
            x = col * (_SPEC_ICON_SIZE + _SPEC_ICON_GAP)
            y = row * (_SPEC_ICON_SIZE + _SPEC_ICON_GAP)
            painter.setOpacity(
                1.0 if getattr(site, attr, False) else 0.15
            )
            painter.drawPixmap(x, y, src)
        painter.end()
        return QIcon(combined)

    @staticmethod
    def _site_label(site) -> str | None:
        """'Name (Locality)' for locality-anchored sites,
        'Name' for path-anchored ones, None for a missing site.
        """
        if site is None:
            return None
        if site.locality is not None:
            return f"{site.name} ({site.locality.name})"
        return site.name

    @classmethod
    def _describe_path(
        cls, path, current_locality
    ) -> tuple[str, str]:
        """Return (direction, other_end_label) for a path shown in the
        viewing locality's list.

        - Both endpoints here  -> "↔ internal", "(internal)"
        - Only origin here     -> "outgoing →", destination site
        - Only destination     -> "← incoming", origin site (or "(fork)")
        """
        current_id = current_locality.id
        origin_here = (
            path.origin_locality is not None
            and path.origin_locality.id == current_id
        )
        dest_here = (
            path.destination_locality is not None
            and path.destination_locality.id == current_id
        )

        if origin_here and dest_here:
            return "↔ internal", "(internal)"
        if origin_here:
            other = (
                cls._site_label(path.destination_site)
                or "(unknown)"
            )
            return "outgoing →", other
        if dest_here:
            other = (
                cls._site_label(path.origin_site)
                or "(fork)"
            )
            return "← incoming", other
        return "?", "(?)"

    @contextmanager
    def transaction(self):
        """Unit-of-work: commit on success, roll back on error."""
        try:
            yield
            self.repo.session.commit()
        except Exception:
            self.repo.session.rollback()
            raise

    # ==================================================================
    # Selection
    # ==================================================================

    def get_selected_site(self):
        row = self.sites_table.currentRow()
        if row < 0 or row >= len(self._current_sites):
            return None
        return self._current_sites[row]

    def get_selected_path(self):
        row = self.paths_table.currentRow()
        if row < 0 or row >= len(self._current_paths):
            return None
        return self._current_paths[row]

    def _update_button_states(self):
        has_locality = self.viewing_locality is not None
        has_site = self.get_selected_site() is not None
        has_path = self.get_selected_path() is not None

        self.add_site_btn.setEnabled(has_locality)
        self.edit_site_btn.setEnabled(has_site)
        self.delete_site_btn.setEnabled(has_site)

        self.new_path_btn.setEnabled(has_locality)
        self.edit_path_btn.setEnabled(has_path)
        self.delete_path_btn.setEnabled(has_path)
        self.traverse_path_btn.setEnabled(has_path)

    def on_path_selected(self):
        self.refresh_forks_table()
        self._update_button_states()

    # ==================================================================
    # Refresh
    # ==================================================================

    def refresh_viewing_locality_panels(self):
        locality = self.viewing_locality

        if locality is None:
            self.viewing_locality_label.setText(
                "Viewing locality: None"
            )
            self._current_sites = []
            self._current_paths = []
            self.sites_table.setRowCount(0)
            self.paths_table.setRowCount(0)
            self.forks_table.setRowCount(0)
            return

        self.viewing_locality_label.setText(
            f"Viewing locality {locality.name}"
        )

        # ---- Sites ---------------------------------------------------
        self._current_sites = (
            self.repo.get_all_sites_in_locality(locality.id)
        )
        self.sites_table.blockSignals(True)
        self.sites_table.setRowCount(
            len(self._current_sites)
        )
        for row, site in enumerate(self._current_sites):
            self.sites_table.setItem(
                row, 0, QTableWidgetItem(str(site.id))
            )
            self.sites_table.setItem(
                row, 1, QTableWidgetItem(site.name)
            )
            self.sites_table.setItem(
                row,
                2,
                QTableWidgetItem(site.description or ""),
            )
            self.sites_table.setItem(
                row,
                3,
                QTableWidgetItem(
                    self._specs_icon(site), ""
                ),
            )
        self.sites_table.resizeRowsToContents()
        for row in range(self.sites_table.rowCount()):
            if (
                self.sites_table.rowHeight(row)
                > _MAX_SITE_ROW_HEIGHT
            ):
                self.sites_table.setRowHeight(
                    row, _MAX_SITE_ROW_HEIGHT
                )
        self.sites_table.clearSelection()
        self.sites_table.blockSignals(False)
        self.sites_table.clearSelection()
        self.sites_table.blockSignals(False)

        # ---- Paths ---------------------------------------------------
        self._current_paths = (
            self.repo.get_all_paths_touching_locality(
                locality.id
            )
        )
        path_ids = [p.id for p in self._current_paths]
        terrain_map = (
            self.repo.get_terrain_conditions_of_paths(
                path_ids
            )
        )
        incomplete_path_ids = {
            p.id
            for p in self._current_paths
            if not _is_path_terrain_complete(
                p, terrain_map.get(p.id, [])
            )
        }
        self.paths_table.blockSignals(True)
        self.paths_table.setRowCount(
            len(self._current_paths)
        )
        for row, path in enumerate(self._current_paths):
            direction, other = self._describe_path(
                path, locality
            )
            self.paths_table.setItem(
                row, 0, QTableWidgetItem(str(path.id))
            )
            self.paths_table.setItem(
                row, 1, QTableWidgetItem(direction)
            )
            self.paths_table.setItem(
                row, 2, QTableWidgetItem(other)
            )
            self.paths_table.setItem(
                row, 3, QTableWidgetItem(str(path.length_m))
            )
            self.paths_table.setItem(
                row,
                4,
                QTableWidgetItem(path.description or ""),
            )
            if path.id in incomplete_path_ids:
                for col in range(5):
                    item = self.paths_table.item(row, col)
                    item.setBackground(INCOMPLETE_BG)
                    item.setForeground(INCOMPLETE_FG)
        self.paths_table.clearSelection()
        self.paths_table.blockSignals(False)

        self.refresh_forks_table()

    def refresh_forks_table(self):
        path = self.get_selected_path()
        if path is None:
            self.forks_table.setRowCount(0)
            return

        forks = list(path.forks)

        # Validate each fork's child path in one batch.
        child_ids = list(
            {
                f.child_path_id
                for f in forks
                if f.child_path_id is not None
            }
        )
        terrain_map = (
            self.repo.get_terrain_conditions_of_paths(
                child_ids
            )
        )
        incomplete_child_ids = {
            f.child_path_id
            for f in forks
            if f.child_path is not None
            and not _is_path_terrain_complete(
                f.child_path,
                terrain_map.get(f.child_path.id, []),
            )
        }

        self.forks_table.setRowCount(len(forks))
        for row, fork in enumerate(forks):
            child = fork.child_path
            dest_label = (
                self._site_label(child.destination_site)
                if child is not None
                else "(missing child path)"
            )
            self.forks_table.setItem(
                row, 0, QTableWidgetItem(str(fork.id))
            )
            self.forks_table.setItem(
                row,
                1,
                QTableWidgetItem(str(fork.position_m)),
            )
            self.forks_table.setItem(
                row, 2, QTableWidgetItem(dest_label)
            )
            self.forks_table.setItem(
                row,
                3,
                QTableWidgetItem(fork.description or ""),
            )
            if fork.child_path_id in incomplete_child_ids:
                for col in range(4):
                    item = self.forks_table.item(row, col)
                    if item is not None:
                        item.setBackground(INCOMPLETE_BG)
                        item.setForeground(INCOMPLETE_FG)

    # ==================================================================
    # Site CRUD
    # ==================================================================

    def add_site(self):
        locality = self.viewing_locality
        if locality is None:
            QMessageBox.warning(
                self,
                "No Locality In View",
                "Open Localities and view one before adding a site.",
            )
            return
        dialog = SiteEditorDialog(
            self.repo, locality=locality, parent=self
        )
        if not dialog.exec():
            return
        data = dialog.get_data()
        try:
            with self.transaction():
                self.repo.add_site(**data)
        except Exception as e:
            QMessageBox.critical(self, "Error", str(e))
            return
        self.refresh_viewing_locality_panels()

    def edit_selected_site(self):
        site = self.get_selected_site()
        if site is None:
            return
        dialog = SiteEditorDialog(
            self.repo, site=site, parent=self
        )
        if not dialog.exec():
            return
        data = dialog.get_data()
        try:
            with self.transaction():
                self.repo.update_site(site.id, **data)
        except Exception as e:
            QMessageBox.critical(self, "Error", str(e))
            return
        self.refresh_viewing_locality_panels()

    def delete_selected_site(self):
        site = self.get_selected_site()
        if site is None:
            return
        confirm = QMessageBox.question(
            self,
            "Delete Site",
            f"Delete site {site.name!r}?",
            QMessageBox.StandardButton.Yes
            | QMessageBox.StandardButton.No,
            QMessageBox.StandardButton.No,
        )
        if confirm != QMessageBox.StandardButton.Yes:
            return
        try:
            with self.transaction():
                self.repo.delete_site(site.id)
        except Exception as e:
            QMessageBox.critical(self, "Error", str(e))
            return
        self.refresh_viewing_locality_panels()

    # ==================================================================
    # Path CRUD
    # ==================================================================

    def add_path(self):
        locality = self.viewing_locality
        if locality is None:
            QMessageBox.warning(
                self,
                "No Locality In View",
                "Open Localities and view one before adding a path.",
            )
            return
        dialog = PathEditorDialog(
            self.repo, locality, parent=self
        )
        if not dialog.exec():
            return
        data = dialog.get_data()
        try:
            with self.transaction():
                self.repo.add_path(**data)
        except Exception as e:
            QMessageBox.critical(self, "Error", str(e))
            return
        self.refresh_viewing_locality_panels()

    def edit_selected_path(self):
        path = self.get_selected_path()
        if path is None:
            return
        dialog = PathEditorDialog(
            self.repo,
            self.viewing_locality,
            path=path,
            parent=self,
        )
        if not dialog.exec():
            return
        data = dialog.get_data()
        try:
            with self.transaction():
                self.repo.update_path(path.id, **data)
        except Exception as e:
            QMessageBox.critical(self, "Error", str(e))
            return
        self.refresh_viewing_locality_panels()

    def delete_selected_path(self):
        path = self.get_selected_path()
        if path is None:
            return
        confirm = QMessageBox.question(
            self,
            "Delete Path",
            f"Delete path {path.id}?\n\n"
            "This cascades to its conditions, its forks, and any "
            "sites anchored to it.",
            QMessageBox.StandardButton.Yes
            | QMessageBox.StandardButton.No,
            QMessageBox.StandardButton.No,
        )
        if confirm != QMessageBox.StandardButton.Yes:
            return
        try:
            with self.transaction():
                self.repo.delete_path(path.id)
        except Exception as e:
            QMessageBox.critical(self, "Error", str(e))
            return
        self.refresh_viewing_locality_panels()
