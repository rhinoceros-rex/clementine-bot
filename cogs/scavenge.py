"""Scavenge slash commands."""

from __future__ import annotations

import discord
from discord import app_commands
from discord.ext import commands

import config
from utils.checks import require_guild
from utils.embeds import BotError, error_embed, success_embed


class Scavenge(commands.Cog):
    def __init__(self, bot: commands.Bot) -> None:
        self.bot = bot

    async def location_autocomplete(
        self,
        interaction: discord.Interaction,
        current: str,
    ) -> list[app_commands.Choice[str]]:
        locations = self.bot.scavenge.search_locations(current) if current else self.bot.scavenge.get_locations()
        return [
            app_commands.Choice(name=loc["name"], value=loc["id"])
            for loc in locations[:25]
        ]

    @app_commands.command(name="scavenge", description="Search a location for loot")
    @app_commands.describe(location="Where to scavenge")
    @app_commands.autocomplete(location=location_autocomplete)
    async def scavenge(self, interaction: discord.Interaction, location: str) -> None:
        try:
            guild = require_guild(interaction)
            await self.bot.cooldowns.check(guild.id, interaction.user.id, "scavenge")
            result = await self.bot.scavenge.scavenge(guild.id, interaction.user.id, location)
            await self.bot.cooldowns.set(
                guild.id,
                interaction.user.id,
                "scavenge",
                config.SCAVENGE_COOLDOWN_SECONDS,
            )

            loc = result["location"]
            if result["empty"]:
                embed = success_embed(
                    f"Scavenge: {loc['name']}",
                    "You search thoroughly… and come up empty-handed.",
                )
            else:
                lines = [
                    f"**{info['name']}** ×{info['quantity']} `({info['rarity']})`"
                    for info in result["finds"].values()
                ]
                embed = success_embed(
                    f"Scavenge: {loc['name']}",
                    "You found:\n" + "\n".join(lines),
                )
                embed.set_footer(text=loc.get("description", ""))
            await interaction.response.send_message(embed=embed)
        except BotError as exc:
            await interaction.response.send_message(embed=error_embed(str(exc)), ephemeral=True)


async def setup(bot: commands.Bot) -> None:
    await bot.add_cog(Scavenge(bot))
