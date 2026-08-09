"""Character currency operations."""

from __future__ import annotations

import config
from db.database import Database
from utils.embeds import BotError, currency_label


class EconomyService:
    def __init__(self, db: Database) -> None:
        self.db = db

    async def get_balance(self, character_id: int) -> int:
        row = await self.db.fetchone(
            "SELECT scraps FROM characters WHERE id = ?",
            (character_id,),
        )
        if row is None:
            raise BotError("Character not found.")
        return int(row["scraps"])

    async def add_scraps(self, character_id: int, amount: int) -> int:
        if amount < 0:
            raise BotError("Amount must be non-negative.")
        await self.db.execute(
            "UPDATE characters SET scraps = scraps + ? WHERE id = ?",
            (amount, character_id),
        )
        await self.db.commit()
        return await self.get_balance(character_id)

    async def remove_scraps(
        self,
        character_id: int,
        amount: int,
        *,
        floor_zero: bool = False,
    ) -> int:
        if amount < 0:
            raise BotError("Amount must be non-negative.")
        current = await self.get_balance(character_id)
        if floor_zero:
            amount = min(amount, current)
        elif current < amount:
            raise BotError(
                f"Not enough {config.CURRENCY_NAME}. "
                f"Need {currency_label(amount)}, have {currency_label(current)}."
            )
        await self.db.execute(
            "UPDATE characters SET scraps = scraps - ? WHERE id = ?",
            (amount, character_id),
        )
        await self.db.commit()
        return await self.get_balance(character_id)

    async def set_balance(self, character_id: int, amount: int) -> int:
        if amount < 0:
            raise BotError("Balance cannot be negative.")
        await self.db.execute(
            "UPDATE characters SET scraps = ? WHERE id = ?",
            (amount, character_id),
        )
        await self.db.commit()
        return amount

    async def try_deduct(self, character_id: int, amount: int) -> None:
        """Deduct without committing — caller manages the transaction."""
        if amount < 0:
            raise BotError("Amount must be non-negative.")
        current = await self.get_balance(character_id)
        if current < amount:
            raise BotError(
                f"Not enough {config.CURRENCY_NAME}. Need {currency_label(amount)}."
            )
        await self.db.execute(
            "UPDATE characters SET scraps = scraps - ? WHERE id = ?",
            (amount, character_id),
        )
