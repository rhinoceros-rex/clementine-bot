"""Shared autocomplete helpers and admin checks."""

from __future__ import annotations

import discord
from discord import app_commands

from utils.embeds import BotError


def require_guild(interaction: discord.Interaction) -> discord.Guild:
    if interaction.guild is None:
        raise BotError("This command can only be used in a server.")
    return interaction.guild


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
