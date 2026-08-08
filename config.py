"""Bot configuration loaded from environment variables."""

from __future__ import annotations

import os
from pathlib import Path

from dotenv import load_dotenv

load_dotenv()

BASE_DIR = Path(__file__).resolve().parent
DATA_DIR = BASE_DIR / "data"
DB_PATH = DATA_DIR / "bot.db"

DISCORD_TOKEN = os.getenv("DISCORD_TOKEN", "")
GUILD_ID = int(os.getenv("GUILD_ID")) if os.getenv("GUILD_ID") else None

CURRENCY_NAME = os.getenv("CURRENCY_NAME", "scraps")
SCAVENGE_COOLDOWN_SECONDS = int(os.getenv("SCAVENGE_COOLDOWN_SECONDS", "300"))
ENCOUNTER_COOLDOWN_SECONDS = int(os.getenv("ENCOUNTER_COOLDOWN_SECONDS", "180"))

ITEMS_PATH = DATA_DIR / "items.json"
LOCATIONS_PATH = DATA_DIR / "locations.json"
ZOMBIES_PATH = DATA_DIR / "zombies.json"
SCHEMA_PATH = BASE_DIR / "db" / "schema.sql"

# Embed accent color (muted olive / wasteland)
EMBED_COLOR = 0x6B7F5A
EMBED_ERROR_COLOR = 0xA34B4B
