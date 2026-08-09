"""Offline smoke test for character-scoped economy / inventory / shop / scav."""

from __future__ import annotations

import asyncio
import tempfile
from pathlib import Path

from db.database import Database
from services.characters import CharacterService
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

        characters = CharacterService(db)
        economy = EconomyService(db)
        inventory = InventoryService(db)
        shop = ShopService(db, economy, inventory)
        scav = ScavengeService(db, inventory)
        encounter = EncounterService()
        cooldowns = CooldownService(db)

        guild, user = 1, 42
        char = await characters.register(
            guild,
            user,
            "Maya",
            strength=4,
            dexterity=3,
            constitution=3,
            intelligence=2,
            wisdom=2,
            charisma=1,
            username="tester",
        )
        cid = int(char["id"])

        player = await db.fetchone(
            "SELECT * FROM players WHERE guild_id = ? AND user_id = ?",
            (guild, user),
        )
        assert player is not None
        assert player["username"] == "tester"
        assert int(char["strength"]) == 4
        assert char["status"] == "healthy"

        updated = await characters.set_status(guild, "Maya", "injured")
        assert updated["status"] == "injured"
        updated = await characters.set_stats(guild, "Maya", intelligence=5)
        assert int(updated["intelligence"]) == 5

        assert await economy.get_balance(cid) == 0
        assert await economy.add_scraps(cid, 500) == 500
        await shop.seed_default_shop(guild)
        result = await shop.buy(guild, cid, "bandage", 2)
        assert result["quantity"] == 2
        inv = await inventory.get_inventory(cid)
        assert any(r["item_id"] == "bandage" and r["quantity"] == 2 for r in inv)

        used = await inventory.use_item(cid, "bandage")
        assert used["name"] == "Bandage"

        scav_result = await scav.scavenge(cid, "hospital")
        assert "empty" in scav_result

        enc = encounter.roll_encounter()
        assert "empty" in enc

        await cooldowns.set(cid, "scavenge", 60)
        try:
            await cooldowns.check(cid, "scavenge")
            raise AssertionError("cooldown should block")
        except BotError:
            pass

        try:
            await characters.require_owned(guild, 99, "Maya")
            raise AssertionError("other user should not own Maya")
        except BotError:
            pass

        await db.close()
        print("smoke ok")


if __name__ == "__main__":
    asyncio.run(run())
