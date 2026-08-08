-- Clementine Bot schema

CREATE TABLE IF NOT EXISTS players (
    guild_id INTEGER NOT NULL,
    user_id INTEGER NOT NULL,
    scraps INTEGER NOT NULL DEFAULT 0 CHECK (scraps >= 0),
    created_at TEXT NOT NULL DEFAULT (datetime('now')),
    PRIMARY KEY (guild_id, user_id)
);

CREATE TABLE IF NOT EXISTS items (
    item_id TEXT PRIMARY KEY,
    name TEXT NOT NULL,
    description TEXT NOT NULL DEFAULT '',
    rarity TEXT NOT NULL DEFAULT 'common',
    usable INTEGER NOT NULL DEFAULT 0,
    effect TEXT NOT NULL DEFAULT ''
);

CREATE TABLE IF NOT EXISTS inventory (
    guild_id INTEGER NOT NULL,
    user_id INTEGER NOT NULL,
    item_id TEXT NOT NULL,
    quantity INTEGER NOT NULL DEFAULT 0 CHECK (quantity >= 0),
    PRIMARY KEY (guild_id, user_id, item_id),
    FOREIGN KEY (item_id) REFERENCES items(item_id)
);

CREATE TABLE IF NOT EXISTS shop_listings (
    guild_id INTEGER NOT NULL,
    item_id TEXT NOT NULL,
    price INTEGER NOT NULL CHECK (price >= 0),
    stock INTEGER NOT NULL DEFAULT -1,
    PRIMARY KEY (guild_id, item_id),
    FOREIGN KEY (item_id) REFERENCES items(item_id)
);

CREATE TABLE IF NOT EXISTS cooldowns (
    guild_id INTEGER NOT NULL,
    user_id INTEGER NOT NULL,
    command_key TEXT NOT NULL,
    expires_at REAL NOT NULL,
    PRIMARY KEY (guild_id, user_id, command_key)
);

CREATE INDEX IF NOT EXISTS idx_inventory_user ON inventory(guild_id, user_id);
CREATE INDEX IF NOT EXISTS idx_shop_guild ON shop_listings(guild_id);
