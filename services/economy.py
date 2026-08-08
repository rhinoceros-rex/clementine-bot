"""Player currency operations."""

from __future__ import annotations

import config
from db.database import Database
from utils.embeds import BotError, currency_label


class EconomyService:
    def __init__(self, db: Database) -> None:
        self.db = db

    async def get_balance(self, guild_id: int, user_id: int) -> int:
        player = await self.db.ensure_player(guild_id, user_id)
        return int(player["scraps"])

    async def add_scraps(self, guild_id: int, user_id: int, amount: int) -> int:
        if amount < 0:
            raise BotError("Amount must be non-negative.")
        await self.db.ensure_player(guild_id, user_id)
        await self.db.execute(
            """
            UPDATE players SET scraps = scraps + ?
            WHERE guild_id = ? AND user_id = ?
            """,
            (amount, guild_id, user_id),
        )
        await self.db.commit()
        return await self.get_balance(guild_id, user_id)

    async def remove_scraps(
        self,
        guild_id: int,
        user_id: int,
        amount: int,
        *,
        floor_zero: bool = False,
    ) -> int:
        if amount < 0:
            raise BotError("Amount must be non-negative.")
        await self.db.ensure_player(guild_id, user_id)
        row = await self.db.fetchone(
            "SELECT scraps FROM players WHERE guild_id = ? AND user_id = ?",
            (guild_id, user_id),
        )
        assert row is not None
        current = int(row["scraps"])
        if floor_zero:
            amount = min(amount, current)
        elif current < amount:
            raise BotError(
                f"Not enough {config.CURRENCY_NAME}. "
                f"Need {currency_label(amount)}, have {currency_label(current)}."
            )
        await self.db.execute(
            """
            UPDATE players SET scraps = scraps - ?
            WHERE guild_id = ? AND user_id = ?
            """,
            (amount, guild_id, user_id),
        )
        await self.db.commit()
        return await self.get_balance(guild_id, user_id)

    async def set_balance(self, guild_id: int, user_id: int, amount: int) -> int:
        if amount < 0:
            raise BotError("Balance cannot be negative.")
        await self.db.ensure_player(guild_id, user_id)
        await self.db.execute(
            """
            UPDATE players SET scraps = ?
            WHERE guild_id = ? AND user_id = ?
            """,
            (amount, guild_id, user_id),
        )
        await self.db.commit()
        return amount

    async def try_deduct(self, guild_id: int, user_id: int, amount: int) -> None:
        """Deduct without committing — caller manages the transaction."""
        if amount < 0:
            raise BotError("Amount must be non-negative.")
        await self.db.ensure_player(guild_id, user_id)
        row = await self.db.fetchone(
            "SELECT scraps FROM players WHERE guild_id = ? AND user_id = ?",
            (guild_id, user_id),
        )
        assert row is not None
        if int(row["scraps"]) < amount:
            raise BotError(
                f"Not enough {config.CURRENCY_NAME}. Need {currency_label(amount)}."
            )
        await self.db.execute(
            """
            UPDATE players SET scraps = scraps - ?
            WHERE guild_id = ? AND user_id = ?
            """,
            (amount, guild_id, user_id),
        )
