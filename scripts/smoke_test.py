"""Offline smoke test for economy / inventory / shop / scav / encounter."""

from __future__ import annotations

import asyncio
import tempfile
from pathlib import Path

from db.database import Database
from services.cooldowns import CooldownService
from services.economy import EconomyService
from services.encounter import EncounterService
from services.inventory import InventoryService
from services.scavenge import ScavengeService
from services.shop import ShopService
from utils.embeds import BotError


async def run() -> None:
    with tempfile.TemporaryDirectory() as tmp:
        db = Database(Path(tmp) / "test.db")
        await db.connect()

        economy = EconomyService(db)
        inventory = InventoryService(db)
        shop = ShopService(db, economy, inventory)
        scav = ScavengeService(db, inventory)
        encounter = EncounterService()
        cooldowns = CooldownService(db)

        guild, user = 1, 42

        assert await economy.get_balance(guild, user) == 0
        assert await economy.add_scraps(guild, user, 500) == 500
        await shop.seed_default_shop(guild)
        listings = await shop.list_listings(guild)
        assert listings, "expected starter shop"

        result = await shop.buy(guild, user, "bandage", 2)
        assert result["quantity"] == 2
        inv = await inventory.get_inventory(guild, user)
        assert any(r["item_id"] == "bandage" and r["quantity"] == 2 for r in inv)

        used = await inventory.use_item(guild, user, "bandage")
        assert used["name"] == "Bandage"

        scav_result = await scav.scavenge(guild, user, "suburb")
        assert "empty" in scav_result

        enc = encounter.roll_encounter()
        assert "empty" in enc

        await cooldowns.set(guild, user, "scavenge", 60)
        try:
            await cooldowns.check(guild, user, "scavenge")
            raise AssertionError("cooldown should block")
        except BotError:
            pass

        await economy.set_balance(guild, user, 10)
        await economy.remove_scraps(guild, user, 999, floor_zero=True)
        assert await economy.get_balance(guild, user) == 0

        await db.close()
        print("smoke ok")


if __name__ == "__main__":
    asyncio.run(run())
