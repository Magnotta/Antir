from typing import Protocol, Any
from contextlib import AbstractContextManager
from core.game_state import GameState
from systems.signal_service.signal_service import SignalBus
from systems.signal_service.summary_service import (
    Summarizer,
)


class EngineProtocol(Protocol):
    state: GameState
    signals: SignalBus
    summarizer: Summarizer

    def schedule(self, event: Any, org: str) -> None: ...
    def step(self) -> None: ...
    def transaction(self) -> AbstractContextManager: ...
