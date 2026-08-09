"""Shop slash commands."""

from __future__ import annotations

import discord
from discord import app_commands
from discord.ext import commands

from utils.checks import owned_character_autocomplete, require_guild, sync_player
from utils.embeds import BotError, currency_label, error_embed, success_embed


class Shop(commands.Cog):
    def __init__(self, bot: commands.Bot) -> None:
        self.bot = bot

    @app_commands.command(name="shop", description="Browse the shop")
    async def shop(self, interaction: discord.Interaction) -> None:
        try:
            guild = require_guild(interaction)
            await sync_player(self.bot.db, guild.id, interaction.user)
            await self.bot.shop.seed_default_shop(guild.id)
            listings = await self.bot.shop.list_listings(guild.id)
            embed = success_embed("Shop")
            if not listings:
                embed.description = "Nothing for sale. Ask an admin to stock the shelves."
            else:
                lines = []
                for row in listings:
                    stock = "∞" if int(row["stock"]) == -1 else str(row["stock"])
                    lines.append(
                        f"**{row['name']}** — {currency_label(int(row['price']))} "
                        f"(stock: {stock}) `{row['item_id']}`"
                    )
                embed.description = "\n".join(lines[:40])
            await interaction.response.send_message(embed=embed)
        except BotError as exc:
            await interaction.response.send_message(embed=error_embed(str(exc)), ephemeral=True)

    async def shop_item_autocomplete(
        self,
        interaction: discord.Interaction,
        current: str,
    ) -> list[app_commands.Choice[str]]:
        if interaction.guild is None:
            return []
        await self.bot.shop.seed_default_shop(interaction.guild.id)
        listings = await self.bot.shop.list_listings(interaction.guild.id)
        current_l = current.lower()
        choices: list[app_commands.Choice[str]] = []
        for row in listings:
            if current_l and current_l not in row["name"].lower() and current_l not in row["item_id"]:
                continue
            choices.append(
                app_commands.Choice(
                    name=f"{row['name']} — {currency_label(int(row['price']))}",
                    value=row["item_id"],
                )
            )
            if len(choices) >= 25:
                break
        return choices

    @app_commands.command(name="buy", description="Buy an item for a character")
    @app_commands.describe(
        character="Your registered character",
        item="Item to buy",
        quantity="How many (default 1)",
    )
    @app_commands.autocomplete(
        character=owned_character_autocomplete,
        item=shop_item_autocomplete,
    )
    async def buy(
        self,
        interaction: discord.Interaction,
        character: str,
        item: str,
        quantity: app_commands.Range[int, 1, 100] = 1,
    ) -> None:
        try:
            guild = require_guild(interaction)
            char = await self.bot.characters.require_owned(
                guild.id, interaction.user.id, character, username=interaction.user.name
            )
            result = await self.bot.shop.buy(guild.id, int(char["id"]), item, quantity)
            embed = success_embed(
                "Purchase complete",
                f"**{char['name']}** bought **{result['name']}** ×{result['quantity']} for "
                f"**{currency_label(result['total'])}**.\n"
                f"Balance: **{currency_label(result['balance'])}**.",
            )
            await interaction.response.send_message(embed=embed)
        except BotError as exc:
            await interaction.response.send_message(embed=error_embed(str(exc)), ephemeral=True)


async def setup(bot: commands.Bot) -> None:
    await bot.add_cog(Shop(bot))
