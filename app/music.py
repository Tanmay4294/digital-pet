import math
from typing import NamedTuple


class MusicSample(NamedTuple):
    level: float
    beat: float
    bpm: float


def advance_music_phase(pet, dt):
    audio = pet.audio_monitor
    sample = MusicSample(audio.level, audio.beat, audio.bpm)
    pet.music_phase += dt * (5.0 + sample.level * 12.0)
    if audio.is_playing:
        rate = math.pi * sample.bpm / 60.0 if sample.bpm > 0 else 1.2 + sample.beat ** 2 * 8.5
        pet.music_dance_phase += dt * rate
    return sample
