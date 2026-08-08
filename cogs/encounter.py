"""Encounter slash commands."""

from __future__ import annotations

import discord
from discord import app_commands
from discord.ext import commands

import config
from utils.checks import require_guild
from utils.embeds import BotError, error_embed, success_embed


class Encounter(commands.Cog):
    def __init__(self, bot: commands.Bot) -> None:
        self.bot = bot

    @app_commands.command(name="encounter", description="Roll a random zombie encounter")
    async def encounter(self, interaction: discord.Interaction) -> None:
        try:
            guild = require_guild(interaction)
            await self.bot.cooldowns.check(guild.id, interaction.user.id, "encounter")
            result = self.bot.encounter.roll_encounter()
            await self.bot.cooldowns.set(
                guild.id,
                interaction.user.id,
                "encounter",
                config.ENCOUNTER_COOLDOWN_SECONDS,
            )

            if result["empty"]:
                embed = success_embed(
                    "Encounter",
                    "The area is quiet. No infected in sight… for now.",
                )
            else:
                lines = []
                for g in result["groups"]:
                    line = f"**{g['name']}** ×{g['count']} `({g['rarity']})`"
                    if g.get("description"):
                        line += f"\n*{g['description']}*"
                    lines.append(line)
                embed = success_embed(
                    f"Encounter: {result['total']} infected",
                    "\n".join(lines),
                )
            await interaction.response.send_message(embed=embed)
        except BotError as exc:
            await interaction.response.send_message(embed=error_embed(str(exc)), ephemeral=True)


async def setup(bot: commands.Bot) -> None:
    await bot.add_cog(Encounter(bot))
