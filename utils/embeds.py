"""Shared exceptions and embed helpers."""

from __future__ import annotations

import discord

import config


class BotError(Exception):
    """User-facing error shown as an ephemeral embed."""


def format_duration(seconds: float) -> str:
    total = max(0, int(seconds))
    minutes, secs = divmod(total, 60)
    hours, minutes = divmod(minutes, 60)
    if hours:
        return f"{hours}h {minutes}m {secs}s"
    if minutes:
        return f"{minutes}m {secs}s"
    return f"{secs}s"


def success_embed(title: str, description: str = "") -> discord.Embed:
    return discord.Embed(
        title=title,
        description=description or None,
        color=config.EMBED_COLOR,
    )


def error_embed(message: str) -> discord.Embed:
    return discord.Embed(
        title="Error",
        description=message,
        color=config.EMBED_ERROR_COLOR,
    )


def currency_label(amount: int) -> str:
    name = config.CURRENCY_NAME
    return f"{amount:,} {name}"
