from contextlib import contextmanager

from PyQt6.QtCore import Qt, pyqtSignal
from PyQt6.QtGui import QFont
from PyQt6.QtWidgets import (
    QFrame,
    QLabel,
    QMessageBox,
    QScrollArea,
    QSizePolicy,
    QVBoxLayout,
    QWidget,
)


from db.models.location import (
    Path,
    SegmentCondition,
    PointCondition,
    Fork,
)
from db.repository.location import LocationRepository
from ui.dialogs.path_condition_editor import (
    ConditionEditorDialog,
)
from ui.dialogs.fork_editor import ForkEditorDialog


def _marker_style(kind: str, selected: bool) -> str:
    bg, light, strong = {
        "fork": ("#dbeafe", "#60a5fa", "#2563eb"),
        "fork_origin": ("#dbeafe", "#60a5fa", "#2563eb"),
        "fork_ref": ("#f0f9ff", "#bae6fd", "#0ea5e9"),
        "segment": ("#fef3c7", "#fbbf24", "#f59e0b"),
        "point": ("#d1fae5", "#34d399", "#10b981"),
    }[kind]
    border = (
        f"2px solid {strong}"
        if selected
        else f"1px solid {light}"
    )
    return (
        f"background-color: {bg};"
        f" border: {border};"
        f" border-left: 4px solid {strong};"
        f" border-radius: 4px;"
        f" padding: 5px;"
    )


class _ClickableLabel(QLabel):
    clicked = pyqtSignal()
    double_clicked = pyqtSignal()

    def mousePressEvent(self, event):
        if event.button() == Qt.MouseButton.LeftButton:
            self.clicked.emit()
        super().mousePressEvent(event)

    def mouseDoubleClickEvent(self, event):
        self.double_clicked.emit()
        super().mouseDoubleClickEvent(event)


class PathlineWidget(QWidget):
    """Vertical, direction-aware timeline view of a single Path."""

    selection_changed = pyqtSignal()

    def __init__(
        self,
        repo: LocationRepository,
        path: Path,
        viewing_locality,
        parent=None,
    ):
        super().__init__(parent)
        self.repo = repo
        self.path = path
        self.viewing_locality = viewing_locality
        self.reverse = self._compute_reverse()
        self._marker_frames: list[tuple[dict, QFrame]] = []
        self._selected_marker: dict | None = None

        outer = QVBoxLayout(self)
        outer.setContentsMargins(0, 0, 0, 0)

        self.header_label = QLabel()
        self.header_label.setAlignment(
            Qt.AlignmentFlag.AlignCenter
        )
        header_font = QFont()
        header_font.setPointSize(12)
        header_font.setBold(True)
        self.header_label.setFont(header_font)
        outer.addWidget(self.header_label)

        self.scroll = QScrollArea()
        self.scroll.setWidgetResizable(True)
        self.scroll.setHorizontalScrollBarPolicy(
            Qt.ScrollBarPolicy.ScrollBarAlwaysOff
        )
        self.scroll.setMinimumHeight(150)
        outer.addWidget(self.scroll, 1)

        self.container = QWidget()
        self.markers_layout = QVBoxLayout(self.container)
        self.markers_layout.setSpacing(10)
        self.markers_layout.setContentsMargins(
            20, 20, 20, 20
        )
        self.scroll.setWidget(self.container)

        self.refresh()

    # ------------------------------------------------------------------
    # Direction
    # ------------------------------------------------------------------

    def _compute_reverse(self) -> bool:
        if self.viewing_locality is None:
            return False
        origin = self.path.origin_locality
        dest = self.path.destination_locality
        if (
            origin is not None
            and origin.id == self.viewing_locality.id
        ):
            return False
        if (
            dest is not None
            and dest.id == self.viewing_locality.id
        ):
            return True
        return False

    def _display_position(self, pos_m: int) -> int:
        if self.reverse:
            return self.path.length_m - pos_m
        return pos_m

    # ------------------------------------------------------------------
    # Marker collection
    # ------------------------------------------------------------------

    def _build_markers(self) -> list[dict]:
        markers: list[dict] = []

        for fork in self.repo.get_forks_on_path(
            self.path.id
        ):
            child = fork.child_path
            child_dest = (
                child.destination_site if child else None
            )
            if (
                child_dest is not None
                and child_dest.locality is not None
            ):
                dest_label = child_dest.locality.name
            elif child_dest is not None:
                dest_label = child_dest.name
            else:
                dest_label = "?"
            disp = self._display_position(fork.position_m)
            markers.append(
                {
                    "position": disp,
                    "kind": "fork",
                    "text": (
                        f"<b>Fork → {dest_label}</b><br>"
                        f"{disp} m<br>"
                        f"{fork.description or '(no description)'}"
                    ),
                    "data": fork,
                }
            )

        # Fork this path was spawned from (parent side).
        fork_origin = self.path.fork_origin
        if (
            fork_origin is not None
            and fork_origin.parent_path is not None
        ):
            parent = fork_origin.parent_path
            fork_disp = self._display_position(0)
            parent_origin_loc = parent.origin_locality
            parent_dest_loc = parent.destination_locality
            origin_name = (
                parent_origin_loc.name
                if parent_origin_loc is not None
                else "(fork)"
            )
            dest_name = (
                parent_dest_loc.name
                if parent_dest_loc is not None
                else "?"
            )

            # The fork that spawned this path.
            markers.append(
                {
                    "position": fork_disp,
                    "kind": "fork_origin",
                    "text": (
                        f"<b>Fork</b><br>"
                        f"{fork_disp} m<br>"
                        f"{fork_origin.description or '(no description)'}"
                    ),
                    "data": fork_origin,
                }
            )

            # Branches reachable past the fork on the parent path.
            origin_distance = fork_origin.position_m
            dest_distance = (
                parent.length_m - fork_origin.position_m
            )
            if self.reverse:
                origin_pos = fork_disp + origin_distance
                dest_pos = fork_disp + dest_distance
            else:
                origin_pos = fork_disp - origin_distance
                dest_pos = fork_disp - dest_distance

            markers.append(
                {
                    "position": origin_pos,
                    "kind": "fork_ref",
                    "text": (
                        f"<b>via fork → {origin_name}</b><br>"
                        f"{origin_distance} m from fork"
                    ),
                    "data": None,
                }
            )
            markers.append(
                {
                    "position": dest_pos,
                    "kind": "fork_ref",
                    "text": (
                        f"<b>via fork → {dest_name}</b><br>"
                        f"{dest_distance} m from fork"
                    ),
                    "data": None,
                }
            )

        for seg in self.repo.get_segment_conditions_on_path(
            self.path.id
        ):
            s_disp = self._display_position(seg.start)
            e_disp = self._display_position(seg.end)
            if self.reverse:
                s_role, e_role = "end", "start"
            else:
                s_role, e_role = "start", "end"
            markers.append(
                {
                    "position": s_disp,
                    "kind": "segment",
                    "text": (
                        f"<b>Segment {s_role}: {seg.kind}</b><br>"
                        f"{s_disp} m"
                    ),
                    "data": seg,
                }
            )
            markers.append(
                {
                    "position": e_disp,
                    "kind": "segment",
                    "text": (
                        f"<b>Segment {e_role}: {seg.kind}</b><br>"
                        f"{e_disp} m"
                    ),
                    "data": seg,
                }
            )

        for pc in self.repo.get_point_conditions_on_path(
            self.path.id
        ):
            disp = self._display_position(pc.position)
            markers.append(
                {
                    "position": disp,
                    "kind": "point",
                    "text": (
                        f"<b>Point: {pc.kind}</b><br>"
                        f"{disp} m"
                    ),
                    "data": pc,
                }
            )

        markers.sort(key=lambda m: m["position"])
        return markers

    # ------------------------------------------------------------------
    # Rendering
    # ------------------------------------------------------------------

    def _update_header(self):
        origin_name = (
            self.path.origin_locality.name
            if self.path.origin_locality is not None
            else "(fork)"
        )
        dest_name = (
            self.path.destination_locality.name
            if self.path.destination_locality is not None
            else "?"
        )
        if self.reverse:
            self.header_label.setText(
                f"Path {self.path.id}: {dest_name} → {origin_name} "
                f"(reversed)\n"
                f"Total distance {self.path.length_m}"
            )
        else:
            self.header_label.setText(
                f"Path {self.path.id}: {origin_name} → {dest_name}"
            )

    def _clear_markers(self):
        while self.markers_layout.count():
            item = self.markers_layout.takeAt(0)
            w = item.widget()
            if w is not None:
                w.deleteLater()

    def _make_marker_widget(self, marker: dict) -> QFrame:
        frame = QFrame()
        frame.setStyleSheet(
            _marker_style(marker["kind"], False)
        )
        frame.setSizePolicy(
            QSizePolicy.Policy.Preferred,
            QSizePolicy.Policy.Minimum,
        )
        frame_layout = QVBoxLayout(frame)
        frame_layout.setContentsMargins(0, 0, 0, 0)

        label = _ClickableLabel(marker["text"])
        label.setTextFormat(Qt.TextFormat.RichText)
        label.setWordWrap(True)
        label.setStyleSheet(
            "background: transparent; border: none; padding: 0;"
        )
        label.clicked.connect(
            lambda m=marker, f=frame: self._select_marker(
                m, f
            )
        )
        label.double_clicked.connect(
            lambda m=marker: self._open_marker(m)
        )
        frame_layout.addWidget(label)
        return frame

    def _select_marker(self, marker: dict, frame: QFrame):
        if marker["kind"] == "fork_ref":
            return  # reference-only, not selectable
        for m, f in self._marker_frames:
            f.setStyleSheet(
                _marker_style(m["kind"], m is marker)
            )
        self._selected_marker = marker
        self.selection_changed.emit()

    def refresh(self):
        self._update_header()
        self._clear_markers()
        self._marker_frames = []
        self._selected_marker = None

        markers = self._build_markers()
        if not markers:
            empty = QLabel(
                "No forks or conditions on this path."
            )
            empty.setAlignment(Qt.AlignmentFlag.AlignCenter)
            empty.setStyleSheet(
                "color: #6b7280; padding: 20px;"
            )
            self.markers_layout.addWidget(empty)
            self.markers_layout.addStretch()
            self.selection_changed.emit()
            return

        for marker in markers:
            frame = self._make_marker_widget(marker)
            self._marker_frames.append((marker, frame))
            self.markers_layout.addWidget(frame)
        self.markers_layout.addStretch()
        self.selection_changed.emit()

    # ------------------------------------------------------------------
    # Selection API
    # ------------------------------------------------------------------

    def selected_condition(self):
        """PointCondition / SegmentCondition currently selected, or
        None if nothing (or a fork) is selected."""
        if self._selected_marker is None:
            return None
        if self._selected_marker["kind"] in (
            "point",
            "segment",
        ):
            return self._selected_marker["data"]
        return None

    def has_condition_selected(self) -> bool:
        return self.selected_condition() is not None

    def selected_fork(self):
        """Fork currently selected, or None if nothing (or a
        condition) is selected."""
        if self._selected_marker is None:
            return None
        if self._selected_marker["kind"] == "fork":
            return self._selected_marker["data"]
        return None

    def has_fork_selected(self) -> bool:
        return self.selected_fork() is not None

    # ------------------------------------------------------------------
    # Double-click dispatch
    # ------------------------------------------------------------------

    def _open_marker(self, marker: dict):
        if marker.get("data") is None:
            return
        kind = marker["kind"]
        if kind in ("fork", "fork_origin"):
            self._edit_fork(marker["data"])
        elif kind == "segment":
            self._edit_segment_condition(marker["data"])
        elif kind == "point":
            self._edit_point_condition(marker["data"])

    @contextmanager
    def transaction(self):
        try:
            yield
            self.repo.session.commit()
        except Exception:
            self.repo.session.rollback()
            raise

    def _edit_fork(self, fork: Fork):
        parent_path = fork.parent_path or self.path
        dialog = ForkEditorDialog(
            self.repo, parent_path, fork=fork, parent=self
        )
        if not dialog.exec():
            return
        data = dialog.get_data()
        child = fork.child_path
        try:
            with self.transaction():
                self.repo.update_fork(
                    fork.id,
                    position_m=data["position_m"],
                    description=data["description"],
                )
                if child is not None:
                    self.repo.update_path(
                        child.id,
                        destination_site=data[
                            "child_destination_site"
                        ],
                        length_m=data["child_length_m"],
                    )
        except Exception as e:
            QMessageBox.critical(self, "Error", str(e))
            return
        self.refresh()

    def _edit_point_condition(self, pc: PointCondition):
        dialog = ConditionEditorDialog(
            self.path, condition=pc, parent=self
        )
        if not dialog.exec():
            return
        data = dialog.get_data()
        data.pop("path_id", None)
        try:
            with self.transaction():
                self.repo.update_condition(pc, **data)
        except Exception as e:
            QMessageBox.critical(self, "Error", str(e))
            return
        self.refresh()

    def _edit_segment_condition(
        self, seg: SegmentCondition
    ):
        dialog = ConditionEditorDialog(
            self.path, condition=seg, parent=self
        )
        if not dialog.exec():
            return
        data = dialog.get_data()
        data.pop("path_id", None)
        try:
            with self.transaction():
                self.repo.update_condition(seg, **data)
        except Exception as e:
            QMessageBox.critical(self, "Error", str(e))
            return
        self.refresh()
