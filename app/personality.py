"""Pet simulation data, kept independent from rendering and Qt."""
from dataclasses import dataclass


def clamp_stat(value: float) -> float:
    return max(0.0, min(100.0, float(value)))


def level_for_xp(xp: int) -> int:
    return 1 + int((max(0, int(xp)) / 100) ** 0.5)


@dataclass
class PetStats:
    mood: float = 80.0
    hunger: float = 10.0
    energy: float = 80.0
    xp: int = 0
    _legacy_level: int = 1

    def __post_init__(self):
        self.mood = clamp_stat(self.mood)
        self.hunger = clamp_stat(self.hunger)
        self.energy = clamp_stat(self.energy)
        self.xp = max(0, int(self.xp))

    @property
    def level(self) -> int:
        return max(level_for_xp(self.xp), self._legacy_level)

    @level.setter
    def level(self, value: int):
        self._legacy_level = max(1, int(value))

    def elapse_minutes(self, minutes: float):
        minutes = max(0.0, float(minutes))
        self.hunger = clamp_stat(self.hunger + 0.15 * minutes)
        self.energy = clamp_stat(self.energy - 0.05 * minutes)
        self.mood = clamp_stat(self.mood - 0.03 * minutes)

    def feed(self):
        self.hunger = clamp_stat(self.hunger - 25)
        self.mood = clamp_stat(self.mood + 5)

    def play(self):
        self.mood = clamp_stat(self.mood + 12)
        self.energy = clamp_stat(self.energy - 8)

    def add_xp(self, amount: int):
        self.xp = max(0, self.xp + int(amount))
