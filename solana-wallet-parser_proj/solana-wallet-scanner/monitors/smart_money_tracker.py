"""Track smart money entries and emit high-score alerts."""

import asyncio
from typing import Callable, Awaitable

from sqlalchemy import select

from config.settings import get_settings
from models.transaction import WalletTrade
from services.scoring import ScoringService
from services.smart_money import SmartMoneyService
from utils.logging import get_logger

log = get_logger(__name__)

AlertCallback = Callable[[str, float, str], Awaitable[None]]


class SmartMoneyTracker:
    def __init__(self, on_alert: AlertCallback | None = None):
        self._settings = get_settings()
        self._scoring = ScoringService()
        self._smart_money = SmartMoneyService()
        self._on_alert = on_alert
        self._running = False

    async def run(self, interval: int = 30) -> None:
        self._running = True
        await self._smart_money.sync_smart_money_cache()
        log.info("smart_money_tracker_started")
        while self._running:
            try:
                await self._check_recent_buys()
            except Exception:
                log.exception("smart_money_tracker_error")
            await asyncio.sleep(interval)

    def stop(self) -> None:
        self._running = False

    async def _check_recent_buys(self) -> None:
        from models.database import get_session_factory
        from datetime import timedelta
        from utils.time import utc_now

        cutoff = utc_now() - timedelta(minutes=5)
        factory = get_session_factory()
        async with factory() as session:
            result = await session.execute(
                select(WalletTrade)
                .where(WalletTrade.side == "buy", WalletTrade.traded_at >= cutoff)
                .order_by(WalletTrade.traded_at.desc())
                .limit(100)
            )
            trades = list(result.scalars().all())

        for trade in trades:
            if not await self._smart_money.is_smart_money(trade.wallet):
                continue
            result = await self._scoring.score_wallet(trade.wallet)
            if result.composite_score >= self._settings.telegram_alert_min_score:
                if self._on_alert:
                    await self._on_alert(
                        trade.wallet,
                        result.composite_score,
                        trade.mint,
                    )
                log.info(
                    "smart_money_alert",
                    wallet=trade.wallet,
                    score=result.composite_score,
                    mint=trade.mint,
                )
