# Clementine Bot

Discord slash-command bot for a zombie-apocalypse text RP. Manages **scraps** economy, inventory, shop, scavenging, and zombie encounters (Mimu-style short embeds + cooldowns).

## Setup

1. Create a bot at the [Discord Developer Portal](https://discord.com/developers/applications) and copy the token.
2. Invite the bot with scopes `bot` and `applications.commands`.
3. Install dependencies:

```bash
python -m venv .venv
# Windows
.venv\Scripts\activate
pip install -r requirements.txt
```

4. Copy env and configure:

```bash
copy .env.example .env
```

Set `DISCORD_TOKEN`. Optionally set `GUILD_ID` to your server ID for instant slash-command sync while developing.

5. Run:

```bash
python bot.py
```

## Player commands

| Command | Description |
|---------|-------------|
| `/balance [user]` | Show scraps |
| `/inventory [user]` | List items |
| `/use item` | Consume a usable item |
| `/shop` | Browse listings |
| `/buy item [qty]` | Purchase from shop |
| `/scavenge location` | Roll loot for a location (cooldown) |
| `/encounter` | Roll zombie encounter (cooldown) |

## Admin commands

Requires **Manage Server** (or Administrator).

| Command | Description |
|---------|-------------|
| `/admin give-money` | Add scraps |
| `/admin take-money` | Remove scraps |
| `/admin set-balance` | Set absolute balance |
| `/admin give-item` / `remove-item` | Grant or remove inventory |
| `/admin catalog-add` | Add/update an item in the catalog (no restart; also writes `items.json`) |
| `/admin shop-add` / `shop-remove` | Manage listings |
| `/admin shop-set-price` / `shop-set-stock` | Update price/stock (`-1` = infinite) |

## Data

- SQLite DB: `data/bot.db` (created on first run)
- Catalog seed: `data/items.json`
- Scavenge tables: `data/locations.json`
- Encounter tables: `data/zombies.json`

Edit the JSON files and restart the bot to refresh item metadata / loot / zombies. Shop stock and player data live in SQLite.
