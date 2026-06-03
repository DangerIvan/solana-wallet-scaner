# Solana Wallet Scanner

Production-oriented **Wallet Parser & Smart Money Scanner** for Solana memecoin copy-trading. Built for **scoring accuracy first**, with a pipeline targeting **5,000+ wallets/day** via async ingestion, Redis queuing, and background workers.

## Architecture

```mermaid
flowchart LR
  Helius[Helius Webhooks + RPC] --> Ingest[Ingestion Service]
  Ingest --> PG[(PostgreSQL)]
  Ingest --> Redis[(Redis)]
  Redis --> Worker[Analysis Worker]
  Worker --> Score[Scoring Engine]
  Score --> PG
  Monitor[Pump.fun Monitor] --> Ingest
  SM[Smart Money Tracker] --> Score
  TG[Telegram Bot] --> PG
  SM --> TG
```

## Stack

- Python 3.11+, asyncio, aiohttp, solders/solana
- PostgreSQL + SQLAlchemy 2.0 async
- Redis caching & priority queue
- Helius RPC + Enhanced Webhooks
- structlog, pydantic-settings, Click CLI
- aiogram Telegram bot
- Prometheus metric hooks (`utils/metrics.py`)

## Quick start

```bash
cd solana-wallet-scanner
python -m venv .venv
.venv\Scripts\activate   # Windows
pip install -r requirements.txt
copy .env.example .env   # set HELIUS_API_KEY, DATABASE_URL, REDIS_URL
```

Start PostgreSQL and Redis locally, then:

```bash
python -m cli.commands init-db
python -m cli.commands register-webhook   # needs public HTTPS callback URL
python main.py                            # webhook server + poll backup
python worker.py                          # scoring queue (separate terminal)
python -m telegram_bot.run                # optional Telegram dashboard
```

## CLI

| Command | Description |
|---------|-------------|
| `python -m cli.commands init-db` | Create tables |
| `python -m cli.commands register-webhook` | Register Pump.fun Helius webhook |
| `python -m cli.commands score-wallet <addr>` | Score one wallet |
| `python -m cli.commands add-smart-money <addr>` | Add KOL/whale to registry |
| `python -m cli.commands poll-pump` | One bonding-curve refresh cycle |
| `python -m cli.commands status` | Redis/pipeline counters |

## Scoring model (0–100)

Weighted components (configurable in `.env`):

| Component | Default weight | Signal |
|-----------|----------------|--------|
| Profitability | 30% | Win rate, ROI, PnL |
| Early entry | 20% | Bonding curve % at buy |
| Smart money follow | 20% | Copy lag vs known whales |
| Risk management | 15% | Hold discipline, loss streaks |
| Consistency | 10% | Trade volume + stability |
| Freshness | 5% | Wallet age / burnout heuristic |

## Helius setup

1. Create API key at [helius.dev](https://www.helius.dev)
2. Set `HELIUS_API_KEY` and `HELIUS_RPC_URL`
3. Expose `https://your-host/webhooks/helius` (ngrok/Cloudflare Tunnel for dev)
4. Set `HELIUS_WEBHOOK_CALLBACK_URL` and run `register-webhook`

Webhook monitors the Pump.fun program (`6EF8rrecthR5Dkzon8Nwu78hRvfCKubJ14M5uBEwF6P`). Polling refreshes bonding curve progress as backup.

## Telegram

Set `TELEGRAM_BOT_TOKEN` and comma-separated `TELEGRAM_ADMIN_IDS`.

Commands: `/status`, `/top_wallets`, `/monitor`, `/help`

Alerts fire when a registered smart-money wallet buys and scores above `TELEGRAM_ALERT_MIN_SCORE`.

## Project layout

```
solana-wallet-scanner/
├── config/           # pydantic-settings
├── core/             # RPC, parsers, scoring, cache, Helius
├── monitors/         # Pump.fun + smart money tracker
├── models/           # SQLAlchemy models
├── schemas/          # Pydantic DTOs
├── services/         # ingestion, analyzer, scoring
├── telegram_bot/
├── utils/            # logging, metrics, retry
├── cli/
├── main.py           # webhook + poll
└── worker.py         # deep analysis queue
```

## Production notes

- Bonding curve decoder uses layout aligned with Pump.fun Anchor accounts; validate against latest IDL in production.
- Register top performers via `add-smart-money` to improve copy-detection signal.
- Run `worker.py` on multiple processes only with distinct Redis consumer groups (future enhancement).
- Prometheus: import `utils.metrics` and expose `/metrics` when ready.

## License

MIT (add your own license file if needed).
