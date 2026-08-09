"""Zombie encounter rolling."""

from __future__ import annotations

import json
import random
from collections import defaultdict
from typing import Any

import config
from services.loot import roll_int, weighted_choice

# Used when a variant omits count_weights
DEFAULT_COUNT_WEIGHTS: dict[str, dict[int, float]] = {
    "common": {1: 5, 2: 15, 3: 30, 4: 30, 5: 15, 6: 5},
    "uncommon": {1: 15, 2: 35, 3: 30, 4: 15, 5: 5},
    "rare": {1: 40, 2: 40, 3: 15, 4: 5},
    "epic": {1: 70, 2: 25, 3: 5},
    "legendary": {1: 92, 2: 8},
}


class EncounterService:
    def __init__(self) -> None:
        self._data: dict[str, Any] | None = None

    def _load(self) -> dict[str, Any]:
        if self._data is None:
            self._data = json.loads(config.ZOMBIES_PATH.read_text(encoding="utf-8"))
        return self._data

    def _count_weights_for(self, variant: dict[str, Any]) -> dict[int, float]:
        raw = variant.get("count_weights")
        if raw:
            return {int(k): float(v) for k, v in raw.items()}
        rarity = variant.get("rarity", "common")
        return dict(DEFAULT_COUNT_WEIGHTS.get(rarity, DEFAULT_COUNT_WEIGHTS["common"]))

    def _pick_variant(
        self,
        by_rarity: dict[str, list[dict[str, Any]]],
        rarity_weights: dict[str, float],
        exclude_ids: set[str],
    ) -> dict[str, Any] | None:
        # Filter out already-picked variants, then roll rarity → variant
        available_weights: dict[str, float] = {}
        for rarity, weight in rarity_weights.items():
            pool = [v for v in by_rarity.get(rarity, []) if v["id"] not in exclude_ids]
            if pool:
                available_weights[rarity] = float(weight)

        if not available_weights:
            return None

        rarity = weighted_choice(available_weights)
        pool = [v for v in by_rarity[rarity] if v["id"] not in exclude_ids]
        return random.choice(pool)

    def roll_encounter(self) -> dict[str, Any]:
        data = self._load()
        if random.random() < float(data.get("empty_chance", 0.08)):
            return {"empty": True, "groups": []}

        by_rarity: dict[str, list[dict[str, Any]]] = defaultdict(list)
        for variant in data["variants"]:
            by_rarity[variant["rarity"]].append(variant)

        rarity_weights = {k: float(v) for k, v in data["rarity_weights"].items()}
        type_count = roll_int(data.get("type_count", [1, 3]))
        max_types = min(type_count, len(data["variants"]))

        picked: list[dict[str, Any]] = []
        exclude: set[str] = set()
        for _ in range(max_types):
            variant = self._pick_variant(by_rarity, rarity_weights, exclude)
            if variant is None:
                break
            picked.append(variant)
            exclude.add(variant["id"])

        if not picked:
            return {"empty": True, "groups": []}

        groups = []
        total = 0
        for variant in picked:
            count = weighted_choice(self._count_weights_for(variant))
            total += count
            groups.append(
                {
                    "id": variant["id"],
                    "name": variant["name"],
                    "rarity": variant["rarity"],
                    "description": variant.get("description", ""),
                    "count": count,
                }
            )

        groups.sort(key=lambda g: (-g["count"], g["name"]))
        return {"empty": False, "groups": groups, "total": total}
