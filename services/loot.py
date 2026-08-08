"""Weighted random helpers for loot and encounters."""

from __future__ import annotations

import random
from typing import Hashable, TypeVar

T = TypeVar("T", bound=Hashable)

DEFAULT_RARITY_WEIGHTS: dict[str, float] = {
    "common": 50,
    "uncommon": 30,
    "rare": 14,
    "epic": 5,
    "legendary": 1,
}


def weighted_choice(weights: dict[T, float]) -> T:
    items = list(weights.keys())
    values = [max(0.0, float(weights[k])) for k in items]
    if not items or sum(values) <= 0:
        raise ValueError("weighted_choice requires positive weights")
    return random.choices(items, weights=values, k=1)[0]


def roll_rarity(weights: dict[str, float] | None = None) -> str:
    return weighted_choice(weights or DEFAULT_RARITY_WEIGHTS)


def roll_int(bounds: list[int] | tuple[int, int]) -> int:
    low, high = int(bounds[0]), int(bounds[1])
    if low > high:
        low, high = high, low
    return random.randint(low, high)
