"""Inventory slash commands."""

from __future__ import annotations

import discord
from discord import app_commands
from discord.ext import commands

from utils.checks import require_guild
from utils.embeds import BotError, error_embed, success_embed


class Inventory(commands.Cog):
    def __init__(self, bot: commands.Bot) -> None:
        self.bot = bot

    @app_commands.command(name="inventory", description="View your inventory")
    @app_commands.describe(user="Whose inventory to view (defaults to you)")
    async def inventory(
        self,
        interaction: discord.Interaction,
        user: discord.Member | None = None,
    ) -> None:
        try:
            guild = require_guild(interaction)
            target = user or interaction.user
            rows = await self.bot.inventory.get_inventory(guild.id, target.id)
            embed = success_embed(f"{target.display_name}'s Inventory")
            if not rows:
                embed.description = "Empty. Go scavenge or hit the shop."
            else:
                lines = [
                    f"**{row['name']}** ×{row['quantity']} `({row['rarity']})`"
                    for row in rows
                ]
                # Keep under Discord field limits
                chunk = "\n".join(lines[:40])
                if len(lines) > 40:
                    chunk += f"\n…and {len(lines) - 40} more"
                embed.description = chunk
            await interaction.response.send_message(embed=embed)
        except BotError as exc:
            await interaction.response.send_message(embed=error_embed(str(exc)), ephemeral=True)

    async def item_autocomplete(
        self,
        interaction: discord.Interaction,
        current: str,
    ) -> list[app_commands.Choice[str]]:
        if interaction.guild is None:
            return []
        rows = await self.bot.inventory.get_inventory(interaction.guild.id, interaction.user.id)
        current_l = current.lower()
        choices: list[app_commands.Choice[str]] = []
        for row in rows:
            if current_l and current_l not in row["name"].lower() and current_l not in row["item_id"]:
                continue
            if not int(row["usable"]):
                continue
            choices.append(
                app_commands.Choice(
                    name=f"{row['name']} (×{row['quantity']})",
                    value=row["item_id"],
                )
            )
            if len(choices) >= 25:
                break
        return choices

    @app_commands.command(name="use", description="Use a usable item from your inventory")
    @app_commands.describe(item="Item to use")
    @app_commands.autocomplete(item=item_autocomplete)
    async def use(self, interaction: discord.Interaction, item: str) -> None:
        try:
            guild = require_guild(interaction)
            result = await self.bot.inventory.use_item(guild.id, interaction.user.id, item)
            embed = success_embed(
                f"Used {result['name']}",
                result["message"],
            )
            await interaction.response.send_message(embed=embed)
        except BotError as exc:
            await interaction.response.send_message(embed=error_embed(str(exc)), ephemeral=True)


async def setup(bot: commands.Bot) -> None:
    await bot.add_cog(Inventory(bot))
