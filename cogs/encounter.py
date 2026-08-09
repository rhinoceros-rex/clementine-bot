"""Encounter slash commands."""

from __future__ import annotations

import discord
from discord import app_commands
from discord.ext import commands

import config
from utils.checks import owned_character_autocomplete, require_guild
from utils.embeds import BotError, error_embed, success_embed


class Encounter(commands.Cog):
    def __init__(self, bot: commands.Bot) -> None:
        self.bot = bot

    @app_commands.command(name="encounter", description="Roll a random zombie encounter")
    @app_commands.describe(character="Your registered character")
    @app_commands.autocomplete(character=owned_character_autocomplete)
    async def encounter(self, interaction: discord.Interaction, character: str) -> None:
        try:
            guild = require_guild(interaction)
            char = await self.bot.characters.require_owned(
                guild.id, interaction.user.id, character, username=interaction.user.name
            )
            character_id = int(char["id"])
            await self.bot.cooldowns.check(character_id, "encounter")
            result = self.bot.encounter.roll_encounter()
            await self.bot.cooldowns.set(
                character_id,
                "encounter",
                config.ENCOUNTER_COOLDOWN_SECONDS,
            )

            if result["empty"]:
                embed = success_embed(
                    "Encounter",
                    f"**{char['name']}** finds the area quiet. No infected in sight… for now.",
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
                    f"**{char['name']}** runs into:\n" + "\n".join(lines),
                )
            await interaction.response.send_message(embed=embed)
        except BotError as exc:
            await interaction.response.send_message(embed=error_embed(str(exc)), ephemeral=True)


async def setup(bot: commands.Bot) -> None:
    await bot.add_cog(Encounter(bot))
