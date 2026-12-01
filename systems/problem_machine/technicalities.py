"""
Trigger registry + dice helpers for the problem machine.

ONE registry holds every trigger: the ones a TaskPreset's technicalities point
at, and the ones the machine rolls on its own (worn tools, environmental
hazards by location). A trigger is a plain function `ctx -> bool` that you
write the formula for; the helpers below are optional building blocks.

Registering. A trigger says which parts ("sections") of the TriggerContext it
reads, so the machine only gathers those:

    @trigger("tool_wet_slip", needs=("participant",))
    def tool_wet_slip(ctx):
        tool = ctx.participant.tool_ctx
        if tool is None:
            return False
        p = fire_probability(0.02, k=1.0, safety=1.0,
                             exposure=1 + tool.params["wet"])
        return roll_hits(p, ctx.misfortune)

    @trigger("dark_stumble", needs=("site",))            # no task needed
    def dark_stumble(ctx):
        return ctx.site.light < 50 and ctx.misfortune >= 0.9

    @trigger("trunk_strike", needs=("aspects", "site"))  # task-bound
    def trunk_strike(ctx):
        p = fire_probability(0.4, k=2.5, safety=ctx.aspects.safety,
                             exposure=2 - ctx.site.light / 1000)
        return roll_hits(p, ctx.misfortune)

Running (what the problem machine does):

    sections = needs_of(handle)                    # e.g. ("aspects", "site")
    ctx = TriggerContext(sim_time=..., misfortune=misfortune_roll(...),
                         site=gather_site(...), aspects=...)   # only those
    if fires(handle, ctx): ...

Adding a new kind of data later (e.g. player properties such as
sleeping_since): add one optional field to TriggerContext, and triggers can
then list it in `needs`. Nothing else here changes.

Conventions: misfortune is in [0, 1) and higher is worse luck; a roll "hits"
with probability p when misfortune >= 1 - p (see roll_hits).
"""

from __future__ import annotations

import hashlib
import math
from enum import Enum
from dataclasses import dataclass, fields
from typing import TYPE_CHECKING, Callable

if (
    TYPE_CHECKING
):  # annotations only; adjust to wherever these live
    from core.formulas.contexts import (
        ParticipantContext,
        SiteContext,
        TaskContext,
    )

DEFAULT_SAFETY_FLOOR = 0.1


# --- context -------------------------------------------------------------------


@dataclass(frozen=True)
class TriggerContext:
    """What a trigger may read.

    sim_time and misfortune are always present. Every other field is a
    *section*: None unless the machine gathered it because the trigger
    listed it in `needs`.

    For a task roll, `site` is the same object as task.site_context; read
    `ctx.site`, not `ctx.task.site_context`, so a trigger works unchanged
    when rolled outside a task.
    """

    sim_time: int
    misfortune: float
    site: SiteContext
    participant: ParticipantContext
    task: TaskContext


_BASE_FIELDS = ("sim_time", "misfortune")
SECTIONS = tuple(
    f.name
    for f in fields(TriggerContext)
    if f.name not in _BASE_FIELDS
)


class MissingSectionError(LookupError):
    """A trigger was evaluated without a section it declared in `needs`."""


# --- helpers -----------------------------------------------------------------------


def misfortune_roll(
    seed: int, tick: int, key: str, *scope: int
) -> float:
    """Deterministic uniform draw in [0, 1) for one roll.

    `scope` identifies what is being rolled for, e.g.
        task technicality:   misfortune_roll(seed, tick, tech.key, task_id, participant_id)
        hazard by location:  misfortune_roll(seed, tick, "muddy_slip", player_id, site_id)
        worn tool:           misfortune_roll(seed, tick, "tool_snap", player_id, item_id)
    The same arguments always give the same number (a retried tick
    reproduces its outcome); changing any of them gives an independent one.
    """
    digest = hashlib.blake2b(
        f"{seed}:{tick}:{len(scope)}:{':'.join(map(str, scope))}:{key}".encode(),
        digest_size=8,
    ).digest()
    return int.from_bytes(digest, "big") / 2**64


def roll_hits(p: float, misfortune: float) -> bool:
    """True when `misfortune` lands inside the unlucky top-p slice."""
    if not 0.0 <= p <= 1.0:
        raise ValueError(f"p must be in [0, 1], got {p}")
    return misfortune >= 1.0 - p


def fire_probability(
    base_risk: float,
    k: float,
    safety: float,
    exposure: float = 1.0,
    safety_floor: float = DEFAULT_SAFETY_FLOOR,
) -> float:
    """p = odds / (1 + odds), odds = base_odds * exposure / safety**k.

    base_risk: p for safety 1.0 and exposure 1.0. k: how strongly safety
    matters (0 = not at all). exposure: multiplies the odds (0 -> p = 0).
    safety is floored so a near-zero value gives a high, finite p.
    """
    if not 0.0 < base_risk < 1.0:
        raise ValueError("base_risk must be in (0, 1)")
    if k < 0:
        raise ValueError("k must be >= 0")
    if exposure < 0:
        raise ValueError("exposure must be >= 0")
    if safety_floor <= 0:
        raise ValueError("safety_floor must be > 0")
    if exposure == 0:
        return 0.0
    # Log-odds + a stable logistic: extreme k / tiny safety can't overflow.
    log_odds = (
        math.log(base_risk / (1.0 - base_risk))
        + math.log(exposure)
        - k * math.log(max(safety, safety_floor))
    )
    if log_odds >= 0:
        return 1.0 / (1.0 + math.exp(-log_odds))
    e = math.exp(log_odds)
    return e / (1.0 + e)


# --- registry -------------------------------------------------------------------------


class TechnicalityScope(str, Enum):
    TASK = "task"
    PARTICIPANT = "participant"
    SITE = "site"


Trigger = Callable[[TriggerContext], bool]


@dataclass(frozen=True)
class TriggerSpec:
    handle: str
    fn: Trigger
    scope: TechnicalityScope


_REGISTRY: dict[str, TriggerSpec] = {}


def trigger(
    handle: str, scope: TechnicalityScope
) -> Callable[[Trigger], Trigger]:
    """Register `fn(ctx) -> bool` under `handle`, declaring the sections of
    TriggerContext it reads."""
    if handle in _REGISTRY:
        raise ValueError(
            f"trigger handle {handle!r} is already registered"
        )

    def decorator(fn: Trigger) -> Trigger:
        _REGISTRY[handle] = TriggerSpec(handle, fn, scope)
        return fn

    return decorator


def _spec(handle: str) -> TriggerSpec:
    try:
        return _REGISTRY[handle]
    except KeyError:
        raise KeyError(
            f"unknown trigger handle {handle!r}; known: {list_handles()}"
        ) from None


def scope_of(handle: str) -> str:
    """Sections the machine must gather before evaluating `handle`."""
    return _spec(handle).scope.value


def is_task_bound(handle: str) -> bool:
    """True if the trigger reads task-only sections (so it can't be rolled
    outside a task)."""
    return _spec(handle).scope == TechnicalityScope.TASK


def list_handles(task_free_only: bool = False) -> list[str]:
    """Sorted handles. Preset editor dropdown: list_handles(). The machine's
    own task-free rolls: list_handles(task_free_only=True).
    """
    return sorted(
        h
        for h in _REGISTRY
        if not (task_free_only and is_task_bound(h))
    )


def fires(handle: str, ctx: TriggerContext) -> bool:
    """Run a trigger, first checking that every section it needs is there."""
    spec = _spec(handle)
    missing = [
        n for n in spec.needs if getattr(ctx, n) is None
    ]
    if missing:
        raise MissingSectionError(
            f"trigger {handle!r} needs {missing}, which the context lacks"
        )
    return bool(spec.fn(ctx))


@trigger("trunk_strike", TechnicalityScope.TASK)
def trunk_strike(ctx):
    p = fire_probability(
        0.4,
        k=2.5,
        safety=ctx.task.aspects.safety,
        exposure=2 - ctx.site.light / 1000,
    )
    return roll_hits(p, ctx.misfortune)
