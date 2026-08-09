"""Reply with a random Clementine quote when the bot is mentioned."""

from __future__ import annotations

import json
import logging
import random
from pathlib import Path

import discord
from discord.ext import commands

import config

log = logging.getLogger("clementine-bot.mentions")


class Mentions(commands.Cog):
    def __init__(self, bot: commands.Bot) -> None:
        self.bot = bot
        self._quotes = self._load_quotes()

    def _load_quotes(self) -> list[str]:
        path = Path(config.DATA_DIR) / "quotes.json"
        if not path.exists():
            return ["Hey. I'm still here."]
        raw = json.loads(path.read_text(encoding="utf-8"))
        quotes = [str(q).strip() for q in raw if str(q).strip()]
        return quotes or ["Hey. I'm still here."]

    def _is_mentioned(self, message: discord.Message) -> bool:
        if self.bot.user is None:
            return False
        bot_id = self.bot.user.id
        if any(user.id == bot_id for user in message.mentions):
            return True
        # Fallback if mentions payload is incomplete but content still pings the bot
        content = message.content or ""
        return f"<@{bot_id}>" in content or f"<@!{bot_id}>" in content

    @commands.Cog.listener()
    async def on_message(self, message: discord.Message) -> None:
        if message.author.bot or self.bot.user is None:
            return
        if not self._is_mentioned(message):
            return

        quote = random.choice(self._quotes)
        try:
            await message.reply(quote, mention_author=False)
        except discord.HTTPException as exc:
            log.warning(
                "Reply failed in #%s for %s (%s): %s — falling back to send",
                getattr(message.channel, "name", message.channel.id),
                message.author,
                message.author.id,
                exc,
            )
            try:
                await message.channel.send(quote)
            except discord.Forbidden:
                log.warning(
                    "Cannot send messages in channel %s (missing Send Messages?)",
                    message.channel.id,
                )
            except discord.HTTPException as send_exc:
                log.warning("Fallback send failed: %s", send_exc)


async def setup(bot: commands.Bot) -> None:
    await bot.add_cog(Mentions(bot))
