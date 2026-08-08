"""SQLite database access for Clementine Bot."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import aiosqlite

import config


class Database:
    def __init__(self, path: Path | None = None) -> None:
        self.path = path or config.DB_PATH
        self._conn: aiosqlite.Connection | None = None

    @property
    def conn(self) -> aiosqlite.Connection:
        if self._conn is None:
            raise RuntimeError("Database is not connected. Call connect() first.")
        return self._conn

    async def connect(self) -> None:
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self._conn = await aiosqlite.connect(self.path)
        self._conn.row_factory = aiosqlite.Row
        await self._conn.execute("PRAGMA foreign_keys = ON")
        await self._conn.execute("PRAGMA journal_mode = WAL")
        await self._run_schema()
        await self.seed_items()

    async def close(self) -> None:
        if self._conn is not None:
            await self._conn.close()
            self._conn = None

    async def _run_schema(self) -> None:
        schema = config.SCHEMA_PATH.read_text(encoding="utf-8")
        await self.conn.executescript(schema)
        await self.conn.commit()

    async def seed_items(self) -> None:
        """Insert catalog items from JSON; update existing rows; prune removed ids."""
        if not config.ITEMS_PATH.exists():
            return

        raw = json.loads(config.ITEMS_PATH.read_text(encoding="utf-8"))
        keep_ids = [item["id"] for item in raw]
        for item in raw:
            await self.conn.execute(
                """
                INSERT INTO items (item_id, name, description, rarity, usable, effect)
                VALUES (?, ?, ?, ?, ?, ?)
                ON CONFLICT(item_id) DO UPDATE SET
                    name = excluded.name,
                    description = excluded.description,
                    rarity = excluded.rarity,
                    usable = excluded.usable,
                    effect = excluded.effect
                """,
                (
                    item["id"],
                    item["name"],
                    item.get("description", ""),
                    item.get("rarity", "common"),
                    1 if item.get("usable") else 0,
                    item.get("effect", ""),
                ),
            )

        if keep_ids:
            placeholders = ",".join("?" * len(keep_ids))
            params = tuple(keep_ids)
            await self.conn.execute(
                f"DELETE FROM shop_listings WHERE item_id NOT IN ({placeholders})",
                params,
            )
            await self.conn.execute(
                f"DELETE FROM inventory WHERE item_id NOT IN ({placeholders})",
                params,
            )
            await self.conn.execute(
                f"DELETE FROM items WHERE item_id NOT IN ({placeholders})",
                params,
            )

        await self.conn.commit()

    async def ensure_player(self, guild_id: int, user_id: int) -> aiosqlite.Row:
        await self.conn.execute(
            """
            INSERT INTO players (guild_id, user_id, scraps)
            VALUES (?, ?, 0)
            ON CONFLICT(guild_id, user_id) DO NOTHING
            """,
            (guild_id, user_id),
        )
        await self.conn.commit()
        row = await self.fetchone(
            "SELECT * FROM players WHERE guild_id = ? AND user_id = ?",
            (guild_id, user_id),
        )
        assert row is not None
        return row

    async def execute(self, sql: str, params: tuple[Any, ...] = ()) -> aiosqlite.Cursor:
        return await self.conn.execute(sql, params)

    async def executemany(self, sql: str, params_seq: list[tuple[Any, ...]]) -> aiosqlite.Cursor:
        return await self.conn.executemany(sql, params_seq)

    async def commit(self) -> None:
        await self.conn.commit()

    async def fetchone(self, sql: str, params: tuple[Any, ...] = ()) -> aiosqlite.Row | None:
        async with self.conn.execute(sql, params) as cursor:
            return await cursor.fetchone()

    async def fetchall(self, sql: str, params: tuple[Any, ...] = ()) -> list[aiosqlite.Row]:
        async with self.conn.execute(sql, params) as cursor:
            rows = await cursor.fetchall()
            return list(rows)
