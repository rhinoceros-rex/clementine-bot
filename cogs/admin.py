"""Admin slash command group."""

from __future__ import annotations

import discord
from discord import app_commands
from discord.ext import commands

from utils.checks import admin_check, guild_character_autocomplete, require_guild, sync_player
from utils.embeds import BotError, currency_label, error_embed, success_embed


class Admin(commands.Cog):
    admin = app_commands.Group(name="admin", description="Admin economy and shop tools")

    def __init__(self, bot: commands.Bot) -> None:
        self.bot = bot

    async def catalog_autocomplete(
        self,
        interaction: discord.Interaction,
        current: str,
    ) -> list[app_commands.Choice[str]]:
        if current:
            rows = await self.bot.inventory.search_items(current)
        else:
            rows = await self.bot.inventory.list_all_items()
        return [
            app_commands.Choice(name=f"{row['name']} ({row['item_id']})", value=row["item_id"])
            for row in rows[:25]
        ]

    async def shop_autocomplete(
        self,
        interaction: discord.Interaction,
        current: str,
    ) -> list[app_commands.Choice[str]]:
        if interaction.guild is None:
            return []
        listings = await self.bot.shop.list_listings(interaction.guild.id)
        current_l = current.lower()
        choices: list[app_commands.Choice[str]] = []
        for row in listings:
            if current_l and current_l not in row["name"].lower() and current_l not in row["item_id"]:
                continue
            choices.append(
                app_commands.Choice(name=row["name"], value=row["item_id"])
            )
            if len(choices) >= 25:
                break
        return choices

    @admin.command(
        name="register-character",
        description="Register a character for a Discord user",
    )
    @app_commands.describe(
        user="Discord user who will own the character",
        name="Character name (unique in this server)",
        strength="Strength (0-5)",
        dexterity="Dexterity (0-5)",
        constitution="Constitution (0-5)",
        intelligence="Intelligence (0-5)",
        wisdom="Wisdom (0-5)",
        charisma="Charisma (0-5)",
    )
    @admin_check()
    async def register_character(
        self,
        interaction: discord.Interaction,
        user: discord.Member,
        name: str,
        strength: app_commands.Range[int, 0, 5],
        dexterity: app_commands.Range[int, 0, 5],
        constitution: app_commands.Range[int, 0, 5],
        intelligence: app_commands.Range[int, 0, 5],
        wisdom: app_commands.Range[int, 0, 5],
        charisma: app_commands.Range[int, 0, 5],
    ) -> None:
        try:
            guild = require_guild(interaction)
            await sync_player(self.bot.db, guild.id, interaction.user)
            await sync_player(self.bot.db, guild.id, user)
            character = await self.bot.characters.register(
                guild.id,
                user.id,
                name,
                strength=strength,
                dexterity=dexterity,
                constitution=constitution,
                intelligence=intelligence,
                wisdom=wisdom,
                charisma=charisma,
                username=user.name,
            )
            embed = success_embed(
                "Character registered",
                f"**{character['name']}** registered for **{user.name}** "
                f"({user.mention}).\n\n"
                + self.bot.characters.profile_lines(character),
            )
            await interaction.response.send_message(embed=embed)
        except BotError as exc:
            await interaction.response.send_message(embed=error_embed(str(exc)), ephemeral=True)

    @admin.command(
        name="delete-character",
        description="Delete a registered character",
    )
    @app_commands.describe(name="Character to delete")
    @app_commands.autocomplete(name=guild_character_autocomplete)
    @admin_check()
    async def delete_character(
        self,
        interaction: discord.Interaction,
        name: str,
    ) -> None:
        try:
            guild = require_guild(interaction)
            character = await self.bot.characters.delete(guild.id, name)
            embed = success_embed(
                "Character deleted",
                f"**{character['name']}** and their inventory/balance were removed.",
            )
            await interaction.response.send_message(embed=embed)
        except BotError as exc:
            await interaction.response.send_message(embed=error_embed(str(exc)), ephemeral=True)

    @admin.command(name="set-status", description="Set a character's status")
    @app_commands.describe(character="Registered character", status="Condition / status effect")
    @app_commands.autocomplete(character=guild_character_autocomplete)
    @app_commands.choices(
        status=[
            app_commands.Choice(name="Healthy", value="healthy"),
            app_commands.Choice(name="Bruised", value="bruised"),
            app_commands.Choice(name="Minorly injured", value="minorly_injured"),
            app_commands.Choice(name="Injured", value="injured"),
            app_commands.Choice(name="Critically injured", value="critically_injured"),
            app_commands.Choice(name="Infected", value="infected"),
            app_commands.Choice(name="Dead", value="dead"),
        ]
    )
    @admin_check()
    async def set_status(
        self,
        interaction: discord.Interaction,
        character: str,
        status: app_commands.Choice[str],
    ) -> None:
        try:
            guild = require_guild(interaction)
            char = await self.bot.characters.set_status(guild.id, character, status.value)
            embed = success_embed(
                "Status updated",
                f"**{char['name']}** is now **{status.name}**.",
            )
            await interaction.response.send_message(embed=embed)
        except BotError as exc:
            await interaction.response.send_message(embed=error_embed(str(exc)), ephemeral=True)

    @admin.command(name="set-stats", description="Update a character's stats (0-5)")
    @app_commands.describe(
        character="Registered character",
        strength="Strength (0-5)",
        dexterity="Dexterity (0-5)",
        constitution="Constitution (0-5)",
        intelligence="Intelligence (0-5)",
        wisdom="Wisdom (0-5)",
        charisma="Charisma (0-5)",
    )
    @app_commands.autocomplete(character=guild_character_autocomplete)
    @admin_check()
    async def set_stats(
        self,
        interaction: discord.Interaction,
        character: str,
        strength: app_commands.Range[int, 0, 5] | None = None,
        dexterity: app_commands.Range[int, 0, 5] | None = None,
        constitution: app_commands.Range[int, 0, 5] | None = None,
        intelligence: app_commands.Range[int, 0, 5] | None = None,
        wisdom: app_commands.Range[int, 0, 5] | None = None,
        charisma: app_commands.Range[int, 0, 5] | None = None,
    ) -> None:
        try:
            guild = require_guild(interaction)
            char = await self.bot.characters.set_stats(
                guild.id,
                character,
                strength=strength,
                dexterity=dexterity,
                constitution=constitution,
                intelligence=intelligence,
                wisdom=wisdom,
                charisma=charisma,
            )
            embed = success_embed(
                "Stats updated",
                f"**{char['name']}**\n\n" + self.bot.characters.profile_lines(char),
            )
            await interaction.response.send_message(embed=embed)
        except BotError as exc:
            await interaction.response.send_message(embed=error_embed(str(exc)), ephemeral=True)

    @admin.command(name="give-money", description="Give scraps to a character")
    @app_commands.describe(character="Registered character", amount="Amount to give")
    @app_commands.autocomplete(character=guild_character_autocomplete)
    @admin_check()
    async def give_money(
        self,
        interaction: discord.Interaction,
        character: str,
        amount: app_commands.Range[int, 1, 1_000_000],
    ) -> None:
        try:
            guild = require_guild(interaction)
            char = await self.bot.characters.get_by_name(guild.id, character)
            balance = await self.bot.economy.add_scraps(int(char["id"]), amount)
            embed = success_embed(
                "Funds added",
                f"Gave **{currency_label(amount)}** to **{char['name']}**.\n"
                f"New balance: **{currency_label(balance)}**.",
            )
            await interaction.response.send_message(embed=embed)
        except BotError as exc:
            await interaction.response.send_message(embed=error_embed(str(exc)), ephemeral=True)

    @admin.command(name="take-money", description="Remove scraps from a character")
    @app_commands.describe(character="Registered character", amount="Amount to remove")
    @app_commands.autocomplete(character=guild_character_autocomplete)
    @admin_check()
    async def take_money(
        self,
        interaction: discord.Interaction,
        character: str,
        amount: app_commands.Range[int, 1, 1_000_000],
    ) -> None:
        try:
            guild = require_guild(interaction)
            char = await self.bot.characters.get_by_name(guild.id, character)
            balance = await self.bot.economy.remove_scraps(
                int(char["id"]), amount, floor_zero=True
            )
            embed = success_embed(
                "Funds removed",
                f"Took **{currency_label(amount)}** from **{char['name']}**.\n"
                f"New balance: **{currency_label(balance)}**.",
            )
            await interaction.response.send_message(embed=embed)
        except BotError as exc:
            await interaction.response.send_message(embed=error_embed(str(exc)), ephemeral=True)

    @admin.command(name="set-balance", description="Set a character's scraps balance")
    @app_commands.describe(character="Registered character", amount="Absolute balance")
    @app_commands.autocomplete(character=guild_character_autocomplete)
    @admin_check()
    async def set_balance(
        self,
        interaction: discord.Interaction,
        character: str,
        amount: app_commands.Range[int, 0, 1_000_000_000],
    ) -> None:
        try:
            guild = require_guild(interaction)
            char = await self.bot.characters.get_by_name(guild.id, character)
            balance = await self.bot.economy.set_balance(int(char["id"]), amount)
            embed = success_embed(
                "Balance set",
                f"**{char['name']}** now has **{currency_label(balance)}**.",
            )
            await interaction.response.send_message(embed=embed)
        except BotError as exc:
            await interaction.response.send_message(embed=error_embed(str(exc)), ephemeral=True)

    @admin.command(name="give-item", description="Give an item to a character")
    @app_commands.describe(
        character="Registered character",
        item="Item id",
        quantity="How many",
    )
    @app_commands.autocomplete(
        character=guild_character_autocomplete,
        item=catalog_autocomplete,
    )
    @admin_check()
    async def give_item(
        self,
        interaction: discord.Interaction,
        character: str,
        item: str,
        quantity: app_commands.Range[int, 1, 999] = 1,
    ) -> None:
        try:
            guild = require_guild(interaction)
            char = await self.bot.characters.get_by_name(guild.id, character)
            catalog = await self.bot.inventory.get_item(item)
            qty = await self.bot.inventory.add_item(int(char["id"]), item, quantity)
            embed = success_embed(
                "Item granted",
                f"Gave **{catalog['name']}** ×{quantity} to **{char['name']}** "
                f"(now ×{qty}).",
            )
            await interaction.response.send_message(embed=embed)
        except BotError as exc:
            await interaction.response.send_message(embed=error_embed(str(exc)), ephemeral=True)

    @admin.command(name="remove-item", description="Remove an item from a character")
    @app_commands.describe(
        character="Registered character",
        item="Item id",
        quantity="How many",
    )
    @app_commands.autocomplete(
        character=guild_character_autocomplete,
        item=catalog_autocomplete,
    )
    @admin_check()
    async def remove_item(
        self,
        interaction: discord.Interaction,
        character: str,
        item: str,
        quantity: app_commands.Range[int, 1, 999] = 1,
    ) -> None:
        try:
            guild = require_guild(interaction)
            char = await self.bot.characters.get_by_name(guild.id, character)
            catalog = await self.bot.inventory.get_item(item)
            remaining = await self.bot.inventory.remove_item(int(char["id"]), item, quantity)
            embed = success_embed(
                "Item removed",
                f"Removed **{catalog['name']}** ×{quantity} from **{char['name']}** "
                f"(remaining ×{remaining}).",
            )
            await interaction.response.send_message(embed=embed)
        except BotError as exc:
            await interaction.response.send_message(embed=error_embed(str(exc)), ephemeral=True)

    @admin.command(name="catalog-add", description="Add or update an item in the catalog")
    @app_commands.describe(
        item_id="Unique id (e.g. rope)",
        name="Display name",
        description="Short description",
        rarity="Item rarity",
        usable="Whether /use can consume it",
        effect="Effect key if usable (heal_minor, food, etc.)",
    )
    @app_commands.choices(
        rarity=[
            app_commands.Choice(name="common", value="common"),
            app_commands.Choice(name="uncommon", value="uncommon"),
            app_commands.Choice(name="rare", value="rare"),
            app_commands.Choice(name="epic", value="epic"),
            app_commands.Choice(name="legendary", value="legendary"),
        ]
    )
    @admin_check()
    async def catalog_add(
        self,
        interaction: discord.Interaction,
        item_id: str,
        name: str,
        description: str = "",
        rarity: app_commands.Choice[str] | None = None,
        usable: bool = False,
        effect: str = "",
    ) -> None:
        try:
            require_guild(interaction)
            rarity_value = rarity.value if rarity else "common"
            item = await self.bot.inventory.upsert_catalog_item(
                item_id=item_id,
                name=name,
                description=description,
                rarity=rarity_value,
                usable=usable,
                effect=effect,
            )
            usable_label = "yes" if int(item["usable"]) else "no"
            embed = success_embed(
                "Catalog updated",
                f"**{item['name']}** (`{item['item_id']}`) — {item['rarity']}, "
                f"usable: {usable_label}.\n"
                "Available immediately for shop-add / give-item.",
            )
            await interaction.response.send_message(embed=embed)
        except BotError as exc:
            await interaction.response.send_message(embed=error_embed(str(exc)), ephemeral=True)

    @admin.command(name="shop-add", description="Add or update a shop listing")
    @app_commands.describe(
        item="Catalog item",
        price="Price in scraps",
        stock="Stock amount (-1 = infinite)",
    )
    @app_commands.autocomplete(item=catalog_autocomplete)
    @admin_check()
    async def shop_add(
        self,
        interaction: discord.Interaction,
        item: str,
        price: app_commands.Range[int, 0, 1_000_000],
        stock: int = -1,
    ) -> None:
        try:
            guild = require_guild(interaction)
            catalog = await self.bot.inventory.get_item(item)
            await self.bot.shop.upsert_listing(guild.id, item, price, stock)
            stock_label = "∞" if stock == -1 else str(stock)
            embed = success_embed(
                "Shop updated",
                f"**{catalog['name']}** listed for **{currency_label(price)}** "
                f"(stock: {stock_label}).",
            )
            await interaction.response.send_message(embed=embed)
        except BotError as exc:
            await interaction.response.send_message(embed=error_embed(str(exc)), ephemeral=True)

    @admin.command(name="shop-remove", description="Remove an item from the shop")
    @app_commands.describe(item="Shop item")
    @app_commands.autocomplete(item=shop_autocomplete)
    @admin_check()
    async def shop_remove(self, interaction: discord.Interaction, item: str) -> None:
        try:
            guild = require_guild(interaction)
            listing = await self.bot.shop.get_listing(guild.id, item)
            await self.bot.shop.remove_listing(guild.id, item)
            name = listing["name"] if listing else item
            embed = success_embed("Shop updated", f"Removed **{name}** from the shop.")
            await interaction.response.send_message(embed=embed)
        except BotError as exc:
            await interaction.response.send_message(embed=error_embed(str(exc)), ephemeral=True)

    @admin.command(name="shop-set-price", description="Set a shop item's price")
    @app_commands.describe(item="Shop item", price="New price")
    @app_commands.autocomplete(item=shop_autocomplete)
    @admin_check()
    async def shop_set_price(
        self,
        interaction: discord.Interaction,
        item: str,
        price: app_commands.Range[int, 0, 1_000_000],
    ) -> None:
        try:
            guild = require_guild(interaction)
            await self.bot.shop.set_price(guild.id, item, price)
            listing = await self.bot.shop.get_listing(guild.id, item)
            embed = success_embed(
                "Price updated",
                f"**{listing['name']}** now costs **{currency_label(price)}**.",
            )
            await interaction.response.send_message(embed=embed)
        except BotError as exc:
            await interaction.response.send_message(embed=error_embed(str(exc)), ephemeral=True)

    @admin.command(name="shop-set-stock", description="Set a shop item's stock (-1 = infinite)")
    @app_commands.describe(item="Shop item", stock="New stock")
    @app_commands.autocomplete(item=shop_autocomplete)
    @admin_check()
    async def shop_set_stock(
        self,
        interaction: discord.Interaction,
        item: str,
        stock: int,
    ) -> None:
        try:
            guild = require_guild(interaction)
            await self.bot.shop.set_stock(guild.id, item, stock)
            listing = await self.bot.shop.get_listing(guild.id, item)
            stock_label = "∞" if stock == -1 else str(stock)
            embed = success_embed(
                "Stock updated",
                f"**{listing['name']}** stock set to **{stock_label}**.",
            )
            await interaction.response.send_message(embed=embed)
        except BotError as exc:
            await interaction.response.send_message(embed=error_embed(str(exc)), ephemeral=True)

    async def cog_app_command_error(
        self,
        interaction: discord.Interaction,
        error: app_commands.AppCommandError,
    ) -> None:
        if isinstance(error, app_commands.CheckFailure):
            msg = str(error) or "You don't have permission to use this command."
            if interaction.response.is_done():
                await interaction.followup.send(embed=error_embed(msg), ephemeral=True)
            else:
                await interaction.response.send_message(embed=error_embed(msg), ephemeral=True)
            return
        raise error


async def setup(bot: commands.Bot) -> None:
    await bot.add_cog(Admin(bot))
