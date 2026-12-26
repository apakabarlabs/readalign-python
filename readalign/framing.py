import math
from collections.abc import Sequence
from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path

import yaml


@dataclass(frozen=True)
class Framing:
    """Silence put before and after a recording, so that one and the same speech can be heard
    in each of the framings a speaker might have given it."""

    lead: float
    tail: float

    @staticmethod
    def all() -> list["Framing"]:
        """Every lead of `framings.yaml` with every tail of it, leads first."""
        silences = _silences()
        return [Framing(float(lead), float(tail)) for lead in silences["leads"] for tail in silences["tails"]]

    def silence(self, sample_rate: float) -> tuple[int, int]:
        """How many samples of silence go before the recording and after it, each counted to
        the nearest whole sample, for a caller that keeps its samples in a buffer of its own."""
        return _count(self.lead, sample_rate), _count(self.tail, sample_rate)

    def framed(self, samples: Sequence[float], sample_rate: float) -> list[float]:
        """The samples with digital silence of `lead` before them and `tail` after them."""
        before, after = self.silence(sample_rate)
        return [0.0] * before + list(samples) + [0.0] * after


def _count(seconds: float, sample_rate: float) -> int:
    return math.floor(seconds * sample_rate + 0.5)


@lru_cache(maxsize=1)
def _silences() -> dict:
    return yaml.safe_load((Path(__file__).parent / "framings.yaml").read_text(encoding="utf-8"))
