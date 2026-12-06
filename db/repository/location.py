from sqlalchemy.orm import Session
import pprint
from core.world import LOCALITIES, SITES, PATHS, FORKS
from db.models.location import (
    Locality,
    Path,
    Site,
    Fork,
    PointCondition,
    SegmentCondition,
)


class LocationRepository:
    def __init__(self, session: Session):
        self.session = session

    # ------------------------------------------------------------------
    # Localities
    # ------------------------------------------------------------------

    def add_locality(
        self, name: str, description=None, data=None
    ) -> Locality:
        locality = Locality(
            name=name, description=description, data=data
        )
        self.session.add(locality)
        return locality

    def get_locality_by_id(
        self, locality_id: int
    ) -> Locality | None:
        return self.session.get(Locality, locality_id)

    def get_locality_by_name(
        self, name: str
    ) -> Locality | None:
        return (
            self.session.query(Locality)
            .filter_by(name=name)
            .one_or_none()
        )

    def get_all_localities(self) -> list[Locality]:
        return (
            self.session.query(Locality)
            .order_by(Locality.id)
            .all()
        )

    def update_locality(
        self, locality_id: int, **kwargs
    ) -> Locality | None:
        locality = self.session.get(Locality, locality_id)
        if not locality:
            return None
        for key, value in kwargs.items():
            setattr(locality, key, value)
        return locality

    def delete_locality(self, locality_id: int) -> None:
        locality = self.session.get(Locality, locality_id)
        if locality:
            self.session.delete(locality)

    # ------------------------------------------------------------------
    # Sites
    # ------------------------------------------------------------------

    def add_site(
        self,
        *,
        name: str,
        description=None,
        locality: Locality | None = None,
        path: Path | None = None,
        position_along_path: int | None = None,
        rain_shelter: bool = False,
        sun_shelter: bool = False,
        insulation: bool = False,
        ventilated: bool = True,
    ) -> Site:
        if (locality is None) == (path is None):
            raise ValueError(
                "add_site needs exactly one of locality or path"
            )
        site = Site(
            name=name,
            description=description,
            locality=locality,
            path=path,
            position_along_path=position_along_path,
            rain_shelter=rain_shelter,
            sun_shelter=sun_shelter,
            insulation=insulation,
            ventilated=ventilated,
        )
        self.session.add(site)
        return site

    def get_site_by_id(self, site_id: int) -> Site | None:
        return self.session.get(Site, site_id)

    def get_all_sites(self) -> list[Site]:
        return (
            self.session.query(Site).order_by(Site.id).all()
        )

    def get_all_sites_in_locality(
        self, locality_id: int
    ) -> list[Site]:
        return (
            self.session.query(Site)
            .filter(Site.locality_id == locality_id)
            .order_by(Site.id)
            .all()
        )

    def update_site(
        self, site_id: int, **kwargs
    ) -> Site | None:
        site = self.session.get(Site, site_id)
        if not site:
            return None
        for key, value in kwargs.items():
            setattr(site, key, value)
        return site

    def delete_site(self, site_id: int) -> None:
        site = self.session.get(Site, site_id)
        if site is None:
            return
        self.session.delete(site)

    # ------------------------------------------------------------------
    # Paths
    # ------------------------------------------------------------------

    def add_path(
        self,
        *,
        origin_site: Site | None,
        destination_site: Site,
        length_m: int,
        description: str | None = None,
        data: dict | None = None,
    ) -> Path:
        """Create a path. Pass origin_site=None only for fork-spawned
        paths -- the caller must then create a Fork pointing at this
        path in the same transaction. There's no CHECK for that
        (cross-table invariant), so it's the caller's job.
        """
        path = Path(
            origin_site=origin_site,
            destination_site=destination_site,
            length_m=length_m,
            description=description,
            data=data,
        )
        self.session.add(path)
        return path

    def get_path_by_id(self, path_id: int) -> Path:
        return self.session.get(Path, path_id)

    def get_all_paths(self) -> list[Path]:
        return (
            self.session.query(Path).order_by(Path.id).all()
        )

    def get_paths_from(
        self, locality: Locality
    ) -> list[Path]:
        """Paths whose origin site is in this locality -- i.e. paths
        leaving the locality. For ALL paths touching the locality
        (incoming and outgoing), use `locality.paths`, which is the
        derived relationship declared on the model."""
        return (
            self.session.query(Path)
            .join(Site, Path.origin_site_id == Site.id)
            .filter(Site.locality_id == locality.id)
            .order_by(Path.id)
            .all()
        )

    def update_path(
        self, path_id: int, **kwargs
    ) -> Path | None:
        path = self.session.get(Path, path_id)
        if not path:
            return None
        for key, value in kwargs.items():
            setattr(path, key, value)
        return path

    def delete_path(self, path_id: int) -> None:
        """Deleting a path cascades to (a) the forks where it's the
        parent and (b) the fork where it's the child. It does NOT
        cascade to the spawned child path when the fork is deleted
        from the other direction -- see delete_fork."""
        path = self.session.get(Path, path_id)
        if path is None:
            return
        self.session.delete(path)

    def get_all_paths_touching_locality(
        self, locality_id: int
    ) -> list[Path]:
        """Every path whose origin OR destination site lives in the
        given locality. Mirrors the derived `Locality.paths`
        relationship, but always issues a fresh query so it reflects
        uncommitted/just-committed changes in the current session.
        """
        origin_ids = (
            self.session.query(Path.id)
            .join(Site, Path.origin_site_id == Site.id)
            .filter(Site.locality_id == locality_id)
        )
        dest_ids = (
            self.session.query(Path.id)
            .join(Site, Path.destination_site_id == Site.id)
            .filter(Site.locality_id == locality_id)
        )
        path_ids = {
            row[0] for row in origin_ids.union(dest_ids)
        }
        if not path_ids:
            return []
        return (
            self.session.query(Path)
            .filter(Path.id.in_(path_ids))
            .order_by(Path.id)
            .all()
        )

    # ------------------------------------------------------------------
    # Forks
    # ------------------------------------------------------------------

    def add_fork(
        self,
        *,
        parent_path: Path,
        position_m: int,
        child_destination_site: Site,
        child_length_m: int,
        description: str | None = None,
    ) -> Fork:
        """Create a Fork at `position_m` on `parent_path`, together with
        the child Path it spawns. The child path has no origin site --
        its position 0 IS the fork point. Returns the Fork; use
        `fork.child_path` to reach the new Path. Set description/data on
        the child path with `update_path` afterwards if you need to.
        """
        child_path = Path(
            origin_site=None,
            destination_site=child_destination_site,
            length_m=child_length_m,
        )
        fork = Fork(
            parent_path=parent_path,
            position_m=position_m,
            child_path=child_path,
            description=description,
        )
        self.session.add(fork)
        return fork

    def get_fork_by_id(self, fork_id: int) -> Fork | None:
        return self.session.get(Fork, fork_id)

    def get_forks_on_path(self, path_id: int) -> list[Fork]:
        return (
            self.session.query(Fork)
            .filter(Fork.parent_path_id == path_id)
            .order_by(Fork.position_m, Fork.id)
            .all()
        )

    def get_all_forks(self) -> list[Fork]:
        return (
            self.session.query(Fork).order_by(Fork.id).all()
        )

    def update_fork(
        self, fork_id: int, **kwargs
    ) -> Fork | None:
        fork = self.session.get(Fork, fork_id)
        if not fork:
            return None
        for key, value in kwargs.items():
            setattr(fork, key, value)
        return fork

    def delete_fork(self, fork: Fork) -> None:
        """Delete the fork only. The child path it spawned survives as
        an orphan (no origin, no fork) unless the caller also deletes
        it. If you want 'delete the whole branch', delete the child
        path instead -- that cascades back to the fork via
        Path.fork_origin."""
        self.session.delete(fork)

    # ------------------------------------------------------------------
    # Conditions
    # ------------------------------------------------------------------

    def get_point_condition_by_id(
        self, condition_id: int
    ) -> PointCondition | None:
        return self.session.get(
            PointCondition, condition_id
        )

    def get_point_conditions_on_path(
        self, path_id: int
    ) -> list[PointCondition]:
        return (
            self.session.query(PointCondition)
            .filter(PointCondition.path_id == path_id)
            .order_by(
                PointCondition.position, PointCondition.id
            )
            .all()
        )

    def get_segment_condition_by_id(
        self, condition_id: int
    ) -> SegmentCondition | None:
        return self.session.get(
            SegmentCondition, condition_id
        )

    def get_segment_conditions_on_path(
        self, path_id: int
    ) -> list[SegmentCondition]:
        return (
            self.session.query(SegmentCondition)
            .filter(SegmentCondition.path_id == path_id)
            .order_by(
                SegmentCondition.start, SegmentCondition.id
            )
            .all()
        )

    def get_terrain_conditions_of_paths(
        self, path_ids: list[int]
    ) -> dict[int, list[SegmentCondition]]:
        """Map path_id -> its SegmentConditions with kind == 'terrain'.

        Used to validate terrain coverage. Returned dict omits paths
        with no terrain conditions entirely (callers should treat a
        missing key as an empty list)."""
        if not path_ids:
            return {}
        conds = (
            self.session.query(SegmentCondition)
            .filter(SegmentCondition.path_id.in_(path_ids))
            .filter(SegmentCondition.kind == "terrain")
            .all()
        )
        result: dict[int, list[SegmentCondition]] = {}
        for c in conds:
            result.setdefault(c.path_id, []).append(c)
        return result

    def add_point_condition(
        self,
        *,
        path_id: int,
        position: int,
        kind: str,
        data: dict | None = None,
        description: str | None = None,
    ) -> PointCondition:
        path = self.session.get(Path, path_id)
        if path is None:
            raise ValueError(f"No path with id {path_id}")
        cond = PointCondition(
            path=path,
            position=position,
            kind=kind,
            data=data,
            description=description,
        )
        self.session.add(cond)
        return cond

    def add_segment_condition(
        self,
        *,
        path_id: int,
        start: int,
        end: int,
        kind: str,
        data: dict | None = None,
        description: str | None = None,
    ) -> SegmentCondition:
        path = self.session.get(Path, path_id)
        if path is None:
            raise ValueError(f"No path with id {path_id}")
        cond = SegmentCondition(
            path=path,
            start=start,
            end=end,
            kind=kind,
            data=data,
            description=description,
        )
        self.session.add(cond)
        return cond

    def update_condition(
        self,
        condition: PointCondition | SegmentCondition,
        **kwargs,
    ) -> PointCondition | SegmentCondition:
        for key, value in kwargs.items():
            setattr(condition, key, value)
        return condition

    def delete_point_condition(
        self, condition: PointCondition
    ) -> None:
        self.session.delete(condition)

    def delete_segment_condition(
        self, condition: SegmentCondition
    ) -> None:
        self.session.delete(condition)

    # ------------------------------------------------------------------
    # Export / import
    # ------------------------------------------------------------------

    def export_world_to_file(self) -> None:
        text = self._to_python_text()
        with open(
            "./core/world.py", "w", encoding="utf-8"
        ) as f:
            f.write(text)

    def _export_data(self) -> dict:
        localities = []
        sites = []
        paths = []
        forks = []

        for loc in self.get_all_localities():
            localities.append(
                {
                    "id": loc.id,
                    "name": loc.name,
                    "description": loc.description,
                    "data": loc.data,
                }
            )

        for site in self.get_all_sites():
            sites.append(
                {
                    "id": site.id,
                    "name": site.name,
                    "description": site.description,
                    "locality_id": site.locality_id,
                    "path_id": site.path_id,
                    "position_along_path": site.position_along_path,
                    "shelter": site.rain_shelter,
                    "insulation": site.insulation,
                    "ventilated": site.ventilated,
                }
            )

        for path in self.get_all_paths():
            point_conditions = [
                {
                    "id": c.id,
                    "kind": c.kind,
                    "data": c.data,
                    "description": c.description,
                    "position": c.position,
                }
                for c in path.point_conditions
            ]
            segment_conditions = [
                {
                    "id": c.id,
                    "kind": c.kind,
                    "data": c.data,
                    "description": c.description,
                    "start": c.start,
                    "end": c.end,
                }
                for c in path.segment_conditions
            ]
            paths.append(
                {
                    "id": path.id,
                    "origin_site_id": path.origin_site_id,
                    "destination_site_id": path.destination_site_id,
                    "length_m": path.length_m,
                    "description": path.description,
                    "data": path.data,
                    "point_conditions": point_conditions,
                    "segment_conditions": segment_conditions,
                }
            )

        for fork in self.get_all_forks():
            forks.append(
                {
                    "id": fork.id,
                    "parent_path_id": fork.parent_path_id,
                    "position_m": fork.position_m,
                    "child_path_id": fork.child_path_id,
                    "description": fork.description,
                    "data": fork.data,
                }
            )

        return {
            "LOCALITIES": localities,
            "SITES": sites,
            "PATHS": paths,
            "FORKS": forks,
        }

    def _import_data(self, data: dict) -> None:
        """Rebuild the world from scratch, assigning fresh
        autoincrement ids and remapping every cross-reference.

        Order matters and is linear (there are no cycles that require
        topological sorting):

          1. Localities
          2. Locality-anchored sites
          3. Paths, plus their point/segment conditions. Each path's
             destination_site_id (and, if it's a locality-rooted
             path, its origin_site_id) must reference a site created
             in step 2. Fork-spawned paths have origin_site_id=None
             and are indistinguishable from locality-rooted paths at
             this stage -- the linking Fork is created in step 5.
          4. Path-anchored sites (the tiled Site stretches that make
             up a path -- these need their Path from step 3).
          5. Forks. Each Fork references a parent path and a child
             path, both of which exist by now.

        The sites<->paths DDL cycle is broken by `use_alter=True` on
        Site.path_id in the model layer; this ordering just handles
        the data dependency.
        """
        locality_id_map: dict[int, int] = {}
        site_id_map: dict[int, int] = {}
        path_id_map: dict[int, int] = {}

        for loc_data in sorted(
            data.get("LOCALITIES", []),
            key=lambda x: x["id"],
        ):
            locality = Locality(
                name=loc_data["name"],
                description=loc_data.get("description"),
                data=loc_data.get("data"),
            )
            self.session.add(locality)
            self.session.flush()
            locality_id_map[loc_data["id"]] = locality.id

        site_data_list = sorted(
            data.get("SITES", []), key=lambda x: x["id"]
        )
        locality_site_data = [
            s
            for s in site_data_list
            if s.get("locality_id") is not None
        ]
        path_site_data = [
            s
            for s in site_data_list
            if s.get("path_id") is not None
        ]

        for site_data in locality_site_data:
            site = Site(
                name=site_data["name"],
                description=site_data.get("description"),
                locality_id=locality_id_map[
                    site_data["locality_id"]
                ],
                shelter=site_data.get("shelter", False),
                insulation=site_data.get(
                    "insulation", False
                ),
                ventilated=site_data.get(
                    "ventilated", True
                ),
            )
            self.session.add(site)
            self.session.flush()
            site_id_map[site_data["id"]] = site.id

        for path_data in sorted(
            data.get("PATHS", []), key=lambda x: x["id"]
        ):
            origin_site_old_id = path_data.get(
                "origin_site_id"
            )
            path = Path(
                origin_site_id=(
                    site_id_map[origin_site_old_id]
                    if origin_site_old_id is not None
                    else None
                ),
                destination_site_id=site_id_map[
                    path_data["destination_site_id"]
                ],
                length_m=path_data.get("length_m"),
                description=path_data.get("description"),
                data=path_data.get("data"),
            )
            self.session.add(path)
            self.session.flush()
            path_id_map[path_data["id"]] = path.id

            for cond_data in path_data.get(
                "point_conditions", []
            ):
                self.session.add(
                    PointCondition(
                        path_id=path.id,
                        kind=cond_data["kind"],
                        position=cond_data["position"],
                        data=cond_data.get("data"),
                        description=cond_data.get(
                            "description"
                        ),
                    )
                )
            for cond_data in path_data.get(
                "segment_conditions", []
            ):
                self.session.add(
                    SegmentCondition(
                        path_id=path.id,
                        kind=cond_data["kind"],
                        start=cond_data["start"],
                        end=cond_data["end"],
                        data=cond_data.get("data"),
                        description=cond_data.get(
                            "description"
                        ),
                    )
                )

        for site_data in path_site_data:
            site = Site(
                name=site_data["name"],
                description=site_data.get("description"),
                path_id=path_id_map[site_data["path_id"]],
                position_along_path=site_data.get(
                    "position_along_path"
                ),
                shelter=site_data.get("shelter", False),
                insulation=site_data.get(
                    "insulation", False
                ),
                ventilated=site_data.get(
                    "ventilated", True
                ),
            )
            self.session.add(site)
            self.session.flush()
            site_id_map[site_data["id"]] = site.id

        for fork_data in sorted(
            data.get("FORKS", []), key=lambda x: x["id"]
        ):
            fork = Fork(
                parent_path_id=path_id_map[
                    fork_data["parent_path_id"]
                ],
                position_m=fork_data["position_m"],
                child_path_id=path_id_map[
                    fork_data["child_path_id"]
                ],
                description=fork_data.get("description"),
                data=fork_data.get("data"),
            )
            self.session.add(fork)

    def import_world_from_file(self) -> None:
        self._import_data(
            {
                "LOCALITIES": LOCALITIES,
                "SITES": SITES,
                "PATHS": PATHS,
                "FORKS": FORKS,
            }
        )

    def _to_python_text(self) -> str:
        data = self._export_data()
        text = []
        text.append("# Auto-generated world export\n\n")
        for key, value in data.items():
            text.append(f"{key} = ")
            text.append(pprint.pformat(value, indent=4))
            text.append("\n\n")
        return "".join(text)
