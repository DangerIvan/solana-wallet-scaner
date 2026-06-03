"""Telegram bot for alerts, dashboards, and monitoring."""

import asyncio
import sys
from pathlib import Path

from aiogram import Bot, Dispatcher
from aiogram.filters import Command
from aiogram.types import Message

_ROOT = Path(__file__).resolve().parent.parent
if str(_ROOT) not in sys.path:
    sys.path.insert(0, str(_ROOT))

from config.settings import get_settings
from core.cache.redis_client import CacheService
from models.database import init_db
from models.pump_token import PumpToken
from models.wallet import WalletScore
from services.ingestion import IngestionService
from sqlalchemy import select
from models.database import get_session_factory
from utils.logging import configure_logging, get_logger

log = get_logger(__name__)


def _admin_only(message: Message) -> bool:
    settings = get_settings()
    if not settings.admin_ids:
        return True
    return message.from_user is not None and message.from_user.id in settings.admin_ids


async def cmd_start(message: Message) -> None:
    await message.answer(
        "Solana Wallet Scanner\n\n"
        "/status — pipeline stats\n"
        "/top_wallets — highest scored wallets\n"
        "/monitor — recent Pump.fun launches\n"
        "/help — commands"
    )


async def cmd_help(message: Message) -> None:
    await cmd_start(message)


async def cmd_status(message: Message) -> None:
    if not _admin_only(message):
        return
    cache = CacheService()
    settings = get_settings()
    ingested = await cache.get_daily_counter("ingested_swaps")
    scored = await cache.get_daily_counter("wallets_scored")
    ingestion = IngestionService()
    swap_count = await ingestion.get_today_ingestion_count()
    await message.answer(
        f"Environment: {settings.environment}\n"
        f"Daily wallet target: {settings.daily_wallet_target}\n"
        f"Swaps ingested today: {ingested or swap_count}\n"
        f"Wallets scored today: {scored}\n"
        f"Alert min score: {settings.telegram_alert_min_score}"
    )


async def cmd_top_wallets(message: Message) -> None:
    if not _admin_only(message):
        return
    factory = get_session_factory()
    async with factory() as session:
        result = await session.execute(
            select(WalletScore)
            .order_by(WalletScore.composite_score.desc())
            .limit(10)
        )
        scores = list(result.scalars().all())

    if not scores:
        await message.answer("No scored wallets yet.")
        return

    lines = ["Top wallets (24h recent scores):"]
    for i, s in enumerate(scores, 1):
        lines.append(
            f"{i}. `{s.address[:6]}...{s.address[-4:]}` — "
            f"**{s.composite_score:.1f}** (SM follow: {s.smart_money_follow_component:.0f})"
        )
    await message.answer("\n".join(lines), parse_mode="Markdown")


async def cmd_monitor(message: Message) -> None:
    if not _admin_only(message):
        return
    factory = get_session_factory()
    async with factory() as session:
        result = await session.execute(
            select(PumpToken)
            .order_by(PumpToken.launched_at.desc())
            .limit(8)
        )
        tokens = list(result.scalars().all())

    if not tokens:
        await message.answer("No Pump.fun tokens tracked yet.")
        return

    lines = ["Recent Pump.fun launches:"]
    for t in tokens:
        sym = t.symbol or t.mint[:8]
        if t.creator:
            lines.append(
                f"• {sym} — progress {t.bonding_curve_progress:.1f}% "
                f"creator `{t.creator[:6]}...`"
            )
        else:
            lines.append(f"• {sym} — progress {t.bonding_curve_progress:.1f}%")
    await message.answer("\n".join(lines), parse_mode="Markdown")


class TelegramAlertBridge:
    """Send alerts when smart money enters positions."""

    def __init__(self, bot: Bot):
        self._bot = bot
        self._settings = get_settings()

    async def send_alert(self, wallet: str, score: float, mint: str) -> None:
        if not self._settings.admin_ids:
            return
        text = (
            f"Smart Money Alert\n"
            f"Wallet: `{wallet}`\n"
            f"Score: {score:.1f}\n"
            f"Mint: `{mint}`"
        )
        for admin_id in self._settings.admin_ids:
            try:
                await self._bot.send_message(admin_id, text, parse_mode="Markdown")
            except Exception:
                log.exception("telegram_send_failed", admin_id=admin_id)


async def run_bot() -> None:
    configure_logging()
    settings = get_settings()
    if not settings.telegram_bot_token:
        raise RuntimeError("TELEGRAM_BOT_TOKEN is required")

    await init_db()
    bot = Bot(token=settings.telegram_bot_token)
    dp = Dispatcher()
    bridge = TelegramAlertBridge(bot)

    dp.message.register(cmd_start, Command("start"))
    dp.message.register(cmd_help, Command("help"))
    dp.message.register(cmd_status, Command("status"))
    dp.message.register(cmd_top_wallets, Command("top_wallets"))
    dp.message.register(cmd_monitor, Command("monitor"))

    from monitors.smart_money_tracker import SmartMoneyTracker

    tracker = SmartMoneyTracker(on_alert=bridge.send_alert)
    tracker_task = asyncio.create_task(tracker.run(interval=45))

    log.info("telegram_bot_started")
    try:
        await dp.start_polling(bot)
    finally:
        tracker.stop()
        tracker_task.cancel()
        await bot.session.close()


if __name__ == "__main__":
    asyncio.run(run_bot())
