"""Real-time Pump.fun monitor: webhook-driven + polling backup."""

import asyncio

from aiohttp import web

from config.settings import get_settings
from core.helius.webhook_manager import HeliusWebhookManager
from core.helius.webhook_server import create_webhook_app
from core.parsers.bonding_curve import decode_bonding_curve_account, derive_bonding_curve_pda
from core.rpc.client import HeliusRpcClient
from models.database import get_session_factory
from models.pump_token import PumpToken
from schemas.helius import HeliusWebhookPayload
from services.ingestion import IngestionService
from services.smart_money import SmartMoneyService
from utils.logging import get_logger
from utils.metrics import ACTIVE_MONITORS
from utils.time import utc_now

log = get_logger(__name__)


class PumpFunMonitor:
    def __init__(self):
        self._settings = get_settings()
        self._ingestion = IngestionService()
        self._smart_money = SmartMoneyService()
        self._rpc = HeliusRpcClient()
        self._running = False

    async def on_webhook(self, payload: HeliusWebhookPayload) -> None:
        from core.parsers.transaction import TransactionEnricher

        enricher = TransactionEnricher()
        batch = enricher.enrich_webhook(payload)
        stats = await self._ingestion.process_webhook(payload)
        if stats["creates"]:
            log.info("new_pump_tokens", count=stats["creates"])
        mints = {s.mint for s in batch.swaps} | {c.mint for c in batch.creates}
        for mint in mints:
            await self._smart_money.detect_copy_events_for_mint(mint)
            await self._refresh_bonding_curve(mint)

    async def _refresh_bonding_curve(self, mint: str) -> None:
        bc_addr = derive_bonding_curve_pda(mint)
        info = await self._rpc.get_account_info(bc_addr)
        if not info or not info.get("data"):
            return
        data_field = info["data"]
        b64 = data_field[0] if isinstance(data_field, list) else data_field
        state = decode_bonding_curve_account(b64, mint)
        if not state:
            return

        factory = get_session_factory()
        async with factory() as session:
            token = await session.get(PumpToken, mint)
            if token:
                token.bonding_curve_progress = state.progress_pct
                token.virtual_sol_reserves = state.virtual_sol_reserves
                token.virtual_token_reserves = state.virtual_token_reserves
                token.real_sol_reserves = state.real_sol_reserves
                token.real_token_reserves = state.real_token_reserves
                token.complete = state.complete
                token.updated_at = utc_now()
                await session.commit()

    async def poll_recent_tokens(self) -> int:
        """Backup poller: refresh bonding curves for recent launches."""
        factory = get_session_factory()
        from sqlalchemy import select

        updated = 0
        async with factory() as session:
            result = await session.execute(
                select(PumpToken.mint)
                .where(PumpToken.complete.is_(False))
                .order_by(PumpToken.launched_at.desc())
                .limit(50)
            )
            mints = [r[0] for r in result.all()]

        for mint in mints:
            await self._refresh_bonding_curve(mint)
            updated += 1
        return updated

    async def run_polling_loop(self) -> None:
        self._running = True
        ACTIVE_MONITORS.inc()
        log.info("pump_poll_loop_started", interval=self._settings.poll_interval_seconds)
        try:
            while self._running:
                try:
                    n = await self.poll_recent_tokens()
                    log.debug("poll_cycle_done", updated=n)
                except Exception:
                    log.exception("poll_cycle_error")
                await asyncio.sleep(self._settings.poll_interval_seconds)
        finally:
            ACTIVE_MONITORS.dec()

    def stop(self) -> None:
        self._running = False

    def create_app(self) -> web.Application:
        return create_webhook_app(self.on_webhook)

    async def ensure_webhook_registered(self) -> None:
        manager = HeliusWebhookManager()
        hooks = await manager.list_webhooks()
        callback = self._settings.helius_webhook_callback_url
        if callback and not any(h.get("webhookURL") == callback for h in hooks):
            await manager.create_pump_fun_webhook(callback)
