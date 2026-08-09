"""Character registration, profile, and lookup."""

from __future__ import annotations

import re

from db.database import Database
from utils.embeds import BotError

NAME_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9 _'-]{0,31}$")
MAX_CHARACTERS_PER_USER = 10

STAT_KEYS = (
    "strength",
    "dexterity",
    "constitution",
    "intelligence",
    "wisdom",
    "charisma",
)

STAT_LABELS = {
    "strength": "STR",
    "dexterity": "DEX",
    "constitution": "CON",
    "intelligence": "INT",
    "wisdom": "WIS",
    "charisma": "CHA",
}

STATUSES = (
    "healthy",
    "bruised",
    "minorly_injured",
    "injured",
    "critically_injured",
    "infected",
    "dead",
)

STATUS_LABELS = {
    "healthy": "Healthy",
    "bruised": "Bruised",
    "minorly_injured": "Minorly injured",
    "injured": "Injured",
    "critically_injured": "Critically injured",
    "infected": "Infected",
    "dead": "Dead",
}


def validate_stat(value: int, label: str) -> int:
    if value < 0 or value > 5:
        raise BotError(f"{label} must be between 0 and 5.")
    return value


class CharacterService:
    def __init__(self, db: Database) -> None:
        self.db = db

    async def register(
        self,
        guild_id: int,
        owner_user_id: int,
        name: str,
        *,
        strength: int,
        dexterity: int,
        constitution: int,
        intelligence: int,
        wisdom: int,
        charisma: int,
        username: str | None = None,
        status: str = "healthy",
    ):
        await self.db.ensure_player(guild_id, owner_user_id, username)
        name = " ".join(name.split()).strip()
        if not name or not NAME_RE.match(name):
            raise BotError(
                "Invalid name. Use 1–32 characters: letters, numbers, spaces, "
                "hyphens, apostrophes, or underscores."
            )
        if status not in STATUSES:
            raise BotError(f"Invalid status. Use one of: {', '.join(STATUSES)}.")

        stats = {
            "strength": validate_stat(strength, "Strength"),
            "dexterity": validate_stat(dexterity, "Dexterity"),
            "constitution": validate_stat(constitution, "Constitution"),
            "intelligence": validate_stat(intelligence, "Intelligence"),
            "wisdom": validate_stat(wisdom, "Wisdom"),
            "charisma": validate_stat(charisma, "Charisma"),
        }
        name_lower = name.lower()

        owned = await self.list_owned(guild_id, owner_user_id)
        if len(owned) >= MAX_CHARACTERS_PER_USER:
            raise BotError(f"You can register at most {MAX_CHARACTERS_PER_USER} characters.")

        existing = await self.db.fetchone(
            "SELECT id, owner_user_id, name FROM characters WHERE guild_id = ? AND name_lower = ?",
            (guild_id, name_lower),
        )
        if existing is not None:
            raise BotError(f"**{existing['name']}** is already registered in this server.")

        await self.db.execute(
            """
            INSERT INTO characters (
                guild_id, owner_user_id, name, name_lower, scraps,
                strength, dexterity, constitution, intelligence, wisdom, charisma, status
            )
            VALUES (?, ?, ?, ?, 0, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                guild_id,
                owner_user_id,
                name,
                name_lower,
                stats["strength"],
                stats["dexterity"],
                stats["constitution"],
                stats["intelligence"],
                stats["wisdom"],
                stats["charisma"],
                status,
            ),
        )
        await self.db.commit()
        return await self.get_by_name(guild_id, name)

    async def delete(self, guild_id: int, name: str):
        character = await self.get_by_name(guild_id, name)
        await self.db.execute("DELETE FROM characters WHERE id = ?", (int(character["id"]),))
        await self.db.commit()
        return character

    async def set_status(self, guild_id: int, name: str, status: str):
        if status not in STATUSES:
            raise BotError(f"Invalid status. Use one of: {', '.join(STATUSES)}.")
        character = await self.get_by_name(guild_id, name)
        await self.db.execute(
            "UPDATE characters SET status = ? WHERE id = ?",
            (status, int(character["id"])),
        )
        await self.db.commit()
        return await self.get_by_name(guild_id, name)

    async def set_stats(
        self,
        guild_id: int,
        name: str,
        *,
        strength: int | None = None,
        dexterity: int | None = None,
        constitution: int | None = None,
        intelligence: int | None = None,
        wisdom: int | None = None,
        charisma: int | None = None,
    ):
        character = await self.get_by_name(guild_id, name)
        updates: dict[str, int] = {}
        incoming = {
            "strength": strength,
            "dexterity": dexterity,
            "constitution": constitution,
            "intelligence": intelligence,
            "wisdom": wisdom,
            "charisma": charisma,
        }
        for key, value in incoming.items():
            if value is None:
                continue
            updates[key] = validate_stat(value, STAT_LABELS[key])

        if not updates:
            raise BotError("Provide at least one stat to update.")

        assignments = ", ".join(f"{key} = ?" for key in updates)
        await self.db.execute(
            f"UPDATE characters SET {assignments} WHERE id = ?",
            (*updates.values(), int(character["id"])),
        )
        await self.db.commit()
        return await self.get_by_name(guild_id, name)

    def profile_lines(self, character) -> str:
        status_key = character["status"] if "status" in character.keys() else "healthy"
        status = STATUS_LABELS.get(status_key, status_key)
        lines = [
            f"**Status:** {status}",
            f"**Scraps:** {int(character['scraps']):,}",
            "",
            "**Stats**",
        ]
        for key in STAT_KEYS:
            score = int(character[key]) if key in character.keys() else 0
            lines.append(f"{STAT_LABELS[key]} **{score}**")
        return "\n".join(lines)

    async def list_owned(self, guild_id: int, owner_user_id: int) -> list:
        return await self.db.fetchall(
            """
            SELECT * FROM characters
            WHERE guild_id = ? AND owner_user_id = ?
            ORDER BY name COLLATE NOCASE
            """,
            (guild_id, owner_user_id),
        )

    async def get_by_name(self, guild_id: int, name: str):
        row = await self.db.fetchone(
            """
            SELECT * FROM characters
            WHERE guild_id = ? AND name_lower = ?
            """,
            (guild_id, name.strip().lower()),
        )
        if row is None:
            raise BotError(f"No character named **{name.strip()}** is registered.")
        return row

    async def require_owned(
        self,
        guild_id: int,
        owner_user_id: int,
        name: str,
        username: str | None = None,
    ):
        if username is not None:
            await self.db.ensure_player(guild_id, owner_user_id, username)
        character = await self.get_by_name(guild_id, name)
        if int(character["owner_user_id"]) != owner_user_id:
            raise BotError(f"You don't own **{character['name']}**.")
        return character

    async def search_owned(
        self, guild_id: int, owner_user_id: int, query: str, limit: int = 25
    ) -> list:
        owned = await self.list_owned(guild_id, owner_user_id)
        q = query.lower().strip()
        if not q:
            return owned[:limit]
        return [c for c in owned if q in c["name"].lower()][:limit]

    async def search_guild(self, guild_id: int, query: str, limit: int = 25) -> list:
        if query.strip():
            q = f"%{query.lower().strip()}%"
            return await self.db.fetchall(
                """
                SELECT * FROM characters
                WHERE guild_id = ? AND name_lower LIKE ?
                ORDER BY name COLLATE NOCASE
                LIMIT ?
                """,
                (guild_id, q, limit),
            )
        return await self.db.fetchall(
            """
            SELECT * FROM characters
            WHERE guild_id = ?
            ORDER BY name COLLATE NOCASE
            LIMIT ?
            """,
            (guild_id, limit),
        )
