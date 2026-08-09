"""Clementine Bot — Discord zombie apocalypse RP economy bot."""

from __future__ import annotations

import asyncio
import logging
import sys

import discord
from discord.ext import commands

import config
from db.database import Database
from services.characters import CharacterService
from services.cooldowns import CooldownService
from services.economy import EconomyService
from services.encounter import EncounterService
from services.inventory import InventoryService
from services.scavenge import ScavengeService
from services.shop import ShopService
from utils.embeds import BotError, error_embed

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
)
log = logging.getLogger("clementine-bot")

COG_EXTENSIONS = (
    "cogs.characters",
    "cogs.economy",
    "cogs.inventory",
    "cogs.shop",
    "cogs.scavenge",
    "cogs.encounter",
    "cogs.admin",
    "cogs.mentions",
)


class ClementineBot(commands.Bot):
    def __init__(self) -> None:
        intents = discord.Intents.default()
        intents.message_content = True  # required to see @mentions in messages
        super().__init__(command_prefix="!", intents=intents)
        self.db = Database()
        self.characters = CharacterService(self.db)
        self.economy = EconomyService(self.db)
        self.inventory = InventoryService(self.db)
        self.shop = ShopService(self.db, self.economy, self.inventory)
        self.scavenge = ScavengeService(self.db, self.inventory)
        self.encounter = EncounterService()
        self.cooldowns = CooldownService(self.db)

    async def setup_hook(self) -> None:
        await self.db.connect()
        for ext in COG_EXTENSIONS:
            await self.load_extension(ext)
            log.info("Loaded extension %s", ext)

        if config.GUILD_ID:
            guild = discord.Object(id=config.GUILD_ID)
            self.tree.copy_global_to(guild=guild)
            synced = await self.tree.sync(guild=guild)
            log.info("Synced %s commands to guild %s", len(synced), config.GUILD_ID)
        else:
            synced = await self.tree.sync()
            log.info("Synced %s global commands", len(synced))

    async def on_ready(self) -> None:
        log.info("Logged in as %s (%s)", self.user, self.user and self.user.id)

    async def close(self) -> None:
        await self.db.close()
        await super().close()


async def on_app_command_error(
    interaction: discord.Interaction,
    error: discord.app_commands.AppCommandError,
) -> None:
    original = getattr(error, "original", error)
    if isinstance(original, BotError):
        embed = error_embed(str(original))
    elif isinstance(error, discord.app_commands.CheckFailure):
        embed = error_embed(str(error) or "You don't have permission to use this command.")
    else:
        log.exception("App command error", exc_info=error)
        embed = error_embed("Something went wrong. Try again later.")

    if interaction.response.is_done():
        await interaction.followup.send(embed=embed, ephemeral=True)
    else:
        await interaction.response.send_message(embed=embed, ephemeral=True)


async def main() -> None:
    if not config.DISCORD_TOKEN:
        log.error("DISCORD_TOKEN is not set. Copy .env.example to .env and fill it in.")
        sys.exit(1)

    bot = ClementineBot()
    bot.tree.on_error = on_app_command_error
    async with bot:
        await bot.start(config.DISCORD_TOKEN)


if __name__ == "__main__":
    asyncio.run(main())
