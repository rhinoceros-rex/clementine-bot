"""Shared autocomplete helpers and admin checks."""

from __future__ import annotations

import discord
from discord import app_commands

from db.database import Database
from utils.embeds import BotError


def require_guild(interaction: discord.Interaction) -> discord.Guild:
    if interaction.guild is None:
        raise BotError("This command can only be used in a server.")
    return interaction.guild


async def sync_player(db: Database, guild_id: int, user: discord.abc.User) -> None:
    """Upsert Discord user identity into players (user_id + username)."""
    await db.ensure_player(guild_id, user.id, user.name)


def is_admin(interaction: discord.Interaction) -> bool:
    if interaction.guild is None or not isinstance(interaction.user, discord.Member):
        return False
    perms = interaction.user.guild_permissions
    return perms.manage_guild or perms.administrator


def admin_check():
    async def predicate(interaction: discord.Interaction) -> bool:
        if not is_admin(interaction):
            raise app_commands.CheckFailure("You need **Manage Server** to use this command.")
        return True

    return app_commands.check(predicate)


async def owned_character_autocomplete(
    interaction: discord.Interaction,
    current: str,
) -> list[app_commands.Choice[str]]:
    if interaction.guild is None or not hasattr(interaction.client, "characters"):
        return []
    rows = await interaction.client.characters.search_owned(
        interaction.guild.id, interaction.user.id, current
    )
    return [app_commands.Choice(name=row["name"], value=row["name"]) for row in rows[:25]]


async def guild_character_autocomplete(
    interaction: discord.Interaction,
    current: str,
) -> list[app_commands.Choice[str]]:
    if interaction.guild is None or not hasattr(interaction.client, "characters"):
        return []
    rows = await interaction.client.characters.search_guild(interaction.guild.id, current)
    return [app_commands.Choice(name=row["name"], value=row["name"]) for row in rows[:25]]
