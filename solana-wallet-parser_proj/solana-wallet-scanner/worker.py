"""Background worker: deep analysis queue for promising wallets."""

import asyncio
import signal

from config.settings import get_settings
from core.cache.redis_client import CacheService
from models.database import init_db
from services.scoring import ScoringService
from utils.logging import configure_logging, get_logger
from utils.metrics import DAILY_WALLET_GAUGE

log = get_logger(__name__)


class AnalysisWorker:
    def __init__(self):
        self._cache = CacheService()
        self._scoring = ScoringService()
        self._settings = get_settings()
        self._running = False
        self._processed_today = 0

    async def run(self) -> None:
        self._running = True
        await init_db()
        log.info("analysis_worker_started", target=self._settings.daily_wallet_target)
        while self._running:
            address = await self._cache.pop_wallet_for_analysis()
            if not address:
                await asyncio.sleep(2)
                continue
            try:
                result = await self._scoring.score_wallet(address)
                self._processed_today += 1
                await self._cache.incr_daily_counter("wallets_scored")
                DAILY_WALLET_GAUGE.set(self._processed_today)
                log.info(
                    "wallet_scored",
                    address=address[:8] + "...",
                    score=result.composite_score,
                )
            except Exception:
                log.exception("wallet_score_failed", address=address)
                await self._cache.queue_wallet_for_analysis(address, priority=0.5)

            if self._processed_today >= self._settings.daily_wallet_target:
                log.info("daily_target_reached", count=self._processed_today)
                await asyncio.sleep(300)
                self._processed_today = 0

    def stop(self) -> None:
        self._running = False


async def main() -> None:
    configure_logging()
    worker = AnalysisWorker()
    loop = asyncio.get_running_loop()

    for sig in (signal.SIGINT, signal.SIGTERM):
        try:
            loop.add_signal_handler(sig, worker.stop)
        except NotImplementedError:
            pass

    await worker.run()


if __name__ == "__main__":
    asyncio.run(main())
