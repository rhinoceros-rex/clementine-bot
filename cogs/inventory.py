"""Inventory slash commands."""

from __future__ import annotations

import discord
from discord import app_commands
from discord.ext import commands

from utils.checks import owned_character_autocomplete, require_guild
from utils.embeds import BotError, error_embed, success_embed


class Inventory(commands.Cog):
    def __init__(self, bot: commands.Bot) -> None:
        self.bot = bot

    @app_commands.command(name="inventory", description="View a character's inventory")
    @app_commands.describe(character="Your registered character")
    @app_commands.autocomplete(character=owned_character_autocomplete)
    async def inventory(self, interaction: discord.Interaction, character: str) -> None:
        try:
            guild = require_guild(interaction)
            char = await self.bot.characters.require_owned(
                guild.id, interaction.user.id, character, username=interaction.user.name
            )
            rows = await self.bot.inventory.get_inventory(int(char["id"]))
            embed = success_embed(f"{char['name']}'s Inventory")
            if not rows:
                embed.description = "Empty. Go scavenge or hit the shop."
            else:
                lines = [
                    f"**{row['name']}** ×{row['quantity']} `({row['rarity']})`"
                    for row in rows
                ]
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
        # Prefer the character option already chosen in this command
        character_name = None
        if interaction.namespace is not None:
            character_name = getattr(interaction.namespace, "character", None)
        if not character_name:
            return []
        try:
            char = await self.bot.characters.require_owned(
                interaction.guild.id, interaction.user.id, character_name
            )
        except BotError:
            return []
        rows = await self.bot.inventory.get_inventory(int(char["id"]))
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

    @app_commands.command(name="use", description="Use a usable item from a character's inventory")
    @app_commands.describe(character="Your registered character", item="Item to use")
    @app_commands.autocomplete(
        character=owned_character_autocomplete,
        item=item_autocomplete,
    )
    async def use(
        self,
        interaction: discord.Interaction,
        character: str,
        item: str,
    ) -> None:
        try:
            guild = require_guild(interaction)
            char = await self.bot.characters.require_owned(
                guild.id, interaction.user.id, character, username=interaction.user.name
            )
            result = await self.bot.inventory.use_item(int(char["id"]), item)
            embed = success_embed(
                f"{char['name']} used {result['name']}",
                result["message"],
            )
            await interaction.response.send_message(embed=embed)
        except BotError as exc:
            await interaction.response.send_message(embed=error_embed(str(exc)), ephemeral=True)


async def setup(bot: commands.Bot) -> None:
    await bot.add_cog(Inventory(bot))
