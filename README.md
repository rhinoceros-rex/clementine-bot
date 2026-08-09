# Clementine Bot

Discord slash-command bot for a zombie-apocalypse text RP. Manages **character-scoped** scraps economy, inventory, shop, scavenging, and zombie encounters (Mimu-style short embeds + cooldowns).

## Setup

1. Create a bot at the [Discord Developer Portal](https://discord.com/developers/applications) and copy the token.
2. Under **Bot → Privileged Gateway Intents**, enable **Message Content Intent** (needed so Clementine can reply when tagged).
3. Invite the bot with scopes `bot` and `applications.commands`.
4. Install dependencies:

```bash
python -m venv .venv
# Windows
.venv\Scripts\activate
pip install -r requirements.txt
```

5. Copy env and configure:

```bash
copy .env.example .env
```

Set `DISCORD_TOKEN`. Optionally set `GUILD_ID` to your server ID for instant slash-command sync while developing.

6. Run:

```bash
python bot.py
```

## Characters

Economy data is **per character**, not per Discord user.

1. Admin runs `/admin register-character` with user, name, and stats (STR/DEX/CON/INT/WIS/CHA, each 0–5)
2. Status starts as **Healthy**
3. That user uses `character:Maya` on balance, inventory, buy, scavenge, encounter
4. Anyone can `/character profile` to view name, status, scraps, and stats
5. Admins change status/stats with `/admin set-status` and `/admin set-stats`

Most player commands require a `character` argument. Autocomplete only shows **characters you own** (profile can view any).

## Player commands

| Command | Description |
|---------|-------------|
| `/character list` | List characters for you or another user |
| `/character profile` | View status + stats (0–5) |
| `/balance character` | Show scraps |
| `/inventory character` | List items |
| `/use character item` | Consume a usable item |
| `/shop` | Browse listings |
| `/buy character item [qty]` | Purchase from shop |
| `/scavenge character location` | Roll loot (cooldown per character) |
| `/encounter character` | Roll zombie encounter (cooldown per character) |

Tagging the bot (`@Clementine`) replies with a random line from `data/quotes.json`.

## Admin commands

Requires **Manage Server** (or Administrator). Money/item commands target a **character name** (any registered in the server).

| Command | Description |
|---------|-------------|
| `/admin register-character` | Register a character (user + name + 6 stats, each 0–5) |
| `/admin delete-character` | Delete a character (and their inventory/balance) |
| `/admin set-status` | Set status (healthy, injured, infected, …) |
| `/admin set-stats` | Update one or more stats (0–5) |
| `/admin give-money` | Add scraps to a character |
| `/admin take-money` | Remove scraps from a character |
| `/admin set-balance` | Set absolute balance |
| `/admin give-item` / `remove-item` | Grant or remove inventory |
| `/admin catalog-add` | Add/update an item in the catalog (no restart; also writes `items.json`) |
| `/admin shop-add` / `shop-remove` | Manage listings |
| `/admin shop-set-price` / `shop-set-stock` | Update price/stock (`-1` = infinite) |

## Data

- SQLite DB: `data/bot.db` (created on first run)
- `players`: Discord user identity (`user_id`, `username`) per guild
- `characters`: RP characters (balance, inventory, cooldowns) owned by a player
- Catalog seed: `data/items.json`
- Scavenge tables: `data/locations.json`
- Encounter tables: `data/zombies.json`
- Mention quotes: `data/quotes.json`

Edit `locations.json` / `zombies.json` / `quotes.json` and restart to refresh. Item catalog can be edited via `/admin catalog-add`. Shop stock and character data live in SQLite.

On upgrade from the older user-scoped DB, existing balances/inventories are migrated into characters named from the Discord username (or `Survivor-<id>`).
