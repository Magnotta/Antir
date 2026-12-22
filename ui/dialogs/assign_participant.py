"""
AssignParticipantDialog: builds a Participant for a Task.

Selects kind (player/NPC), the actor (by player_id for now), and the tools
that actor will use on this task. Tools are restricted to items the actor
owns whose original mold is a tool (Mold.tool_name IS NOT NULL).

Returns a Participant — callers append it to `task.participants`.
"""

from PyQt6.QtWidgets import (
    QDialog,
    QVBoxLayout,
    QHBoxLayout,
    QLabel,
    QRadioButton,
    QButtonGroup,
    QListWidget,
    QPushButton,
    QDialogButtonBox,
    QMessageBox,
    QSpinBox,
    QWidget,
    QGroupBox,
)

from db.models.task import Participant, Task
from db.repository.task import TaskRepository
from db.repository.item import ItemRepository
from ui.widgets.searchable_record_picker import (
    SearchableRecordPicker,
)


class AssignParticipantDialog(QDialog):
    def __init__(
        self,
        task_repo: TaskRepository,
        item_repo: ItemRepository,
        task: Task,
        player_fetch_fn=None,
        parent=None,
    ):
        """
        item_repository: for tool search (must have get_owned_tools).
        player_fetch_fn: optional callable(search: str|None) -> list[player]
            for a player picker. If None, a QSpinBox for raw player_id is
            used instead.
        """
        super().__init__(parent)
        self.setWindowTitle("Assign Participant")
        self.task_repo = task_repo
        self.item_repo = item_repo
        self.task = task
        self._player_fetch_fn = player_fetch_fn
        self._current_owner_id: int | None = None
        self._selected_tools: list = []  # list[Item]

        layout = QVBoxLayout(self)

        # --- Kind ------------------------------------------------------
        kind_group = QGroupBox("Participant kind")
        kind_layout = QHBoxLayout(kind_group)
        self.player_radio = QRadioButton("Player")
        self.npc_radio = QRadioButton("NPC")
        self.player_radio.setChecked(True)
        self.kind_group = QButtonGroup(self)
        self.kind_group.addButton(self.player_radio)
        self.kind_group.addButton(self.npc_radio)
        kind_layout.addWidget(self.player_radio)
        kind_layout.addWidget(self.npc_radio)
        self.kind_group.buttonToggled.connect(
            lambda *_: self._on_kind_changed()
        )
        layout.addWidget(kind_group)

        # --- Player selector (picker or spinbox) ----------------------
        self.player_section = QWidget()
        ps_layout = QVBoxLayout(self.player_section)
        ps_layout.setContentsMargins(0, 0, 0, 0)
        if self._player_fetch_fn is not None:
            self.player_picker = SearchableRecordPicker(
                fetch_fn=self._player_fetch_fn,
                label_fn=lambda p: f"{getattr(p, 'name', '')} (#{p.id})",
                placeholder="Search players...",
            )
            self.player_picker.record_selected.connect(
                self._on_player_selected
            )
            ps_layout.addWidget(QLabel("Player"))
            ps_layout.addWidget(self.player_picker)
        else:
            self.player_picker = None
            ps_layout.addWidget(QLabel("Player ID"))
            self.player_id_spin = QSpinBox()
            self.player_id_spin.setRange(0, 1_000_000)
            self.player_id_spin.valueChanged.connect(
                lambda v: self._set_owner(
                    v if v > 0 else None
                )
            )
            ps_layout.addWidget(self.player_id_spin)
        layout.addWidget(self.player_section)

        # --- NPC placeholder ------------------------------------------
        self.npc_section = QWidget()
        ns_layout = QVBoxLayout(self.npc_section)
        ns_layout.addWidget(
            QLabel(
                "<i>NPC assignment is not implemented yet.</i>"
            )
        )
        self.npc_section.setVisible(False)
        layout.addWidget(self.npc_section)

        # --- Tools -----------------------------------------------------
        tools_group = QGroupBox("Tools")
        t_layout = QVBoxLayout(tools_group)

        self.tool_picker = SearchableRecordPicker(
            fetch_fn=self._fetch_tools,
            label_fn=lambda i: f"{i.name} (#{i.id})",
            placeholder="Search owned tool items...",
        )
        t_layout.addWidget(QLabel("Available tools"))
        t_layout.addWidget(self.tool_picker)

        add_btn = QPushButton("Add selected tool")
        add_btn.clicked.connect(self._add_tool)
        t_layout.addWidget(add_btn)

        t_layout.addWidget(QLabel("Assigned tools"))
        self.tools_list = QListWidget()
        t_layout.addWidget(self.tools_list)

        remove_btn = QPushButton("Remove selected tool")
        remove_btn.clicked.connect(self._remove_tool)
        t_layout.addWidget(remove_btn)

        self.tools_group = tools_group
        self.tools_group.setEnabled(
            False
        )  # gated on actor being set
        layout.addWidget(tools_group)

        # --- OK / Cancel ----------------------------------------------
        buttons = QDialogButtonBox(
            QDialogButtonBox.StandardButton.Ok
            | QDialogButtonBox.StandardButton.Cancel
        )
        buttons.accepted.connect(self._on_accept)
        buttons.rejected.connect(self.reject)
        layout.addWidget(buttons)

    # --- Kind / actor changes -----------------------------------------

    def _on_kind_changed(self):
        is_player = self.player_radio.isChecked()
        self.player_section.setVisible(is_player)
        self.npc_section.setVisible(not is_player)
        # Identity changed: old tools no longer valid for anyone.
        self._set_owner(None)

    def _on_player_selected(self, player):
        self._set_owner(player.id)

    def _set_owner(self, owner_id: int | None):
        if owner_id == self._current_owner_id:
            return
        self._current_owner_id = owner_id
        self._selected_tools.clear()
        self._refresh_tools_list()
        self.tool_picker.refresh()
        self.tools_group.setEnabled(
            owner_id is not None
            and self.player_radio.isChecked()
        )

    def _player_already_assigned(
        self, player_id: int
    ) -> bool:
        """True if any existing participant on this task is this player."""
        for existing in self.task.participants or []:
            if (
                existing.kind == "player"
                and existing.player_id == player_id
            ):
                return True
        return False

    # --- Tool search / list -------------------------------------------

    def _fetch_tools(self, search):
        if self._current_owner_id is None:
            return []
        return self.item_repo.get_owned_tools(
            self._current_owner_id, search=search
        )

    def _add_tool(self):
        item = self.tool_picker.selected()
        if item is None:
            return
        # Defensive: SearchableRecordPicker can hold a stale _selected after
        # refresh() (it blocks signals around clear()), so re-validate.
        if item.owner_id != self._current_owner_id:
            return
        if item.mold is None or item.mold.tool_name is None:
            return
        if any(
            t.id == item.id for t in self._selected_tools
        ):
            return
        self._selected_tools.append(item)
        self._refresh_tools_list()

    def _remove_tool(self):
        row = self.tools_list.currentRow()
        if row < 0:
            return
        del self._selected_tools[row]
        self._refresh_tools_list()

    def _refresh_tools_list(self):
        self.tools_list.clear()
        for item in self._selected_tools:
            self.tools_list.addItem(
                f"{item.name} (#{item.id})"
            )

    # --- Result -------------------------------------------------------

    def _on_accept(self):
        if not self.player_radio.isChecked():
            QMessageBox.warning(
                self,
                "Not implemented",
                "NPC assignment is not yet supported.",
            )
            return
        if self._current_owner_id is None:
            QMessageBox.warning(
                self,
                "No player",
                "Select a player to assign.",
            )
            return
        if self._player_already_assigned(
            self._current_owner_id
        ):
            QMessageBox.warning(
                self,
                "Participant already assigned",
                f"Player #{self._current_owner_id} is already "
                "assigned to this task.",
            )
            return
        self.accept()

    def build_participant(self) -> Participant:
        return Participant(
            kind="player",
            player_id=self._current_owner_id,
            npc_id=None,
            tool_ids=[
                item.id for item in self._selected_tools
            ],
        )

    def apply(self) -> Participant:
        """Persist the participant on the task. Call inside a transaction."""
        participant = self.build_participant()
        self.task.participants.append(participant)
        return participant
