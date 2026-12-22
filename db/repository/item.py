from sqlalchemy.orm import Session
from random import randint
from typing import Optional
from sqlalchemy import select
from sqlalchemy.orm import joinedload, selectinload
from db.models.item import (
    Mold,
    ParamSpec,
    Item,
    ItemParam,
)
from db.models.player_body import ItemSlotOccupancy
from systems.item_service.item import (
    TAG_TO_PARAMS,
    ITEM_PARAM_MAXES,
    ITEM_PARAM_MODES,
    ITEM_PARAM_DEFAULTS,
)


class ItemRepository:
    def __init__(self, session: Session):
        self.session = session

    def spawn(
        self,
        mold: Mold,
        owner_id: int,
        manual_params: dict[str, int],
    ):
        manual_params = manual_params or {}
        new_item = Item(
            name=mold.name,
            original_mold_id=mold.id,
            owner_id=owner_id,
            description=mold.description,
            destroyed=False,
        )
        self.session.add(new_item)
        self.session.flush()
        self.populate_item_params(
            mold=mold,
            item=new_item,
            manual_values=manual_params,
        )
        return new_item

    def get_param_max(self, param) -> int:
        return ITEM_PARAM_MAXES[param.name]

    def get_manual_param_defaults(
        self, mold: Mold
    ) -> list[dict]:
        params = []
        for spec in mold.param_specs:
            if ITEM_PARAM_MODES[spec.param] != "manual":
                continue
            global_max = ITEM_PARAM_MAXES[spec.param]
            effective_max = (
                min(spec.cap, global_max)
                if spec.cap > 0
                else global_max
            )
            params.append(
                {
                    "param": spec.param,
                    "value": ITEM_PARAM_DEFAULTS[
                        spec.param
                    ]["base"],
                    "max": effective_max,
                }
            )
        return params

    def destroy_item(self, item):
        item.destroyed = True

    def get_extant_items(
        self, search: str | None = None
    ) -> list[Item]:
        stmt = select(Item).options(
            joinedload(Item.mold).selectinload(
                Mold.param_specs
            ),
            selectinload(Item.param_list),
            # Eager-load so the "Location" column in the item table
            # renders without N+1 lazy-load queries.
            joinedload(Item.site),
            joinedload(Item.container_item),
            selectinload(Item.slot_occupancies).joinedload(
                ItemSlotOccupancy.body_node
            ),
        )
        if search:
            stmt = stmt.where(
                Item.name.ilike(f"%{search}%")
            )
        stmt = stmt.where(Item.destroyed.is_(False))
        return list(self.session.scalars(stmt).all())

    def get_item_by_id(self, item_id: int) -> Item:
        return self.session.get(Item, item_id)

    def get_original_mold(self, item: Item) -> Mold:
        return (
            self.session.query(Mold)
            .filter(Mold.id == item.original_mold_id)
            .one()
        )

    def add_mold(self, mold: Mold):
        self.session.add(mold)

    def get_mold_by_id(self, mold_id: int):
        return self.session.get(Mold, mold_id)

    def update_mold(
        self, mold: Mold, **fields
    ) -> Optional[Mold]:
        for key, value in fields.items():
            setattr(mold, key, value)

    def delete_mold(self, mold: Mold):
        self.session.delete(mold)

    def get_all_molds(
        self, search: str | None = None
    ) -> list[Mold]:
        stmt = select(Mold)
        if search:
            stmt = stmt.where(
                Mold.name.ilike(f"%{search}%")
            )
        return list(self.session.scalars(stmt).all())

    def item_chown(self, item_id, new_owner_id):
        item = self.get_item_by_id(item_id)
        if item.owner_id == new_owner_id:
            raise ValueError("Specify a new owner!")
            return
        item.owner_id = new_owner_id

    def populate_item_params(
        self,
        mold: Mold,
        item: Item,
        manual_values: dict[str, int],
    ):
        for spec in mold.param_specs:
            base = spec.base
            var = spec.variance
            cap = spec.cap
            if ITEM_PARAM_MODES[spec.param] == "manual":
                new_value = manual_values[spec.param]
            elif ITEM_PARAM_MODES[spec.param] == "semi":
                roll = randint(0, 999)
                if roll < 150:
                    new_value = base - var
                elif roll > 899:
                    new_value = base + var
                else:
                    new_value = base
            else:
                # ITEM_PARAM_MODES[spec.param] == "auto"
                new_value = randint(
                    base - 3 * var // 4, base + var // 4
                )
            effective_value = (
                min(spec.cap, new_value)
                if spec.cap > 0
                else new_value
            )
            new_param = ItemParam(
                item_id=item.id,
                name=spec.param,
                value=effective_value,
            )
            item.param_list.append(new_param)

    def params_from_tags(self, tags: list[str]) -> set[str]:
        params = set()
        for tag in tags:
            candidates = TAG_TO_PARAMS[tag]
            for param in candidates:
                params.add(param.value)
        return params

    def default_spec_for_param(self, param: str) -> dict:
        return ITEM_PARAM_DEFAULTS.get(
            param,
            dict(
                base=0.0,
                variance=0.0,
                cap=0.0,
            ),
        )

    def create_specs_from_tags(
        self,
        mold: Mold,
        overwrite: bool = False,
    ) -> list[ParamSpec]:
        tags = [t.strip() for t in mold.tags.split(",")]
        params = self.params_from_tags(tags)
        existing = {
            spec.param: spec for spec in mold.param_specs
        }
        created = []
        for param in params:
            if param in existing and not overwrite:
                continue
            defaults = self.default_spec_for_param(param)
            spec = ParamSpec(
                param=param,
                base=defaults["base"],
                variance=defaults["variance"],
                cap=defaults["cap"],
            )
            if param in existing:
                mold.param_specs.remove(existing[param])
            mold.param_specs.append(spec)
            created.append(spec)
        return created

    def validate_specs(
        self,
        mold: Mold,
    ) -> list[str]:
        errors = []
        valid_params = self.params_from_tags(
            mold.tags.split(",")
        )
        for spec in mold.param_specs:
            if spec.param not in valid_params:
                errors.append(
                    f"Param '{spec.param}' not implied by tags"
                )
        return errors

    def get_owned_tools(
        self, owner_id: int, search: str | None = None
    ) -> list[Item]:
        """Extant items owned by `owner_id` whose original mold is a tool.

        Two validations, expressed as SQL:
        - Item.owner_id == owner_id          (owner match)
        - original mold's tool_name IS NOT NULL  (is a tool)
        """
        stmt = (
            select(Item)
            .options(joinedload(Item.mold))
            .where(Item.destroyed.is_(False))
            .where(Item.owner_id == owner_id)
            .where(
                Item.original_mold_id.in_(
                    select(Mold.id).where(
                        Mold.tool_name.isnot(None)
                    )
                )
            )
        )
        if search:
            stmt = stmt.where(
                Item.name.ilike(f"%{search}%")
            )
        return list(self.session.scalars(stmt).all())

    def update_item(
        self,
        item: Item,
        *,
        name: str,
        notes: str | None,
        param_values: dict[str, int],
    ) -> list[str]:
        """Validate and stage an item edit.

        Returns [] on success (changes staged on `item`).
        Returns a list of error strings on failure (nothing staged).

        Do NOT commit here — the caller wraps this in a transaction.
        """
        errors = self._validate_item_params(
            item, param_values
        )
        if errors:
            return errors
        item.name = name
        item.notes = notes
        for param_name, value in param_values.items():
            item._set_param(param_name, value)
        return []

    def _validate_item_params(
        self, item: Item, param_values: dict[str, int]
    ) -> list[str]:
        errors: list[str] = []
        specs_by_param = {
            s.param: s
            for s in (
                item.mold.param_specs if item.mold else []
            )
        }
        for param_name, value in param_values.items():
            spec = specs_by_param.get(param_name)
            if spec is None:
                errors.append(
                    f"'{param_name}' has no spec on this item's mold"
                )
                continue
            global_max = ITEM_PARAM_MAXES.get(param_name)
            if (
                global_max is not None
                and value > global_max
            ):
                errors.append(
                    f"'{param_name}' = {value} exceeds "
                    f"global max {global_max}"
                )
            # cap == 0 means "unset" on legacy rows — treat as no cap
            if spec.cap and value > spec.cap:
                errors.append(
                    f"'{param_name}' = {value} exceeds "
                    f"this mold's cap {spec.cap}"
                )
            if value < 0:
                errors.append(
                    f"'{param_name}' = {value} must be non-negative"
                )
        return errors
