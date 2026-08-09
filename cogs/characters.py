"""Character list / profile slash commands."""

from __future__ import annotations

import discord
from discord import app_commands
from discord.ext import commands

from utils.checks import guild_character_autocomplete, require_guild, sync_player
from utils.embeds import BotError, error_embed, success_embed


class Characters(commands.Cog):
    character = app_commands.Group(
        name="character",
        description="View RP characters",
    )

    def __init__(self, bot: commands.Bot) -> None:
        self.bot = bot

    @character.command(name="list", description="List registered characters")
    @app_commands.describe(user="Whose characters to list (defaults to you)")
    async def list_characters(
        self,
        interaction: discord.Interaction,
        user: discord.Member | None = None,
    ) -> None:
        try:
            guild = require_guild(interaction)
            target = user or interaction.user
            await sync_player(self.bot.db, guild.id, interaction.user)
            if target.id != interaction.user.id:
                await sync_player(self.bot.db, guild.id, target)
            rows = await self.bot.characters.list_owned(guild.id, target.id)
            embed = success_embed(f"{target.display_name}'s characters")
            if not rows:
                embed.description = "None yet. Ask an admin to `/admin register-character`."
            else:
                embed.description = "\n".join(
                    f"• **{row['name']}** — {int(row['scraps']):,} scraps" for row in rows
                )
            await interaction.response.send_message(embed=embed)
        except BotError as exc:
            await interaction.response.send_message(embed=error_embed(str(exc)), ephemeral=True)

    @character.command(name="profile", description="View a character's profile")
    @app_commands.describe(character="Character to view")
    @app_commands.autocomplete(character=guild_character_autocomplete)
    async def profile(self, interaction: discord.Interaction, character: str) -> None:
        try:
            guild = require_guild(interaction)
            await sync_player(self.bot.db, guild.id, interaction.user)
            char = await self.bot.characters.get_by_name(guild.id, character)
            embed = success_embed(
                f"{char['name']}",
                self.bot.characters.profile_lines(char),
            )
            await interaction.response.send_message(embed=embed)
        except BotError as exc:
            await interaction.response.send_message(embed=error_embed(str(exc)), ephemeral=True)


async def setup(bot: commands.Bot) -> None:
    await bot.add_cog(Characters(bot))
