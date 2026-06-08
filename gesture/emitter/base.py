from abc import ABC, abstractmethod
from typing import Awaitable, Callable


class AbstractEmitter(ABC):
    """Backend that turns a fired gesture into an external effect (keystroke, WS broadcast, ...)."""

    @abstractmethod
    async def emit(self, gesture_name: str, action_fn: Callable[[], Awaitable[None]]) -> None: ...

    @abstractmethod
    async def connect(self) -> None: ...

    @abstractmethod
    async def disconnect(self) -> None: ...
