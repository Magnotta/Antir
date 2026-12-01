import math
from typing import Sequence
from systems.task_service.classes import (
    AspectVector,
    Aggregation,
    AggregationRules,
    CooperationProfile,
)


def _combine(
    rule: Aggregation, values: Sequence[float]
) -> float:
    if rule is Aggregation.SUM:
        return math.fsum(values)
    if rule is Aggregation.MIN:
        return min(values)
    if rule is Aggregation.MAX:
        return max(values)
    if rule is Aggregation.PYTHAGOREAN:
        return math.hypot(*values)
    if rule is Aggregation.MEAN:
        return math.fsum(values) / len(values)
    else:  # INDEPENDENT
        return values[0]


def aggregate(
    profile_key: str, vectors: Sequence[AspectVector]
) -> AspectVector:
    """Combine the active participants' vectors under `profile`.

    Pass only participants currently working (not blocked by a complication).
    Party size is not enforced here; check it against participants_min/max
    when someone joins.
    """
    if not vectors:
        raise ValueError(
            "need at least one participant vector"
        )
    if profile_key not in COOPERATION_PROFILES_DICT.keys():
        raise ValueError(
            f"Cooperation profile non-existent: {profile_key}"
        )
    profile = COOPERATION_PROFILES_DICT[profile_key]
    combined = AspectVector.from_tuple(
        tuple(
            _combine(
                profile.aggregation_rules[aspect],
                [v[aspect] for v in vectors],
            )
            for aspect in AspectVector.ASPECT_ORDER
        )
    )
    return combined


COOPERATION_PROFILES_DICT = {
    "chop_tree": CooperationProfile(
        key="chop_tree",
        participants_min=1,
        participants_max=3,
        aggregation_rules=AggregationRules(
            intensity=Aggregation.INDEPENDENT,  # cooperating doesn't change anyone's exertion
            efficiency=Aggregation.SUM,  # work rates add up
            quality=Aggregation.MIN,  # the worst cut spoils the tree
            safety=Aggregation.PYTHAGOREAN,  # safety less than adds up
        ),
    ),
}
