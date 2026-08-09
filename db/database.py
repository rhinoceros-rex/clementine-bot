"""SQLite database access for Clementine Bot."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import aiosqlite

import config

NEW_INVENTORY_SQL = """
CREATE TABLE IF NOT EXISTS inventory (
    character_id INTEGER NOT NULL,
    item_id TEXT NOT NULL,
    quantity INTEGER NOT NULL DEFAULT 0 CHECK (quantity >= 0),
    PRIMARY KEY (character_id, item_id),
    FOREIGN KEY (character_id) REFERENCES characters(id) ON DELETE CASCADE,
    FOREIGN KEY (item_id) REFERENCES items(item_id)
);
"""

NEW_COOLDOWNS_SQL = """
CREATE TABLE IF NOT EXISTS cooldowns (
    character_id INTEGER NOT NULL,
    command_key TEXT NOT NULL,
    expires_at REAL NOT NULL,
    PRIMARY KEY (character_id, command_key),
    FOREIGN KEY (character_id) REFERENCES characters(id) ON DELETE CASCADE
);
"""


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
        await self._migrate_from_user_scoped()
        await self._migrate_character_profile()
        await self._backfill_players()
        await self.conn.commit()

    async def _table_exists(self, name: str) -> bool:
        row = await self.fetchone(
            "SELECT 1 FROM sqlite_master WHERE type = 'table' AND name = ?",
            (name,),
        )
        return row is not None

    async def _columns(self, table: str) -> set[str]:
        if not await self._table_exists(table):
            return set()
        return {row["name"] for row in await self.fetchall(f"PRAGMA table_info({table})")}

    async def _migrate_from_user_scoped(self) -> None:
        """Convert legacy per-user economy tables into per-character tables."""
        player_cols = await self._columns("players")
        inv_cols = await self._columns("inventory")
        cd_cols = await self._columns("cooldowns")

        # Legacy players had scraps; identity-only players do not.
        needs_players = "scraps" in player_cols
        needs_inventory = "user_id" in inv_cols
        needs_cooldowns = "user_id" in cd_cols
        if not (needs_players or needs_inventory or needs_cooldowns):
            return

        legacy_players = (
            await self.fetchall("SELECT * FROM players") if needs_players else []
        )
        legacy_inventory = (
            await self.fetchall("SELECT * FROM inventory") if needs_inventory else []
        )
        legacy_cooldowns = (
            await self.fetchall("SELECT * FROM cooldowns") if needs_cooldowns else []
        )

        if needs_players:
            await self.conn.execute("ALTER TABLE players RENAME TO players_legacy")
            await self.conn.executescript(
                """
                CREATE TABLE IF NOT EXISTS players (
                    guild_id INTEGER NOT NULL,
                    user_id INTEGER NOT NULL,
                    username TEXT NOT NULL DEFAULT '',
                    created_at TEXT NOT NULL DEFAULT (datetime('now')),
                    PRIMARY KEY (guild_id, user_id)
                );
                """
            )
        if needs_inventory:
            await self.conn.execute("ALTER TABLE inventory RENAME TO inventory_legacy")
            await self.conn.executescript(NEW_INVENTORY_SQL)
        if needs_cooldowns:
            await self.conn.execute("ALTER TABLE cooldowns RENAME TO cooldowns_legacy")
            await self.conn.executescript(NEW_COOLDOWNS_SQL)

        char_map: dict[tuple[int, int], int] = {}

        for player in legacy_players:
            guild_id = int(player["guild_id"])
            user_id = int(player["user_id"])
            username = ""
            if "username" in player.keys():
                username = str(player["username"] or "")
            scraps = int(player["scraps"])
            base_name = username.strip() or f"Survivor-{user_id}"
            name = base_name
            name_lower = name.lower()
            suffix = 2
            while True:
                existing = await self.fetchone(
                    "SELECT id FROM characters WHERE guild_id = ? AND name_lower = ?",
                    (guild_id, name_lower),
                )
                if existing is None:
                    break
                name = f"{base_name}-{suffix}"
                name_lower = name.lower()
                suffix += 1

            cursor = await self.conn.execute(
                """
                INSERT INTO characters (guild_id, owner_user_id, name, name_lower, scraps)
                VALUES (?, ?, ?, ?, ?)
                """,
                (guild_id, user_id, name, name_lower, scraps),
            )
            character_id = int(cursor.lastrowid)
            char_map[(guild_id, user_id)] = character_id

            await self.conn.execute(
                """
                INSERT INTO players (guild_id, user_id, username)
                VALUES (?, ?, ?)
                ON CONFLICT(guild_id, user_id) DO UPDATE SET
                    username = CASE
                        WHEN excluded.username != '' THEN excluded.username
                        ELSE players.username
                    END
                """,
                (guild_id, user_id, username),
            )

        for row in legacy_inventory:
            key = (int(row["guild_id"]), int(row["user_id"]))
            if key not in char_map:
                char_map[key] = await self._create_placeholder_character(*key)

        for row in legacy_cooldowns:
            key = (int(row["guild_id"]), int(row["user_id"]))
            if key not in char_map:
                char_map[key] = await self._create_placeholder_character(*key)

        for row in legacy_inventory:
            key = (int(row["guild_id"]), int(row["user_id"]))
            character_id = char_map[key]
            qty = int(row["quantity"])
            if qty <= 0:
                continue
            await self.conn.execute(
                """
                INSERT INTO inventory (character_id, item_id, quantity)
                VALUES (?, ?, ?)
                ON CONFLICT(character_id, item_id) DO UPDATE SET
                    quantity = quantity + excluded.quantity
                """,
                (character_id, row["item_id"], qty),
            )

        for row in legacy_cooldowns:
            key = (int(row["guild_id"]), int(row["user_id"]))
            character_id = char_map[key]
            await self.conn.execute(
                """
                INSERT INTO cooldowns (character_id, command_key, expires_at)
                VALUES (?, ?, ?)
                ON CONFLICT(character_id, command_key) DO UPDATE SET
                    expires_at = excluded.expires_at
                """,
                (character_id, row["command_key"], float(row["expires_at"])),
            )

    async def _migrate_character_profile(self) -> None:
        """Add DnD stats + status columns to existing characters tables."""
        cols = await self._columns("characters")
        if not cols:
            return
        additions = {
            "strength": "INTEGER NOT NULL DEFAULT 0",
            "dexterity": "INTEGER NOT NULL DEFAULT 0",
            "constitution": "INTEGER NOT NULL DEFAULT 0",
            "intelligence": "INTEGER NOT NULL DEFAULT 0",
            "wisdom": "INTEGER NOT NULL DEFAULT 0",
            "charisma": "INTEGER NOT NULL DEFAULT 0",
            "status": "TEXT NOT NULL DEFAULT 'healthy'",
        }
        for column, typedef in additions.items():
            if column not in cols:
                await self.conn.execute(
                    f"ALTER TABLE characters ADD COLUMN {column} {typedef}"
                )
        # Clamp legacy DnD-scale scores into 0–5
        await self.conn.execute(
            """
            UPDATE characters SET
                strength = MIN(5, MAX(0, strength)),
                dexterity = MIN(5, MAX(0, dexterity)),
                constitution = MIN(5, MAX(0, constitution)),
                intelligence = MIN(5, MAX(0, intelligence)),
                wisdom = MIN(5, MAX(0, wisdom)),
                charisma = MIN(5, MAX(0, charisma))
            """
        )

    async def _backfill_players(self) -> None:
        """Ensure every character owner and legacy player has a players row."""
        if await self._table_exists("players_legacy"):
            rows = await self.fetchall("SELECT * FROM players_legacy")
            for row in rows:
                username = ""
                try:
                    username = str(row["username"] or "")
                except (IndexError, KeyError):
                    username = ""
                await self.conn.execute(
                    """
                    INSERT INTO players (guild_id, user_id, username)
                    VALUES (?, ?, ?)
                    ON CONFLICT(guild_id, user_id) DO UPDATE SET
                        username = CASE
                            WHEN excluded.username != '' THEN excluded.username
                            ELSE players.username
                        END
                    """,
                    (int(row["guild_id"]), int(row["user_id"]), username),
                )

        owners = await self.fetchall(
            "SELECT DISTINCT guild_id, owner_user_id FROM characters"
        )
        for row in owners:
            await self.conn.execute(
                """
                INSERT INTO players (guild_id, user_id, username)
                VALUES (?, ?, '')
                ON CONFLICT(guild_id, user_id) DO NOTHING
                """,
                (int(row["guild_id"]), int(row["owner_user_id"])),
            )

    async def ensure_player(
        self,
        guild_id: int,
        user_id: int,
        username: str | None = None,
    ) -> aiosqlite.Row:
        name = (username or "").strip()
        await self.conn.execute(
            """
            INSERT INTO players (guild_id, user_id, username)
            VALUES (?, ?, ?)
            ON CONFLICT(guild_id, user_id) DO UPDATE SET
                username = CASE
                    WHEN excluded.username != '' THEN excluded.username
                    ELSE players.username
                END
            """,
            (guild_id, user_id, name),
        )
        await self.conn.commit()
        row = await self.fetchone(
            "SELECT * FROM players WHERE guild_id = ? AND user_id = ?",
            (guild_id, user_id),
        )
        assert row is not None
        return row

    async def _create_placeholder_character(self, guild_id: int, user_id: int) -> int:
        name = f"Survivor-{user_id}"
        name_lower = name.lower()
        suffix = 2
        while True:
            existing = await self.fetchone(
                "SELECT id FROM characters WHERE guild_id = ? AND name_lower = ?",
                (guild_id, name_lower),
            )
            if existing is None:
                break
            name = f"Survivor-{user_id}-{suffix}"
            name_lower = name.lower()
            suffix += 1
        cursor = await self.conn.execute(
            """
            INSERT INTO characters (guild_id, owner_user_id, name, name_lower, scraps)
            VALUES (?, ?, ?, ?, 0)
            """,
            (guild_id, user_id, name, name_lower),
        )
        return int(cursor.lastrowid)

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
