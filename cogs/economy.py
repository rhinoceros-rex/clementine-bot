"""Economy slash commands."""

from __future__ import annotations

import discord
from discord import app_commands
from discord.ext import commands

from utils.checks import owned_character_autocomplete, require_guild
from utils.embeds import BotError, currency_label, error_embed, success_embed


class Economy(commands.Cog):
    def __init__(self, bot: commands.Bot) -> None:
        self.bot = bot

    @app_commands.command(name="balance", description="Check a character's scraps balance")
    @app_commands.describe(character="Your registered character")
    @app_commands.autocomplete(character=owned_character_autocomplete)
    async def balance(self, interaction: discord.Interaction, character: str) -> None:
        try:
            guild = require_guild(interaction)
            char = await self.bot.characters.require_owned(
                guild.id, interaction.user.id, character, username=interaction.user.name
            )
            amount = await self.bot.economy.get_balance(int(char["id"]))
            embed = success_embed(
                "Balance",
                f"**{char['name']}** has **{currency_label(amount)}**.",
            )
            await interaction.response.send_message(embed=embed)
        except BotError as exc:
            await interaction.response.send_message(embed=error_embed(str(exc)), ephemeral=True)


async def setup(bot: commands.Bot) -> None:
    await bot.add_cog(Economy(bot))
