from sqlalchemy.orm import (
    relationship,
    Mapped,
    mapped_column,
)
from sqlalchemy import (
    Boolean,
    Integer,
    String,
    JSON,
    ForeignKey,
    CheckConstraint,
    select,
    union,
)
from db.models.base import Base


class Site(Base):
    __tablename__ = "sites"
    id: Mapped[int] = mapped_column(
        Integer, primary_key=True
    )
    name: Mapped[str] = mapped_column(
        String, nullable=False
    )
    description: Mapped[str | None] = mapped_column(String)
    locality_id: Mapped[int | None] = mapped_column(
        ForeignKey("localities.id")
    )
    locality: Mapped["Locality | None"] = relationship(
        back_populates="sites",
    )
    # use_alter=True breaks the sites ↔ paths DDL cycle: paths.origin_site_id
    # and paths.destination_site_id reference sites, and sites.path_id
    # references paths. One ALTER on this side is enough to unblock it.
    path_id: Mapped[int | None] = mapped_column(
        ForeignKey(
            "paths.id",
            use_alter=True,
            name="fk_sites_path",
        )
    )
    path: Mapped["Path | None"] = relationship(
        back_populates="sites", foreign_keys=[path_id]
    )
    position_along_path: Mapped[int | None] = mapped_column(
        Integer
    )
    rain_shelter: Mapped[bool] = mapped_column(
        Boolean, nullable=False, default=False
    )
    sun_shelter: Mapped[bool] = mapped_column(
        Boolean, nullable=False, default=False
    )
    insulation: Mapped[bool] = mapped_column(
        Boolean, nullable=False, default=False
    )
    ventilated: Mapped[bool] = mapped_column(
        Boolean, nullable=False, default=True
    )


class Path(Base):
    __tablename__ = "paths"
    id: Mapped[int] = mapped_column(
        Integer, primary_key=True
    )

    # None for fork-spawned paths:
    # their position 0 is the fork point on the parent path, not a site.
    origin_site_id: Mapped[int | None] = mapped_column(
        ForeignKey("sites.id")
    )
    origin_site: Mapped["Site | None"] = relationship(
        foreign_keys=[origin_site_id]
    )
    destination_site_id: Mapped[int] = mapped_column(
        ForeignKey("sites.id"),
        nullable=False,
    )
    destination_site: Mapped["Site"] = relationship(
        foreign_keys=[destination_site_id]
    )

    length_m: Mapped[int] = mapped_column(
        Integer, nullable=False
    )
    description: Mapped[str | None] = mapped_column(String)
    data: Mapped[dict | None] = mapped_column(JSON)

    point_conditions: Mapped[list["PointCondition"]] = (
        relationship(
            back_populates="path",
            cascade="all, delete-orphan",
            order_by="PointCondition.position",
        )
    )
    segment_conditions: Mapped[list["SegmentCondition"]] = (
        relationship(
            back_populates="path",
            cascade="all, delete-orphan",
            order_by="SegmentCondition.start",
        )
    )
    sites: Mapped[list[Site]] = relationship(
        back_populates="path",
        foreign_keys=[Site.path_id],
        cascade="all, delete-orphan",
        order_by="Site.position_along_path",
    )

    forks: Mapped[list["Fork"]] = relationship(
        back_populates="parent_path",
        foreign_keys="Fork.parent_path_id",
        cascade="all, delete-orphan",
    )
    fork_origin: Mapped["Fork | None"] = relationship(
        back_populates="child_path",
        foreign_keys="Fork.child_path_id",
        uselist=False,
        cascade="all, delete-orphan",
    )

    @property
    def origin_locality(self) -> "Locality | None":
        return (
            self.origin_site.locality
            if self.origin_site
            else None
        )

    @property
    def destination_locality(self) -> "Locality | None":
        return (
            self.destination_site.locality
            if self.destination_site
            else None
        )

    def __repr__(self):
        if self.origin_site_id is not None:
            return (
                f"<Path site{self.origin_site_id}"
                f" -> site{self.destination_site_id}>"
            )
        return (
            f"<Path fork -> site{self.destination_site_id}>"
        )


class Fork(Base):
    """A point at `position_m` on `parent_path` where `child_path` begins.

    The child path's own position 0 is, by definition, the fork point, so
    only the parent-side position needs storing.

    Multiple forks may share the same (parent_path_id, position_m) -- that
    models a path splitting in two or more directions at once.
    """

    __tablename__ = "forks"
    __table_args__ = (
        CheckConstraint(
            "parent_path_id <> child_path_id",
            name="ck_fork_distinct_paths",
        ),
    )
    id: Mapped[int] = mapped_column(
        Integer, primary_key=True
    )
    parent_path_id: Mapped[int] = mapped_column(
        ForeignKey("paths.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    parent_path: Mapped["Path"] = relationship(
        back_populates="forks",
        foreign_keys=[parent_path_id],
    )

    position_m: Mapped[int] = mapped_column(
        Integer, nullable=False
    )
    child_path_id: Mapped[int] = mapped_column(
        ForeignKey("paths.id"),
        nullable=False,
        unique=True,
    )
    child_path: Mapped["Path"] = relationship(
        back_populates="fork_origin",
        foreign_keys=[child_path_id],
    )
    description: Mapped[str | None] = mapped_column(String)

    def __repr__(self) -> str:
        return (
            f"<Fork path={self.parent_path_id}@{self.position_m}m"
            f" -> path={self.child_path_id}>"
        )


# Derived link table for Locality.paths: every (locality_id, path_id)
# pair such that the path's origin site OR destination site lives in that
# locality. UNION (not UNION ALL) deduplicates, so a path with both
# endpoints in the same locality appears once.
_locality_path_links = union(
    select(
        Site.locality_id.label("locality_id"),
        Path.id.label("path_id"),
    )
    .select_from(Site)
    .join(Path, Path.origin_site_id == Site.id),
    select(
        Site.locality_id.label("locality_id"),
        Path.id.label("path_id"),
    )
    .select_from(Site)
    .join(Path, Path.destination_site_id == Site.id),
).subquery()


class Locality(Base):
    __tablename__ = "localities"
    id: Mapped[int] = mapped_column(
        Integer, primary_key=True
    )
    name: Mapped[str] = mapped_column(
        String, unique=True, nullable=False
    )
    description: Mapped[str | None] = mapped_column(String)
    data: Mapped[dict | None] = mapped_column(JSON)

    sites: Mapped[list[Site]] = relationship(
        back_populates="locality",
        foreign_keys=[Site.locality_id],
        cascade="all, delete-orphan",
    )

    def __repr__(self):
        return f"{self.name}"


class PointCondition(Base):
    __tablename__ = "point_conditions"
    id: Mapped[int] = mapped_column(
        Integer, primary_key=True
    )
    path_id: Mapped[int] = mapped_column(
        ForeignKey("paths.id", ondelete="CASCADE"),
        nullable=False,
    )
    position: Mapped[int] = mapped_column(
        Integer, nullable=False
    )
    kind: Mapped[str] = mapped_column(
        String, nullable=False
    )
    data: Mapped[dict | None] = mapped_column(JSON)
    description: Mapped[str | None] = mapped_column(
        String, nullable=True
    )
    path: Mapped[Path] = relationship(
        back_populates="point_conditions"
    )


class SegmentCondition(Base):
    __tablename__ = "segment_conditions"
    id: Mapped[int] = mapped_column(
        Integer, primary_key=True
    )
    path_id: Mapped[int] = mapped_column(
        ForeignKey("paths.id", ondelete="CASCADE"),
        nullable=False,
    )
    start: Mapped[int] = mapped_column(
        Integer, nullable=False
    )
    end: Mapped[int] = mapped_column(
        Integer, nullable=False
    )
    kind: Mapped[str] = mapped_column(
        String, nullable=False
    )
    data: Mapped[dict | None] = mapped_column(JSON)
    description: Mapped[str | None] = mapped_column(
        String, nullable=True
    )
    path: Mapped[Path] = relationship(
        back_populates="segment_conditions"
    )
