from sqlalchemy.orm import (
    Mapped,
    mapped_column,
    relationship,
)
from sqlalchemy import (
    Integer,
    String,
    JSON,
    ForeignKey,
    CheckConstraint,
)
from sqlalchemy.ext.mutable import MutableList, MutableDict
from db.models.base import Base
from db.models.player_record import PlayerRecord
from db.models.npc import NPC


class Participant(Base):
    __tablename__ = "participants"

    id: Mapped[int] = mapped_column(primary_key=True)
    kind: Mapped[str] = mapped_column(
        String(20)
    )  # "player" or "npc"
    player_id: Mapped[int | None] = mapped_column(
        ForeignKey("players.id", ondelete="CASCADE"),
        nullable=True,
    )
    npc_id: Mapped[int | None] = mapped_column(
        ForeignKey("NPCs.id", ondelete="CASCADE"),
        nullable=True,
    )
    task_id: Mapped[int | None] = mapped_column(
        ForeignKey("tasks.id", ondelete="CASCADE"),
        nullable=True,
    )
    tool_ids: Mapped[list[int]] = mapped_column(
        MutableList.as_mutable(JSON),
        default=list,
        nullable=False,
    )

    __table_args__ = (
        CheckConstraint(
            "(player_id IS NOT NULL AND npc_id IS NULL) OR "
            "(player_id IS NULL AND npc_id IS NOT NULL)",
            name="ck_participant_exactly_one_actor",
        ),
        CheckConstraint(
            "(kind = 'player' AND player_id IS NOT NULL) OR "
            "(kind = 'npc' AND npc_id IS NOT NULL)",
            name="ck_participant_kind_matches_actor",
        ),
    )

    task: Mapped["Task | None"] = relationship(
        back_populates="participants"
    )
    player: Mapped["PlayerRecord | None"] = relationship()
    npc: Mapped["NPC | None"] = relationship()

    @property
    def actor(self) -> PlayerRecord | NPC:
        if self.player is not None:
            return self.player
        if self.npc is not None:
            return self.npc
        raise ValueError(
            "Participant has neither player nor npc attached"
        )


class Task(Base):
    __tablename__ = "tasks"

    id: Mapped[int] = mapped_column(
        Integer, primary_key=True
    )
    participants: Mapped[list["Participant"]] = (
        relationship(back_populates="task")
    )
    aspects: Mapped[dict] = mapped_column(
        MutableDict.as_mutable(JSON),
        default=dict,
        nullable=False,
    )
    location: Mapped[int] = mapped_column(
        ForeignKey("sites.id"), nullable=False
    )
    status: Mapped[str] = mapped_column(
        String, nullable=False
    )
    task_preset_key: Mapped[str] = mapped_column(
        String, nullable=False
    )
    workstation_id: Mapped[int | None] = mapped_column(
        Integer
    )
    task_material: Mapped[list] = mapped_column(
        MutableList.as_mutable(JSON), default=list
    )
    output_mold_id: Mapped[int | None] = mapped_column(
        ForeignKey("molds.id")
    )
    workload_total: Mapped[int] = mapped_column(
        Integer, nullable=False
    )
    workload_done: Mapped[int] = mapped_column(
        Integer, nullable=False
    )
    starting_quality: Mapped[int] = mapped_column(
        Integer, nullable=False
    )
    quality_lost: Mapped[int] = mapped_column(
        Integer, nullable=False
    )
    notes: Mapped[str | None] = mapped_column(String)
