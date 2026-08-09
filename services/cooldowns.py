"""Cooldown tracking backed by SQLite (character-scoped)."""

from __future__ import annotations

import time

from db.database import Database
from utils.embeds import BotError, format_duration


class CooldownService:
    def __init__(self, db: Database) -> None:
        self.db = db

    async def check(self, character_id: int, command_key: str) -> None:
        row = await self.db.fetchone(
            """
            SELECT expires_at FROM cooldowns
            WHERE character_id = ? AND command_key = ?
            """,
            (character_id, command_key),
        )
        if row is None:
            return
        remaining = float(row["expires_at"]) - time.time()
        if remaining > 0:
            raise BotError(f"On cooldown: **{format_duration(remaining)}** remaining.")

    async def set(
        self,
        character_id: int,
        command_key: str,
        duration_seconds: int,
    ) -> None:
        expires_at = time.time() + duration_seconds
        await self.db.execute(
            """
            INSERT INTO cooldowns (character_id, command_key, expires_at)
            VALUES (?, ?, ?)
            ON CONFLICT(character_id, command_key) DO UPDATE SET
                expires_at = excluded.expires_at
            """,
            (character_id, command_key, expires_at),
        )
        await self.db.commit()
