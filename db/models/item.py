from sqlalchemy.orm import (
    relationship,
    Mapped,
    mapped_column,
)
from sqlalchemy import (
    Integer,
    String,
    Boolean,
    JSON,
    ForeignKey,
    UniqueConstraint,
    CheckConstraint,
)
from db.models.base import Base
from db.models.location import Site
from systems.item_service.classes import LocationKind
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from db.models.player_body import ItemSlotOccupancy


class ItemParam(Base):
    __tablename__ = "item_params"
    __table_args__ = (UniqueConstraint("item_id", "name"),)
    id: Mapped[int] = mapped_column(
        Integer, primary_key=True
    )
    item_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("items.id"), nullable=False
    )
    name: Mapped[str] = mapped_column(
        String, nullable=False
    )
    value: Mapped[int] = mapped_column(
        Integer, nullable=False
    )
    item: Mapped["Item"] = relationship(
        back_populates="param_list"
    )


class Item(Base):
    __tablename__ = "items"
    __table_args__ = (
        CheckConstraint(
            "(location_kind = 'site' AND site_id IS NOT NULL AND container_item_id IS NULL) OR "
            "(location_kind = 'container' AND container_item_id IS NOT NULL AND site_id IS NULL) OR "
            "(location_kind IN ('equipped', 'void') AND site_id IS NULL AND container_item_id IS NULL)",
            name="ck_item_single_location",
        ),
    )
    id: Mapped[int] = mapped_column(
        Integer, primary_key=True
    )
    name: Mapped[str] = mapped_column(
        String, nullable=False
    )
    original_mold_id: Mapped[int] = mapped_column(
        ForeignKey("molds.id"),
        nullable=False,
    )
    owner_id: Mapped[int] = mapped_column(
        Integer, nullable=False
    )
    description: Mapped[str | None] = mapped_column(
        String, nullable=True
    )
    location_kind: Mapped[str] = mapped_column(
        String,
        nullable=False,
        default=LocationKind.VOID.value,
    )
    site_id: Mapped[int | None] = mapped_column(
        ForeignKey("sites.id"), nullable=True, index=True
    )
    container_item_id: Mapped[int | None] = mapped_column(
        Integer,
        ForeignKey("items.id"),
        nullable=True,
        index=True,
    )
    destroyed: Mapped[bool] = mapped_column(
        Boolean, nullable=False, default=False
    )
    notes: Mapped[str] = mapped_column(String)
    site: Mapped["Site | None"] = relationship()
    container_item: Mapped["Item | None"] = relationship(
        back_populates="contained_items", remote_side=[id]
    )
    param_list: Mapped[list[ItemParam]] = relationship(
        cascade="all, delete-orphan",
        back_populates="item",
    )
    contained_items: Mapped[list["Item"]] = relationship(
        back_populates="container_item"
    )
    mold: Mapped["Mold"] = relationship()
    slot_occupancies: Mapped[list["ItemSlotOccupancy"]] = (
        relationship(
            back_populates="item",
            cascade="all, delete-orphan",
        )
    )

    def __repr__(self):
        return (
            f"<Item id={self.id} mold={self.original_mold_id} "
            f"owner={self.owner_id} "
            f"container={self.container_item}>"
        )

    def get_param(
        self,
        name: "str",
        default: int | None = None,
    ) -> int | None:
        for param in self.param_list:
            if param.name == name:
                return param.value
        return default

    def _set_param(self, name: "str", value: int) -> None:
        for param in self.param_list:
            if param.name == name:
                param.value = value
                return
        self.param_list.append(
            ItemParam(name=name, value=value)
        )

    @property
    def is_incomplete(self) -> bool:
        """True when this item is missing one or more params
        required by its original mold's specs — e.g. specs
        added after this item was spawned."""
        if self.mold is None:
            return False
        required = {s.param for s in self.mold.param_specs}
        present = {p.name for p in self.param_list}
        return not required.issubset(present)


class ParamSpec(Base):
    __tablename__ = "mold_param_specs"
    id: Mapped[int] = mapped_column(
        Integer, primary_key=True
    )
    mold_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("molds.id"), nullable=False
    )
    param: Mapped[str] = mapped_column(
        String, nullable=False
    )
    base: Mapped[int] = mapped_column(
        Integer, nullable=False
    )
    variance: Mapped[int] = mapped_column(
        Integer, default=0
    )
    cap: Mapped[int] = mapped_column(Integer, default=0)
    mold: Mapped["Mold"] = relationship(
        back_populates="param_specs"
    )
    __table_args__ = (UniqueConstraint("mold_id", "param"),)


class Mold(Base):
    __tablename__ = "molds"
    id: Mapped[int] = mapped_column(
        Integer, primary_key=True
    )
    name: Mapped[str] = mapped_column(String, unique=True)
    tags: Mapped[str] = mapped_column(
        String, nullable=False
    )
    description: Mapped[str | None] = mapped_column(String)
    occupied_slots: Mapped[dict | None] = mapped_column(
        JSON
    )
    tool_name: Mapped[str | None] = mapped_column(String)
    param_specs: Mapped[list[ParamSpec]] = relationship()

    @property
    def is_container(self) -> bool:
        return "co" in self.tags.split(",")
