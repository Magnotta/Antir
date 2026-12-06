from typing import TYPE_CHECKING
from sqlalchemy.orm import (
    relationship,
    Mapped,
    mapped_column,
)
from sqlalchemy import (
    Integer,
    String,
    ForeignKey,
    Text,
    UniqueConstraint,
)
from db.models.base import Base
from db.models.item import Item

if TYPE_CHECKING:
    from db.models.item import Item


class BodyNode(Base):
    __tablename__ = "body_nodes"
    id: Mapped[int] = mapped_column(
        Integer, primary_key=True
    )
    broken_bone: Mapped[int] = mapped_column(
        Integer,
        nullable=False,
        default=0,
    )
    torn_ligament: Mapped[int] = mapped_column(
        Integer,
        nullable=False,
        default=0,
    )
    muscle_strain: Mapped[int] = mapped_column(
        Integer,
        nullable=False,
        default=0,
    )
    dislocated_joint: Mapped[int] = mapped_column(
        Integer,
        nullable=False,
        default=0,
    )
    severed: Mapped[int] = mapped_column(
        Integer,
        nullable=False,
        default=0,
    )
    venomous_bite: Mapped[int] = mapped_column(
        Integer,
        nullable=False,
        default=0,
    )
    insect_bite: Mapped[int] = mapped_column(
        Integer,
        nullable=False,
        default=0,
    )
    poison_sting: Mapped[int] = mapped_column(
        Integer,
        nullable=False,
        default=0,
    )
    swollen_joint: Mapped[int] = mapped_column(
        Integer,
        nullable=False,
        default=0,
    )
    sunburn: Mapped[int] = mapped_column(
        Integer,
        nullable=False,
        default=0,
    )
    dermatitis: Mapped[int] = mapped_column(
        Integer,
        nullable=False,
        default=0,
    )
    sliced: Mapped[int] = mapped_column(
        Integer,
        nullable=False,
        default=0,
    )
    pierced: Mapped[int] = mapped_column(
        Integer,
        nullable=False,
        default=0,
    )
    bludgeoned: Mapped[int] = mapped_column(
        Integer,
        nullable=False,
        default=0,
    )
    notes: Mapped[str] = mapped_column(
        Text, nullable=False, default=""
    )
    owner_id: Mapped[int] = mapped_column(
        Integer, nullable=False
    )
    name: Mapped[str] = mapped_column(
        String, nullable=False
    )
    parent_id: Mapped[int | None] = mapped_column(
        Integer, ForeignKey("body_nodes.id"), nullable=True
    )
    parent: Mapped["BodyNode | None"] = relationship(
        remote_side=[id], back_populates="children"
    )
    children: Mapped[list["BodyNode"]] = relationship(
        back_populates="parent"
    )
    occupancies: Mapped[list["ItemSlotOccupancy"]] = (
        relationship(
            back_populates="body_node",
            cascade="all, delete-orphan",
        )
    )


class ItemSlotOccupancy(Base):
    __tablename__ = "item_slot_occupancy"
    __table_args__ = (
        UniqueConstraint(
            "body_node_id",
            "slot_type",
            "slot_index",
            name="uix_slot_occupied_once",
        ),
    )

    id: Mapped[int] = mapped_column(
        Integer, primary_key=True
    )
    item_id: Mapped[int] = mapped_column(
        ForeignKey("items.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    body_node_id: Mapped[int] = mapped_column(
        ForeignKey("body_nodes.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    slot_type: Mapped[str] = mapped_column(
        String, nullable=False
    )
    slot_index: Mapped[int] = mapped_column(
        Integer, nullable=False, default=0
    )

    item: Mapped["Item"] = relationship(
        back_populates="slot_occupancies"
    )
    body_node: Mapped["BodyNode"] = relationship(
        back_populates="occupancies"
    )
