"""Inventory operations."""

from __future__ import annotations

import json
import re

import config
from db.database import Database
from utils.embeds import BotError

VALID_RARITIES = ("common", "uncommon", "rare", "epic", "legendary")
ITEM_ID_RE = re.compile(r"^[a-z0-9_]{1,64}$")


class InventoryService:
    def __init__(self, db: Database) -> None:
        self.db = db

    async def get_item(self, item_id: str):
        row = await self.db.fetchone("SELECT * FROM items WHERE item_id = ?", (item_id,))
        if row is None:
            raise BotError(f"Unknown item `{item_id}`.")
        return row

    async def upsert_catalog_item(
        self,
        item_id: str,
        name: str,
        description: str = "",
        rarity: str = "common",
        usable: bool = False,
        effect: str = "",
        *,
        persist_json: bool = True,
    ):
        item_id = item_id.strip().lower()
        name = name.strip()
        if not ITEM_ID_RE.match(item_id):
            raise BotError(
                "Item id must be lowercase letters, numbers, or underscores (max 64)."
            )
        if not name:
            raise BotError("Name is required.")
        if rarity not in VALID_RARITIES:
            raise BotError(f"Rarity must be one of: {', '.join(VALID_RARITIES)}.")

        await self.db.execute(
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
            (item_id, name, description.strip(), rarity, 1 if usable else 0, effect.strip()),
        )
        await self.db.commit()

        if persist_json:
            self._persist_item_to_json(
                {
                    "id": item_id,
                    "name": name,
                    "description": description.strip(),
                    "rarity": rarity,
                    "usable": bool(usable),
                    "effect": effect.strip(),
                }
            )

        return await self.get_item(item_id)

    def _persist_item_to_json(self, item: dict) -> None:
        path = config.ITEMS_PATH
        path.parent.mkdir(parents=True, exist_ok=True)
        if path.exists():
            data = json.loads(path.read_text(encoding="utf-8"))
        else:
            data = []
        if not isinstance(data, list):
            raise BotError("items.json is invalid; expected a list.")

        replaced = False
        for i, existing in enumerate(data):
            if existing.get("id") == item["id"]:
                data[i] = item
                replaced = True
                break
        if not replaced:
            data.append(item)

        path.write_text(json.dumps(data, indent=2) + "\n", encoding="utf-8")

    async def search_items(self, query: str, limit: int = 25) -> list:
        q = f"%{query.lower()}%"
        return await self.db.fetchall(
            """
            SELECT * FROM items
            WHERE lower(item_id) LIKE ? OR lower(name) LIKE ?
            ORDER BY name
            LIMIT ?
            """,
            (q, q, limit),
        )

    async def list_all_items(self, limit: int = 25) -> list:
        return await self.db.fetchall(
            "SELECT * FROM items ORDER BY name LIMIT ?",
            (limit,),
        )

    async def get_inventory(self, guild_id: int, user_id: int) -> list:
        await self.db.ensure_player(guild_id, user_id)
        return await self.db.fetchall(
            """
            SELECT i.item_id, i.name, i.description, i.rarity, i.usable, i.effect, inv.quantity
            FROM inventory inv
            JOIN items i ON i.item_id = inv.item_id
            WHERE inv.guild_id = ? AND inv.user_id = ? AND inv.quantity > 0
            ORDER BY i.name
            """,
            (guild_id, user_id),
        )

    async def get_owned_item(self, guild_id: int, user_id: int, item_id: str):
        return await self.db.fetchone(
            """
            SELECT inv.quantity, i.*
            FROM inventory inv
            JOIN items i ON i.item_id = inv.item_id
            WHERE inv.guild_id = ? AND inv.user_id = ? AND inv.item_id = ? AND inv.quantity > 0
            """,
            (guild_id, user_id, item_id),
        )

    async def add_item(self, guild_id: int, user_id: int, item_id: str, quantity: int = 1) -> int:
        if quantity <= 0:
            raise BotError("Quantity must be positive.")
        await self.get_item(item_id)
        await self.db.ensure_player(guild_id, user_id)
        await self.db.execute(
            """
            INSERT INTO inventory (guild_id, user_id, item_id, quantity)
            VALUES (?, ?, ?, ?)
            ON CONFLICT(guild_id, user_id, item_id) DO UPDATE SET
                quantity = quantity + excluded.quantity
            """,
            (guild_id, user_id, item_id, quantity),
        )
        await self.db.commit()
        row = await self.get_owned_item(guild_id, user_id, item_id)
        return int(row["quantity"]) if row else quantity

    async def add_item_no_commit(
        self, guild_id: int, user_id: int, item_id: str, quantity: int = 1
    ) -> None:
        if quantity <= 0:
            raise BotError("Quantity must be positive.")
        await self.get_item(item_id)
        await self.db.ensure_player(guild_id, user_id)
        await self.db.execute(
            """
            INSERT INTO inventory (guild_id, user_id, item_id, quantity)
            VALUES (?, ?, ?, ?)
            ON CONFLICT(guild_id, user_id, item_id) DO UPDATE SET
                quantity = quantity + excluded.quantity
            """,
            (guild_id, user_id, item_id, quantity),
        )

    async def remove_item(self, guild_id: int, user_id: int, item_id: str, quantity: int = 1) -> int:
        if quantity <= 0:
            raise BotError("Quantity must be positive.")
        row = await self.get_owned_item(guild_id, user_id, item_id)
        if row is None or int(row["quantity"]) < quantity:
            have = int(row["quantity"]) if row else 0
            raise BotError(f"Not enough items. Need {quantity}, have {have}.")
        new_qty = int(row["quantity"]) - quantity
        if new_qty == 0:
            await self.db.execute(
                """
                DELETE FROM inventory
                WHERE guild_id = ? AND user_id = ? AND item_id = ?
                """,
                (guild_id, user_id, item_id),
            )
        else:
            await self.db.execute(
                """
                UPDATE inventory SET quantity = ?
                WHERE guild_id = ? AND user_id = ? AND item_id = ?
                """,
                (new_qty, guild_id, user_id, item_id),
            )
        await self.db.commit()
        return new_qty

    async def use_item(self, guild_id: int, user_id: int, item_id: str) -> dict:
        row = await self.get_owned_item(guild_id, user_id, item_id)
        if row is None:
            raise BotError("You don't have that item.")
        if not int(row["usable"]):
            raise BotError(f"**{row['name']}** can't be used.")
        await self.remove_item(guild_id, user_id, item_id, 1)
        effect = row["effect"] or "none"
        messages = {
            "heal_minor": "You patch yourself up. Feeling a bit better.",
            "heal_major": "You treat your wounds properly. Much better.",
            "food": "You eat and drink. Hunger fades for now.",
            "cure": "You take the dose. Infection risk feels lower… for now.",
            "buff": "Your pulse spikes. You're sharper, for a while.",
            "none": "You use it. Nothing obvious happens.",
        }
        return {
            "name": row["name"],
            "effect": effect,
            "message": messages.get(effect, messages["none"]),
        }
