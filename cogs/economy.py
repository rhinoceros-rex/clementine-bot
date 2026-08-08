"""Economy slash commands."""

from __future__ import annotations

import discord
from discord import app_commands
from discord.ext import commands

from utils.checks import require_guild
from utils.embeds import BotError, currency_label, error_embed, success_embed


class Economy(commands.Cog):
    def __init__(self, bot: commands.Bot) -> None:
        self.bot = bot

    @app_commands.command(name="balance", description="Check your scraps balance")
    @app_commands.describe(user="Whose balance to check (defaults to you)")
    async def balance(
        self,
        interaction: discord.Interaction,
        user: discord.Member | None = None,
    ) -> None:
        try:
            guild = require_guild(interaction)
            target = user or interaction.user
            amount = await self.bot.economy.get_balance(guild.id, target.id)
            embed = success_embed(
                "Balance",
                f"**{target.display_name}** has **{currency_label(amount)}**.",
            )
            await interaction.response.send_message(embed=embed)
        except BotError as exc:
            await interaction.response.send_message(embed=error_embed(str(exc)), ephemeral=True)


async def setup(bot: commands.Bot) -> None:
    await bot.add_cog(Economy(bot))
