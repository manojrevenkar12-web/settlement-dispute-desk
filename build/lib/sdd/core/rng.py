"""Seeded randomness keyed by strings, so a result never depends on call order elsewhere."""

from __future__ import annotations

import builtins
import hashlib
import math
import random
from collections.abc import Sequence
from typing import TypeVar

T = TypeVar("T")


def key(*parts: object) -> int:
    h = hashlib.blake2b(":".join(map(str, parts)).encode(), digest_size=8)
    return int.from_bytes(h.digest(), "big")


class Rng:
    def __init__(self, *parts: object) -> None:
        self._r = random.Random(key(*parts))

    def chance(self, p: float) -> bool:
        return self._r.random() < p

    def random(self) -> float:
        return self._r.random()

    def int(self, lo: builtins.int, hi: builtins.int) -> builtins.int:
        return self._r.randint(lo, hi)

    def pick(self, xs: Sequence[T]) -> T:
        return xs[self._r.randrange(len(xs))]

    def sample(self, xs: Sequence[T], k: builtins.int) -> list[T]:
        return self._r.sample(list(xs), min(k, len(xs)))

    def weighted(self, weights: dict[str, float]) -> str:
        ks = list(weights)
        return self._r.choices(ks, weights=[weights[k] for k in ks])[0]

    def poisson(self, lam: float) -> builtins.int:
        lim = math.exp(-lam)
        k, p = 0, 1.0
        while True:
            p *= self._r.random()
            if p <= lim:
                return k
            k += 1

    def lognormal(self, median: float, sigma: float) -> float:
        return median * math.exp(self._r.gauss(0, sigma))

    def shuffle(self, xs: list[T]) -> list[T]:
        out = list(xs)
        self._r.shuffle(out)
        return out
