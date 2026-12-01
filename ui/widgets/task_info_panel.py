from PyQt6.QtWidgets import (
    QWidget,
    QVBoxLayout,
    QLabel,
    QTreeWidget,
    QTreeWidgetItem,
)
from sqlalchemy import select

from db.models.task import Task
from db.models.problem import ProblemFiring
from db.repository.item import ItemRepository


class TaskInfoPanel(QWidget):
    """Read-only panel that renders details for a single Task."""

    def __init__(
        self, item_repo: ItemRepository, parent=None
    ):
        super().__init__(parent)
        self.item_repo = item_repo

        self.title = QLabel("<i>No task selected</i>")
        self.title.setWordWrap(True)

        self.tree = QTreeWidget()
        self.tree.setHeaderLabels(["Field", "Value"])
        self.tree.setColumnWidth(0, 170)
        self.tree.setAlternatingRowColors(True)
        self.tree.setUniformRowHeights(True)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.addWidget(self.title)
        layout.addWidget(self.tree)

    # --- Public API -------------------------------------------------------

    def set_task(self, task: Task | None):
        self.tree.clear()
        if task is None:
            self.title.setText("<i>No task selected</i>")
            return
        self.title.setText(
            f"<b>Task {task.id}</b> — {task.task_preset_key}"
        )
        self._build_overview(task)
        self._build_participants(task)
        self._build_aspects(task)
        self._build_problem_firings(task)

    # --- Builders ---------------------------------------------------------

    def _build_overview(self, task: Task):
        sec = self._section("Overview")
        self._kv(sec, "ID", task.id)
        self._kv(sec, "Status", task.status)
        self._kv(sec, "Preset", task.task_preset_key)
        self._kv(sec, "Location", task.location)

        if task.workstation_id is not None:
            self._kv(
                sec, "Workstation", task.workstation_id
            )
        if task.output_mold_id is not None:
            self._kv(
                sec, "Output mold", task.output_mold_id
            )

        total = task.workload_total
        done = task.workload_done
        if total:
            pct = 100.0 * done / total
            self._kv(
                sec,
                "Workload",
                f"{done}/{total} ({pct:.1f}%)",
            )
        else:
            self._kv(sec, "Workload", f"{done}/{total}")

        self._kv(
            sec,
            "Quality",
            f"{task.starting_quality} (−{task.quality_lost})",
        )

        materials = task.task_material or []
        if materials:
            mat = QTreeWidgetItem(
                sec, [f"Materials ({len(materials)})", ""]
            )
            for m in materials:
                QTreeWidgetItem(mat, [str(m), ""])

        if task.notes:
            self._kv(sec, "Notes", task.notes)

    def _build_participants(self, task: Task):
        participants = task.participants or []
        sec = self._section(
            f"Participants ({len(participants)})"
        )
        if not participants:
            QTreeWidgetItem(sec, ["(none)", ""])
            return

        for p in participants:
            if p.kind == "player":
                label = f"Player {p.player_id}"
            elif p.kind == "npc":
                label = f"NPC {p.npc_id}"
            else:
                label = f"Participant {p.id}"
            p_node = QTreeWidgetItem(sec, [label, p.kind])

            tool_ids = p.tool_ids or []
            tools_node = QTreeWidgetItem(
                p_node, [f"Tools ({len(tool_ids)})", ""]
            )
            if not tool_ids:
                QTreeWidgetItem(tools_node, ["(none)", ""])
                continue
            for tid in tool_ids:
                item = self.item_repo.get_item_by_id(tid)
                if item is None:
                    QTreeWidgetItem(
                        tools_node,
                        [f"(missing id={tid})", ""],
                    )
                else:
                    self._build_tool(tools_node, item)

    def _build_tool(self, parent: QTreeWidgetItem, item):
        node = QTreeWidgetItem(
            parent, [f"{item.name} (id={item.id})", ""]
        )
        params = item.param_list or []
        if not params:
            QTreeWidgetItem(node, ["params", "(none)"])
            return
        for param in params:
            QTreeWidgetItem(
                node, [param.name, str(param.value)]
            )

    def _build_aspects(self, task: Task):
        aspects = task.aspects or {}
        sec = self._section(f"Aspects ({len(aspects)})")
        if not aspects:
            QTreeWidgetItem(sec, ["(none)", ""])
            return
        for k, v in aspects.items():
            self._kv(sec, str(k), v)

    def _build_problem_firings(self, task: Task):
        firings = self._load_problem_firings(task)
        sec = self._section(
            f"Problem Firings ({len(firings)})"
        )
        if not firings:
            QTreeWidgetItem(sec, ["(none)", ""])
            return
        for f in firings:
            label = f"{f.problem_kind}:{f.problem_key}"
            node = QTreeWidgetItem(sec, [label, f.status])
            self._kv(node, "Participant", f.participant_id)
            self._kv(node, "Tick", f.time_tick)
            if f.notes:
                self._kv(node, "Notes", f.notes)
            if f.context_snapshot:
                ctx = QTreeWidgetItem(
                    node,
                    [
                        f"Context ({len(f.context_snapshot)})",
                        "",
                    ],
                )
                for k, v in f.context_snapshot.items():
                    self._kv(ctx, str(k), v)

    # --- Data loading -----------------------------------------------------

    def _load_problem_firings(
        self, task: Task
    ) -> list[ProblemFiring]:
        # ProblemFiring has no back-relationship on Task, so we query.
        stmt = select(ProblemFiring).where(
            ProblemFiring.task_id == task.id
        )
        return list(
            self.item_repo.session.scalars(stmt).all()
        )

    # --- Helpers ----------------------------------------------------------

    def _section(self, label: str) -> QTreeWidgetItem:
        item = QTreeWidgetItem([label, ""])
        item.setFirstColumnSpanned(True)
        f = item.font(0)
        f.setBold(True)
        item.setFont(0, f)
        self.tree.addTopLevelItem(item)
        item.setExpanded(True)
        return item

    def _kv(self, parent: QTreeWidgetItem, key: str, value):
        QTreeWidgetItem(parent, [key, str(value)])
