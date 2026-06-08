from typing import Iterable, Optional

from gesture.definition import GestureDefinition


class GestureRegistry:
    """Holds GestureDefinition entries, keyed by name. No detection/emission logic."""

    def __init__(self, definitions: Optional[Iterable[GestureDefinition]] = None):
        self._by_name: dict[str, GestureDefinition] = {}
        for d in definitions or []:
            self.register(d)

    def register(self, definition: GestureDefinition) -> None:
        if definition.name in self._by_name:
            raise ValueError(f"gesture '{definition.name}' already registered")
        self._by_name[definition.name] = definition

    def get(self, name: str) -> Optional[GestureDefinition]:
        return self._by_name.get(name)

    def all(self) -> list[GestureDefinition]:
        return list(self._by_name.values())

    def set_enabled(self, name: str, enabled: bool) -> bool:
        d = self._by_name.get(name)
        if d is None:
            return False
        d.enabled = enabled
        return True

    def set_cooldown(self, name: str, cooldown_s: float) -> bool:
        d = self._by_name.get(name)
        if d is None:
            return False
        d.cooldown_s = cooldown_s
        return True
