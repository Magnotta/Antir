"""
Task subsystem events.

Append to events.py (they reuse its imports and the Event base class),
or keep in a sibling module and import Event / StatEvent from events.py.

Extra imports needed in events.py:

    from core.formulas.task import (
        gather_participation_context,
        calculate_participation_coeffs,
        participation_workload,
        gather_progress_context,
        calculate_progress_coeffs,
        aggregate_workload,
    )
"""

from abc import ABC
from .unsorted import Event, StatEvent
from systems.signal_service.signal_service import (
    Signal,
    SignalType,
)
from core.game_state import GameState
from systems.task_service.cooperation import (
    COOPERATION_PROFILES_DICT,
)

# --- Task constants (move to core/defs/task.py) -------------------------------

TASK_PENDING = "pending"
TASK_RUNNING = "running"
TASK_PAUSED = "paused"
TASK_FINISHING = (
    "finishing"  # workload reached, TaskEndEvent in flight
)
TASK_ENDED = "ended"

TASK_PROGRESS_INTERVAL = (
    10  # ticks between task-scope workload aggregation
)
PARTICIPATION_INTERVAL = (
    10  # ticks between per-player work steps
)


# --- Helpers ------------------------------------------------------------------


def spawn_task_chains(
    state: GameState, task
) -> list["Event"]:
    """
    Starts the recurring TaskProgressEvent and one ParticipationEvent per
    participant. Used by TaskResumeEvent, and should also be used by whatever
    starts a freshly created task (there is no TaskStartEvent in the plan).
    """
    tag = f"task_{task.id}"
    events: list[Event] = [
        TaskProgressEvent(
            state.time + TASK_PROGRESS_INTERVAL,
            {"task_id": task.id, "epoch": task.epoch},
            tag,
        )
    ]
    for part in state.task_repo.list_participations(
        task.id
    ):
        events.append(
            _make_participation_event(state, task, part)
        )
    return events


def _make_participation_event(state: GameState, task, part):
    return ParticipationEvent(
        state.time + PARTICIPATION_INTERVAL,
        {
            "task_id": task.id,
            "participant_id": part.participant_id,
            "participation_id": part.id,
            "epoch": task.epoch,
        },
        f"task_{task.id}_player_{part.participant_id}",
    )


def _produce_task_output(state: GameState, task) -> None:
    """
    TODO: turn task.task_output (mold_id, quality_mapping, quantity) into
    items via item_repo. Left as a hook because the item creation API
    wasn't part of the material I was given.
    """
    return None


# --- Recurring base -----------------------------------------------------------


class RecurringTaskEvent(Event, ABC):
    """
    Self-rescheduling event bound to a running task.

    Validity is checked in begin(): the chain dies silently (False, [])
    when the task is not running, or when the payload's epoch no longer
    matches task.epoch. Pause/resume bump the epoch, so stale chains from
    before a pause can never double up with the ones spawned on resume.
    """

    type = "recurring task event"
    interval: int = 10

    def _is_live(self, state: GameState, task) -> bool:
        return True

    def begin(
        self, state: GameState
    ) -> tuple[bool, list[Event]]:
        task = state.task_repo.get_task_by_id(
            self.payload["task_id"]
        )
        if (
            task is None
            or task.status != TASK_RUNNING
            or task.epoch != self.payload["epoch"]
            or not self._is_live(state, task)
        ):
            return (False, [])
        # Reschedule from due_time (not state.time) to keep a steady cadence.
        return (
            True,
            [
                type(self)(
                    self.due_time + self.interval,
                    self.payload,
                    self.tag,
                )
            ],
        )


# --- Task scope ---------------------------------------------------------------


class TaskStartEvent(Event, ABC):
    type = "task start"

    def __init__(self, due_time, payload=None, tag=None):
        """
        Payload keys =
        """
        super().__init__(due_time, payload, tag)

    def begin(
        self, state: GameState
    ) -> tuple[bool, list["Event"]]:
        return (False, [])

    def apply(self, state: GameState) -> list["Event"]:
        return []

    def get_signals(self) -> list[Signal]:
        return []


class TaskProgressEvent(RecurringTaskEvent):
    type = "task progress"
    interval = TASK_PROGRESS_INTERVAL

    def __init__(self, due_time, payload=None, tag=None):
        """
        Payload keys = task_id, epoch
        """
        super().__init__(due_time, payload, tag)

    def apply(self, state: GameState) -> list["Event"]:
        task = state.task_repo.get_task_by_id(
            self.payload["task_id"]
        )
        participations = (
            state.task_repo.list_participations(task.id)
        )
        delta = 0
        # delta = aggregate_workload(
        #     gather_progress_context(
        #         state, task, participations
        #     ),
        #     calculate_progress_coeffs(
        #         _cooperation_profile(state, task)
        #     ),
        # )
        # Buffers are drained into the task total.
        for part in participations:
            part.workload_buffer = 0
        task.workload_done = min(
            task.workload_total, task.workload_done + delta
        )
        if task.workload_done >= task.workload_total:
            # Other chains die on their next begin() because the status
            # is no longer RUNNING.
            task.status = TASK_FINISHING
            return [
                TaskEndEvent(
                    state.time,
                    {"task_id": task.id},
                    self.tag,
                )
            ]
        return []

    def get_signals(self):
        return [
            Signal(
                SignalType.task,
                {
                    "task_id": self.payload["task_id"],
                    "kind": "progress",
                },
            )
        ]


class TaskEndEvent(Event):
    type = "task end"

    def __init__(self, due_time, payload=None, tag=None):
        """
        Payload keys = task_id
        """
        super().__init__(due_time, payload, tag)

    def begin(
        self, state: GameState
    ) -> tuple[bool, list[Event]]:
        task = state.task_repo.get_task_by_id(
            self.payload["task_id"]
        )
        if task is None or task.status == TASK_ENDED:
            return (False, [])
        return (True, [])

    def apply(self, state: GameState) -> list["Event"]:
        task = state.task_repo.get_task_by_id(
            self.payload["task_id"]
        )
        task.status = TASK_ENDED
        task.ended_at = state.time
        _produce_task_output(state, task)
        for part in state.task_repo.list_participations(
            task.id
        ):
            state.task_repo.remove_participation(part.id)
        return []

    def get_signals(self):
        return [
            Signal(
                SignalType.task,
                {
                    "task_id": self.payload["task_id"],
                    "kind": "end",
                },
            )
        ]


class TaskPauseEvent(Event):
    type = "task pause"

    def __init__(self, due_time, payload=None, tag=None):
        """
        Payload keys = task_id, reason (optional)
        """
        super().__init__(due_time, payload, tag)

    def begin(
        self, state: GameState
    ) -> tuple[bool, list[Event]]:
        task = state.task_repo.get_task_by_id(
            self.payload["task_id"]
        )
        if task is None or task.status != TASK_RUNNING:
            return (False, [])
        return (True, [])

    def apply(self, state: GameState) -> list["Event"]:
        task = state.task_repo.get_task_by_id(
            self.payload["task_id"]
        )
        task.status = TASK_PAUSED
        task.paused_at = state.time
        task.epoch += (
            1  # invalidates all in-flight recurring events
        )
        return []

    def get_signals(self):
        return [
            Signal(
                SignalType.task,
                {**self.payload, "kind": "pause"},
            )
        ]


class TaskResumeEvent(Event):
    type = "task resume"

    def __init__(self, due_time, payload=None, tag=None):
        """
        Payload keys = task_id
        """
        super().__init__(due_time, payload, tag)

    def begin(
        self, state: GameState
    ) -> tuple[bool, list[Event]]:
        task = state.task_repo.get_task_by_id(
            self.payload["task_id"]
        )
        if task is None or task.status != TASK_PAUSED:
            return (False, [])
        return (True, [])

    def apply(self, state: GameState) -> list["Event"]:
        task = state.task_repo.get_task_by_id(
            self.payload["task_id"]
        )
        task.status = TASK_RUNNING
        task.paused_at = None
        task.epoch += 1
        return spawn_task_chains(state, task)

    def get_signals(self):
        return [
            Signal(
                SignalType.task,
                {**self.payload, "kind": "resume"},
            )
        ]


# --- Participant scope --------------------------------------------------------


class ParticipationEvent(RecurringTaskEvent):
    type = "task participation step"
    interval = PARTICIPATION_INTERVAL

    def __init__(self, due_time, payload=None, tag=None):
        """
        Payload keys = task_id, participant_id, participation_id, epoch
        """
        super().__init__(due_time, payload, tag)

    def _is_live(self, state: GameState, task) -> bool:
        # participation_id check kills the chain of a player that left,
        # even if they rejoined (new participation row, new id).
        part = state.task_repo.get_participation(
            task.id, self.payload["participant_id"]
        )
        return (
            part is not None
            and part.id == self.payload["participation_id"]
        )

    def apply(self, state: GameState) -> list["Event"]:
        task = state.task_repo.get_task_by_id(
            self.payload["task_id"]
        )
        player = state.get_player_by_id(
            self.payload["participant_id"]
        )
        part = state.task_repo.get_participation(
            task.id, player.player_rec.id
        )
        events: list[Event] = []

        # 1. Still blocked by a complication?
        if part.blocked_by is not None:
            comp = (
                state.problem_repository.get_complication(
                    part.blocked_by
                )
            )
            expired = comp is None or (
                comp.end_time is not None
                and state.time >= comp.end_time
            )
            if not expired:
                return (
                    []
                )  # no work, no new problems while blocked
            part.blocked_by = None

        # 2. Problem machine: technicalities / accidents for this player.
        #    Assumed to return an object with .complications and .events.
        result = state.problem_repository.run_triggers(
            state, task.id, player.player_rec.id
        )
        events.extend(result.events)
        for comp in result.complications:
            if comp.blocking_flag:
                part.blocked_by = comp.id
        if part.blocked_by is not None:
            return events  # blocked this very step: no work done

        # 3. Work output and physical cost.
        workload, stat_costs = 0, {'a': 0}
        # workload, stat_costs = participation_workload(
        #     gather_participation_context(
        #         state, task, player, part
        #     ),
        #     calculate_participation_coeffs(task, player),
        # )
        part.workload_buffer += workload
        for stat_name, amount in stat_costs.items():
            events.append(
                StatEvent(
                    state.time,
                    {
                        "target": player.player_rec.id,
                        "stat_name": stat_name,
                        "amount": amount,
                        "incremental": True,
                    },
                )
            )
        return events

    def get_signals(self):
        return []


class ParticipantJoinEvent(Event):
    type = "task participant join"

    def __init__(self, due_time, payload=None, tag=None):
        """
        Payload keys = task_id, participant_id, tool_id
        """
        super().__init__(due_time, payload, tag)

    def begin(
        self, state: GameState
    ) -> tuple[bool, list[Event]]:
        task = state.task_repo.get_task(
            self.payload["task_id"]
        )
        if task is None or task.status not in (
            TASK_PENDING,
            TASK_RUNNING,
            TASK_PAUSED,
        ):
            return (False, [])
        if (
            state.task_repo.get_participation(
                task.id, self.payload["participant_id"]
            )
            is not None
        ):
            return (False, [])
        profile = COOPERATION_PROFILES_DICT["chop_tree"]
        count = len(task.participant_ids)
        if (
            profile.participants_max is not None
            and count >= profile.participants_max
        ):
            return (False, [])
        return (True, [])

    def apply(self, state: GameState) -> list["Event"]:
        task = state.task_repo.get_task(
            self.payload["task_id"]
        )
        # Aspects / participants may change which problems are in play.
        task.refresh_effective(state)
        part = 0
        if task.status == TASK_RUNNING:
            return [
                _make_participation_event(state, task, part)
            ]
        # paused / pending: TaskResumeEvent (or start) will spawn the chain
        return []

    def get_signals(self):
        return [
            Signal(
                SignalType.task,
                {**self.payload, "kind": "join"},
            )
        ]


class ParticipantLeaveEvent(Event):
    type = "task participant leave"

    def __init__(self, due_time, payload=None, tag=None):
        """
        Payload keys = task_id, participant_id
        """
        super().__init__(due_time, payload, tag)

    def begin(
        self, state: GameState
    ) -> tuple[bool, list[Event]]:
        task = state.task_repo.get_task_by_id(
            self.payload["task_id"]
        )
        if task is None or task.status == TASK_ENDED:
            return (False, [])
        part = state.task_repo.get_participation(
            task.id, self.payload["participant_id"]
        )
        if part is None:
            return (False, [])
        return (True, [])

    def apply(self, state: GameState) -> list["Event"]:
        task = state.task_repo.get_task_by_id(
            self.payload["task_id"]
        )
        part = state.task_repo.get_participation(
            task.id, self.payload["participant_id"]
        )
        # Bank the leaver's undrained work so it isn't lost.
        # (TaskProgressEvent clamps and detects completion.)
        task.workload_done += part.workload_buffer
        state.task_repo.remove_participation(part.id)
        task.refresh_effective(state)

        events: list[Event] = []
        remaining = len(
            state.task_repo.list_participations(task.id)
        )
        profile = COOPERATION_PROFILES_DICT["chop_tree"]
        if task.status == TASK_RUNNING and remaining < max(
            profile.participants_min, 1
        ):
            events.append(
                TaskPauseEvent(
                    state.time,
                    {
                        "task_id": task.id,
                        "reason": "below_min_participants",
                    },
                    self.tag,
                )
            )
        return events

    def get_signals(self):
        return [
            Signal(
                SignalType.task,
                {**self.payload, "kind": "leave"},
            )
        ]
