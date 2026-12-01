"""
NewTaskDialog: builds an unpersisted Task ORM instance from a TaskPreset.

Only fields that map to columns on Task are editable/persisted:
    participant_ids, location, workstation_id, task_material (tools),
    task_output (mold id), workload_total, starting_quality, notes.

Fields sourced from the preset that Task has no column for (cooperation
profile, technicalities, duration) are shown read-only, for consultation
only. They are looked up from the preset at runtime.

A preset has one physical activity, so each participant's tool widget is
filtered by that activity once a preset is chosen. Per-participant tool
ids are folded into Task.task_material as TaskItem(role=TOOL) dicts.
"""

from PyQt6.QtWidgets import (
    QDialog,
    QHBoxLayout,
    QVBoxLayout,
    QLabel,
    QScrollArea,
    QWidget,
    QFormLayout,
    QCheckBox,
    QSpinBox,
    QTableWidgetItem,
    QTableWidget,
    QTabWidget,
    QPlainTextEdit,
    QDialogButtonBox,
    QMessageBox,
    QHeaderView,
)
from PyQt6.QtCore import Qt

from systems.task_service.classes import (
    AspectVector,
    TaskPreset,
    TaskStatus,
    Technicality,
)
from systems.task_service.task_preset_repository import (
    load_presets,
    add_preset,
)
from db.models.task import Task, Participant
from ui.dialogs.task_preset_editor import (
    CreateTaskPresetDialog,
)
from ui.widgets.searchable_preset_list import (
    SearchablePresetList,
)
from ui.widgets.searchable_record_picker import (
    SearchableRecordPicker,
)
from ui.widgets.tool_assignment_widget import (
    ToolAssignmentWidget,
)


def _mold_label(mold) -> str:
    return mold.name


class NewTaskDialog(QDialog):
    def __init__(
        self,
        item_repository,
        participant_ids: list[int] | None = None,
        parent=None,
    ):
        super().__init__(parent)
        self.setWindowTitle("Create Task")
        self._item_repository = item_repository
        self._participant_ids = list(participant_ids or [])
        self._selected_preset: TaskPreset | None = None
        self._preset_technicalities: dict[
            str, Technicality
        ] = {}

        root = QHBoxLayout(self)

        # --- Left: preset picker -------------------------------------
        left = QVBoxLayout()
        left.addWidget(QLabel("Task Preset"))
        self.preset_list = SearchablePresetList(
            load_presets()
        )
        self.preset_list.preset_selected.connect(
            self._on_preset_selected
        )
        self.preset_list.create_requested.connect(
            self._open_create_preset_dialog
        )
        left.addWidget(self.preset_list)
        root.addLayout(left, stretch=1)

        # --- Right: everything else ---------------------------------
        right_scroll = QScrollArea()
        right_scroll.setWidgetResizable(True)
        self.right = QWidget()
        self.right.setEnabled(
            False
        )  # gated on a preset being selected
        form = QFormLayout(self.right)
        right_scroll.setWidget(self.right)
        root.addWidget(right_scroll, stretch=2)

        # --- Selected preset: read-only consultation -----------------
        form.addRow(QLabel("<b>Selected Preset</b>"))

        self.task_kind_label = QLabel("—")
        form.addRow("Task kind", self.task_kind_label)

        self.preset_skill_track_label = QLabel("—")
        form.addRow(
            "Skill track", self.preset_skill_track_label
        )

        self.preset_activity_label = QLabel("—")
        form.addRow(
            "Physical activity", self.preset_activity_label
        )

        self.preset_tool_label = QLabel("—")
        form.addRow("Tool mode", self.preset_tool_label)

        self.preset_metabolic_mult_label = QLabel("—")
        form.addRow(
            "Metabolic multiplier",
            self.preset_metabolic_mult_label,
        )

        self.preset_interruptibility_label = QLabel("—")
        form.addRow(
            "Interruptibility",
            self.preset_interruptibility_label,
        )

        self.preset_min_lighting_label = QLabel("—")
        form.addRow(
            "Min lighting", self.preset_min_lighting_label
        )

        self.preset_coop_label = QLabel("—")
        form.addRow(
            "Cooperation profile", self.preset_coop_label
        )

        # --- Editable Task fields ------------------------------------
        form.addRow(QLabel("<b>Task</b>"))

        self.location_spin = QSpinBox()
        self.location_spin.setRange(0, 1_000_000)
        form.addRow(
            "Location (site id)", self.location_spin
        )

        self.total_workload_spin = QSpinBox()
        self.total_workload_spin.setRange(1, 1_000_000)
        self.total_workload_spin.setValue(100)
        form.addRow(
            "Total workload", self.total_workload_spin
        )

        self.starting_quality_spin = QSpinBox()
        self.starting_quality_spin.setRange(0, 1000)
        self.starting_quality_spin.setValue(100)
        form.addRow(
            "Starting quality", self.starting_quality_spin
        )

        self.workstation_check = QCheckBox(
            "Requires workstation"
        )
        self.workstation_spin = QSpinBox()
        self.workstation_spin.setMaximum(1_000_000)
        self.workstation_spin.setEnabled(False)
        self.workstation_check.toggled.connect(
            self.workstation_spin.setEnabled
        )
        workstation_row = QHBoxLayout()
        workstation_row.addWidget(self.workstation_check)
        workstation_row.addWidget(self.workstation_spin)
        form.addRow("Workstation ID", workstation_row)

        # --- Technicalities: read-only from preset ------------------
        form.addRow(
            QLabel("<b>Technicalities (from preset)</b>")
        )
        self.technicalities_table = QTableWidget(0, 5)
        self.technicalities_table.setHorizontalHeaderLabels(
            [
                "key",
                "explanation",
                "trigger",
                "policy",
                "at",
            ]
        )
        self.technicalities_table.horizontalHeader().setSectionResizeMode(
            1, QHeaderView.ResizeMode.Stretch
        )
        self.technicalities_table.setEditTriggers(
            QTableWidget.EditTrigger.NoEditTriggers
        )
        self.technicalities_table.setMaximumHeight(120)
        form.addRow(self.technicalities_table)

        # --- Output --------------------------------------------------
        form.addRow(QLabel("<b>Output</b>"))
        self.mold_picker = SearchableRecordPicker(
            fetch_fn=lambda text: item_repository.get_all_molds(
                search=text
            ),
            label_fn=_mold_label,
            placeholder="Search molds...",
        )
        form.addRow("Output mold", self.mold_picker)

        # --- Participants & tools -----------------------------------
        form.addRow(QLabel("<b>Participants & Tools</b>"))
        self._participant_widgets: list[
            ToolAssignmentWidget
        ] = []
        self._participants_tabs = QTabWidget()
        if self._participant_ids:
            for participant_id in self._participant_ids:
                widget = ToolAssignmentWidget(
                    participant_id, item_repository
                )
                self._participant_widgets.append(widget)
                self._participants_tabs.addTab(
                    widget, f"Participant {participant_id}"
                )
            form.addRow(self._participants_tabs)
        else:
            form.addRow(
                QLabel(
                    "<i>No participants assigned yet. Use "
                    "'Assign Participant' after creating the task.</i>"
                )
            )

        self.notes_edit = QPlainTextEdit()
        self.notes_edit.setMaximumHeight(60)
        form.addRow("Notes", self.notes_edit)

        buttons = QDialogButtonBox(
            QDialogButtonBox.StandardButton.Ok
            | QDialogButtonBox.StandardButton.Cancel
        )
        buttons.accepted.connect(self._on_accept)
        buttons.rejected.connect(self.reject)
        form.addRow(buttons)

        # SearchablePresetList may have auto-selected during construction,
        # before we connected to its signal -- sync now.
        initial = self.preset_list.selected_preset()
        if initial is not None:
            self._on_preset_selected(initial)

    # --- Preset handling ---------------------------------------------

    def _on_accept(self):
        if self._selected_preset is None:
            QMessageBox.warning(
                self,
                "Task preset required",
                "Select a task preset before creating a task.",
            )
            return
        self.accept()

    def _on_preset_selected(self, preset: TaskPreset):
        self._selected_preset = preset
        self.right.setEnabled(True)

        self.task_kind_label.setText(preset.name)
        self.preset_skill_track_label.setText(
            preset.skill_track.value
        )
        self.preset_activity_label.setText(
            preset.activity.value
        )
        self.preset_tool_label.setText(
            preset.tool_modality.value
        )
        self.preset_metabolic_mult_label.setText(
            f"{preset.metabolic_mult:g}"
        )
        self.preset_interruptibility_label.setText(
            preset.interruptibility.value
        )
        self.preset_min_lighting_label.setText(
            str(preset.min_lighting)
        )
        self.preset_coop_label.setText(
            preset.cooperation_profile_key or "(none)"
        )

        self._preset_technicalities = dict(
            preset.technicalities
        )
        self._populate_technicalities_table(
            self._preset_technicalities
        )

        for widget in self._participant_widgets:
            widget.set_activity(preset.activity)

    def _open_create_preset_dialog(self):
        preset = CreateTaskPresetDialog.get_task_preset(
            self
        )
        if preset is not None:
            updated = add_preset(preset)
            self.preset_list.set_presets(updated)

    # --- Technicalities table ----------------------------------------

    def _populate_technicalities_table(
        self, technicalities: dict[str, Technicality]
    ):
        self.technicalities_table.setRowCount(0)
        for technicality in technicalities.values():
            row = self.technicalities_table.rowCount()
            self.technicalities_table.insertRow(row)
            for col, text in enumerate(
                (
                    technicality.key,
                    technicality.explanation,
                    technicality.trigger_handle,
                    technicality.trigger_policy.value,
                    (
                        f"{technicality.trigger_time:g}"
                        if technicality.trigger_policy.value
                        == "once"
                        else "—"
                    ),
                )
            ):
                item = QTableWidgetItem(text)
                item.setFlags(
                    item.flags()
                    & ~Qt.ItemFlag.ItemIsEditable
                )
                self.technicalities_table.setItem(
                    row, col, item
                )

    # --- Build result -------------------------------------------------

    def build_task(self) -> Task:
        preset = self._selected_preset
        if preset is None:
            raise RuntimeError(
                "build_task called with no preset selected"
            )
        mold = self.mold_picker.selected()
        return Task(
            participants=self._build_participants(),
            aspects=AspectVector.ones().to_json(),
            location=self.location_spin.value(),
            status=TaskStatus.PENDING.value,
            task_preset_key=preset.name,
            workstation_id=(
                self.workstation_spin.value()
                if self.workstation_check.isChecked()
                else None
            ),
            task_material=[],  # no collection UI yet; ints when added
            output_mold_id=(
                mold.id if mold is not None else None
            ),
            workload_total=self.total_workload_spin.value(),
            workload_done=0,
            starting_quality=self.starting_quality_spin.value(),
            quality_lost=0,
            notes=self.notes_edit.toPlainText().strip()
            or None,
        )

    def _build_participants(self) -> list[Participant]:
        participants = []
        for widget in self._participant_widgets:
            participants.append(
                Participant(
                    kind="player",
                    player_id=widget.participant_id,
                    npc_id=None,
                    tool_ids=list(
                        widget.equipped_tool_item_ids()
                    ),
                )
            )
        return participants

    @classmethod
    def get_task(
        cls,
        item_repository,
        participant_ids: list[int] | None = None,
        parent=None,
    ) -> Task | None:
        """Open the dialog; return an unpersisted Task or None on cancel."""
        dlg = cls(item_repository, participant_ids, parent)
        if dlg.exec():
            return dlg.build_task()
        return None
