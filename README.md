# receipt-kakeibo

**English** | [日本語](README.ja.md)

A household budget bot (*kakeibo* is Japanese for a household account book): post a photo of a receipt to Discord, and AI agents running on a Raspberry Pi read it, categorize it, check it, and record it in SQLite.

> The bot's replies and the docs under `docs/` are currently in Japanese.

## How it works

```
Phone ──post──▶ Discord #receipts ◀──persistent connection── Raspberry Pi (discord.py)
                                                   │
                      Reader → Classifier → Checker (AI API)
                                                   │  confirm with ✅
                                            Ledger (Python) ──▶ SQLite
```

| Agent | Job | Implementation |
|---|---|---|
| Reader | Extracts the store name, date, items, prices and total from the image | An AI model that can read images |
| Classifier | Assigns a category to each item | An AI model (a lightweight one is fine) |
| Checker | Compares the item sum with the receipt total and flags anything odd | Python, plus AI if needed |
| Ledger | Writes the confirmed data to the database | A fixed Python function (no AI) |

The bot connects out from the Raspberry Pi to Discord, so you don't need any router configuration or a domain.

## Project layout

```
receipt-kakeibo/
├── kakeibo/            # The app (Python package)
│   ├── __main__.py     # Start with: python -m kakeibo
│   ├── bot.py          # Discord bot (ping, image intake, ✅ button)
│   ├── pipeline.py     # Agent relay: Reader → Classifier → Checker
│   ├── agents/         # Reader, Classifier, Checker (schemas.py defines the data passed between them)
│   └── db/ledger.py    # Ledger (writes to the database)
├── scripts/            # Helper scripts (DB setup, backups, etc.)
├── docs/               # Guides (Raspberry Pi setup, etc.)
├── tests/              # Tests
├── data/
│   ├── images/         # Receipt images, by date (not in Git)
│   └── backups/        # DB backups (not in Git)
├── logs/               # Logs (not in Git)
├── schema.sql          # Database schema
├── pyproject.toml      # Dependencies (managed with uv, pinned in uv.lock)
├── uv.lock
├── Dockerfile          # Bot image
├── compose.yaml        # Always-on setup for the Pi (auto-restart, data kept on the host)
└── .env.example        # Environment variable template
```

## Setup (Raspberry Pi)

The bot runs in Docker. For the full walkthrough (creating the Discord bot and API key, installing Docker, reading logs, updating), see
**[docs/raspberry-pi-setup.md](docs/raspberry-pi-setup.md)** (Japanese).

```bash
git clone https://github.com/ryuchama-dev/receipt-kakeibo.git
cd receipt-kakeibo

cp .env.example .env && chmod 600 .env   # Add your bot token and API key
docker compose up -d --build             # Start (restarts automatically after crashes and reboots)
docker compose logs -f                   # Logs
```

Turn on the bot's **Message Content Intent** in the Discord Developer Portal.
Send "ping" in the receipts channel; if the bot answers "pong", the connection works.
The database, images and logs are stored outside the container (in `data/` and `logs/` by default), so they survive rebuilding it.

## Development (without Docker)

Dependencies are managed with [uv](https://docs.astral.sh/uv/).

```bash
uv sync                      # Create .venv and install exactly what uv.lock pins
uv run python -m kakeibo     # Run the bot directly
uv run pytest                # Tests (no calls to the API or Discord)
uv add <package>             # Add a dependency
```

Requirements: Raspberry Pi 4 or later (64-bit OS recommended), Docker, a Discord bot (created in the Developer Portal), and an Anthropic API key.

## What works now

- "ping" → "pong"
- Post an image → it is saved to `data/images/YYYY/MM/DD/` → Reader → Classifier → Checker → the bot replies with the result
- If the check finds a problem, the bot marks the receipt "needs review" with the reason (total mismatch, date, uncategorized items, duplicates, etc.)
- Press ✅ and the Ledger records it in SQLite (a receipt with the same store, date and total is not recorded twice)
- The ✏️ edit form is not done yet (phase 3)

## Usage (planned for v1.0)

1. Take a photo of a receipt and post it to the receipts channel
2. The bot replies "Reading…" and runs reading → categorizing → checking
3. When the result comes back, press ✅ to record it or ✏️ to edit it
4. If the total doesn't add up, you get a warning with the reason

Posts from anyone else, and posts without an image, are ignored.

## Roadmap

- [ ] Phase 0: Preparation (Raspberry Pi, Discord bot, API key) → the bot answers "ping"
- [ ] Phase 1: Reading → reads the correct total on 10 receipts
- [ ] Phase 2: Categorizing and checking → warns on data whose total doesn't match
- [ ] Phase 3: Recording and editing (SQLite, ✅✏️, duplicate prevention) → a week of real receipts recorded
- [ ] Phase 4: Operations (always-on Docker, logs, automatic backups) → v1.0

## Notes

- Never commit `.env` (tokens and API keys), the database file, or receipt images (they are already excluded in `.gitignore`)
- Set a monthly spending limit in your API provider's console
- Receipt images are sent to an external API, so check how that API handles your data before using it
