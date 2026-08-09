"""Shop listings and purchases (character-scoped balances/inventory)."""

from __future__ import annotations

from db.database import Database
from services.economy import EconomyService
from services.inventory import InventoryService
from utils.embeds import BotError, currency_label


class ShopService:
    def __init__(
        self,
        db: Database,
        economy: EconomyService,
        inventory: InventoryService,
    ) -> None:
        self.db = db
        self.economy = economy
        self.inventory = inventory

    async def list_listings(self, guild_id: int) -> list:
        return await self.db.fetchall(
            """
            SELECT s.item_id, s.price, s.stock, i.name, i.description, i.rarity
            FROM shop_listings s
            JOIN items i ON i.item_id = s.item_id
            WHERE s.guild_id = ?
            ORDER BY s.price ASC, i.name ASC
            """,
            (guild_id,),
        )

    async def get_listing(self, guild_id: int, item_id: str):
        return await self.db.fetchone(
            """
            SELECT s.item_id, s.price, s.stock, i.name, i.description, i.rarity
            FROM shop_listings s
            JOIN items i ON i.item_id = s.item_id
            WHERE s.guild_id = ? AND s.item_id = ?
            """,
            (guild_id, item_id),
        )

    async def upsert_listing(
        self,
        guild_id: int,
        item_id: str,
        price: int,
        stock: int = -1,
    ) -> None:
        if price < 0:
            raise BotError("Price must be non-negative.")
        await self.inventory.get_item(item_id)
        await self.db.execute(
            """
            INSERT INTO shop_listings (guild_id, item_id, price, stock)
            VALUES (?, ?, ?, ?)
            ON CONFLICT(guild_id, item_id) DO UPDATE SET
                price = excluded.price,
                stock = excluded.stock
            """,
            (guild_id, item_id, price, stock),
        )
        await self.db.commit()

    async def remove_listing(self, guild_id: int, item_id: str) -> None:
        listing = await self.get_listing(guild_id, item_id)
        if listing is None:
            raise BotError("That item is not in the shop.")
        await self.db.execute(
            "DELETE FROM shop_listings WHERE guild_id = ? AND item_id = ?",
            (guild_id, item_id),
        )
        await self.db.commit()

    async def set_price(self, guild_id: int, item_id: str, price: int) -> None:
        if price < 0:
            raise BotError("Price must be non-negative.")
        listing = await self.get_listing(guild_id, item_id)
        if listing is None:
            raise BotError("That item is not in the shop.")
        await self.db.execute(
            "UPDATE shop_listings SET price = ? WHERE guild_id = ? AND item_id = ?",
            (price, guild_id, item_id),
        )
        await self.db.commit()

    async def set_stock(self, guild_id: int, item_id: str, stock: int) -> None:
        listing = await self.get_listing(guild_id, item_id)
        if listing is None:
            raise BotError("That item is not in the shop.")
        await self.db.execute(
            "UPDATE shop_listings SET stock = ? WHERE guild_id = ? AND item_id = ?",
            (stock, guild_id, item_id),
        )
        await self.db.commit()

    async def buy(
        self,
        guild_id: int,
        character_id: int,
        item_id: str,
        quantity: int = 1,
    ) -> dict:
        if quantity <= 0:
            raise BotError("Quantity must be positive.")

        listing = await self.get_listing(guild_id, item_id)
        if listing is None:
            raise BotError("That item is not for sale.")

        stock = int(listing["stock"])
        if stock != -1 and stock < quantity:
            raise BotError(f"Not enough stock. Available: {stock}.")

        total = int(listing["price"]) * quantity
        try:
            await self.economy.try_deduct(character_id, total)

            if stock != -1:
                await self.db.execute(
                    """
                    UPDATE shop_listings SET stock = stock - ?
                    WHERE guild_id = ? AND item_id = ?
                    """,
                    (quantity, guild_id, item_id),
                )

            await self.inventory.add_item_no_commit(character_id, item_id, quantity)
            await self.db.commit()
        except Exception:
            await self.db.conn.rollback()
            raise

        balance = await self.economy.get_balance(character_id)
        return {
            "name": listing["name"],
            "quantity": quantity,
            "total": total,
            "balance": balance,
        }

    async def seed_default_shop(self, guild_id: int) -> None:
        """Add a starter shop if this guild has no listings yet."""
        existing = await self.db.fetchone(
            "SELECT 1 FROM shop_listings WHERE guild_id = ? LIMIT 1",
            (guild_id,),
        )
        if existing is not None:
            return

        defaults = [
            ("bandage", 15, 50),
            ("crowbar", 60, 10),
            ("medkit", 75, 15),
            ("antibiotics", 120, 8),
        ]
        for item_id, price, stock in defaults:
            await self.db.execute(
                """
                INSERT OR IGNORE INTO shop_listings (guild_id, item_id, price, stock)
                VALUES (?, ?, ?, ?)
                """,
                (guild_id, item_id, price, stock),
            )
        await self.db.commit()
