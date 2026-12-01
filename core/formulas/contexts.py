from dataclasses import dataclass, asdict
from systems.task_service.classes import AspectVector


class Context:
    def to_json(self) -> dict:
        return asdict(self)


@dataclass(frozen=True)
class SleepContext(Context):
    tiredness: int
    sleepyness: int
    anxiety: int
    heat: int


@dataclass(frozen=True)
class AsleepContext(Context):
    tiredness: int
    sleepyness: int
    anxiety: int
    heat: int
    sleeping_since: int
    sleep_until: int
    sim_time: int


@dataclass(frozen=True)
class ThirstContext(Context):
    sweat: int


@dataclass(frozen=True)
class PneumaContext(Context):
    hunger: int
    thirst: int


@dataclass(frozen=True)
class WeatherContext(Context):
    sim_time: int
    temperature: int
    wind_latent: int
    precip_latent: int


@dataclass(frozen=True)
class LightingContext(Context):
    enclosure: float
    weather_sunlight: int
    active_sources: list[
        tuple[int, int]
    ]  # (light_output, fuel_remaining) per lit source


@dataclass(frozen=True)
class SiteContext(Context):
    path_conditions: dict
    light: int


@dataclass(frozen=True)
class ToolContext(Context):
    params: dict
    tool_name: str
    tool_exp: int


@dataclass(frozen=True)
class ParticipantContext(Context):
    stats: dict
    attrs: dict
    skilltrack_exp: int
    tool_ctx: ToolContext | None


@dataclass(frozen=True)
class TaskContext(Context):
    task_preset: str
    progress_frac: float
    aspects: AspectVector
    site_context: SiteContext
