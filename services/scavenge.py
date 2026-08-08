"""Scavenge loot rolling."""

from __future__ import annotations

import json
import random
from collections import Counter
from typing import Any

import config
from db.database import Database
from services.inventory import InventoryService
from services.loot import roll_int, weighted_choice
from utils.embeds import BotError


class ScavengeService:
    def __init__(self, db: Database, inventory: InventoryService) -> None:
        self.db = db
        self.inventory = inventory
        self._locations: list[dict[str, Any]] | None = None

    def _load_locations(self) -> list[dict[str, Any]]:
        if self._locations is None:
            self._locations = json.loads(config.LOCATIONS_PATH.read_text(encoding="utf-8"))
        return self._locations

    def get_locations(self) -> list[dict[str, Any]]:
        return self._load_locations()

    def get_location(self, location_id: str) -> dict[str, Any]:
        for loc in self._load_locations():
            if loc["id"] == location_id:
                return loc
        raise BotError(f"Unknown location `{location_id}`.")

    def search_locations(self, query: str, limit: int = 25) -> list[dict[str, Any]]:
        q = query.lower()
        matches = [
            loc
            for loc in self._load_locations()
            if q in loc["id"].lower() or q in loc["name"].lower()
        ]
        return matches[:limit]

    async def scavenge(self, guild_id: int, user_id: int, location_id: str) -> dict[str, Any]:
        location = self.get_location(location_id)

        if random.random() < float(location.get("empty_chance", 0.1)):
            return {
                "location": location,
                "empty": True,
                "finds": {},
            }

        drop_count = roll_int(location.get("drop_count", [1, 2]))
        rarity_weights = location["rarity_weights"]
        pools: dict[str, list[str]] = location["loot_pools"]
        finds: Counter[str] = Counter()

        for _ in range(drop_count):
            rarity = weighted_choice(rarity_weights)
            pool = pools.get(rarity) or []
            # Fall back through rarities if pool empty
            if not pool:
                for fallback in ("common", "uncommon", "rare", "epic", "legendary"):
                    if pools.get(fallback):
                        pool = pools[fallback]
                        break
            if not pool:
                continue
            item_id = random.choice(pool)
            finds[item_id] += 1

        if not finds:
            return {"location": location, "empty": True, "finds": {}}

        named: dict[str, dict[str, Any]] = {}
        for item_id, qty in finds.items():
            await self.inventory.add_item_no_commit(guild_id, user_id, item_id, qty)
            item = await self.inventory.get_item(item_id)
            named[item_id] = {
                "name": item["name"],
                "rarity": item["rarity"],
                "quantity": qty,
            }

        await self.db.commit()
        return {"location": location, "empty": False, "finds": named}
