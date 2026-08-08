"""Zombie encounter rolling."""

from __future__ import annotations

import json
import random
from collections import Counter, defaultdict
from typing import Any

import config
from services.loot import roll_int, weighted_choice


class EncounterService:
    def __init__(self) -> None:
        self._data: dict[str, Any] | None = None

    def _load(self) -> dict[str, Any]:
        if self._data is None:
            self._data = json.loads(config.ZOMBIES_PATH.read_text(encoding="utf-8"))
        return self._data

    def roll_encounter(self) -> dict[str, Any]:
        data = self._load()
        if random.random() < float(data.get("empty_chance", 0.08)):
            return {"empty": True, "groups": []}

        total = roll_int(data.get("group_size", [1, 5]))
        rarity_weights = data["rarity_weights"]
        by_rarity: dict[str, list[dict[str, Any]]] = defaultdict(list)
        for variant in data["variants"]:
            by_rarity[variant["rarity"]].append(variant)

        counts: Counter[str] = Counter()
        meta: dict[str, dict[str, Any]] = {}

        for _ in range(total):
            rarity = weighted_choice(rarity_weights)
            pool = by_rarity.get(rarity) or []
            if not pool:
                for fallback in ("common", "uncommon", "rare", "epic", "legendary"):
                    if by_rarity.get(fallback):
                        pool = by_rarity[fallback]
                        break
            if not pool:
                continue
            variant = random.choice(pool)
            counts[variant["id"]] += 1
            meta[variant["id"]] = variant

        if not counts:
            return {"empty": True, "groups": []}

        groups = [
            {
                "id": vid,
                "name": meta[vid]["name"],
                "rarity": meta[vid]["rarity"],
                "description": meta[vid].get("description", ""),
                "count": count,
            }
            for vid, count in sorted(counts.items(), key=lambda x: (-x[1], x[0]))
        ]
        return {"empty": False, "groups": groups, "total": sum(counts.values())}
