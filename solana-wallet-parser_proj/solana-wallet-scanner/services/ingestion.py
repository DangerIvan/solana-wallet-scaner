"""Fast ingestion: dedupe, persist, queue analysis."""

from sqlalchemy import select
from sqlalchemy.dialects.postgresql import insert

from core.cache.redis_client import CacheService
from core.parsers.transaction import TransactionEnricher
from models.pump_token import PumpToken
from models.transaction import WalletTrade, WalletTransaction
from schemas.helius import HeliusWebhookPayload
from services.base import BaseService
from utils.logging import get_logger
from utils.metrics import WALLETS_PROCESSED
from utils.time import utc_now

log = get_logger(__name__)


class IngestionService(BaseService):
    def __init__(self, cache: CacheService | None = None):
        super().__init__()
        self._cache = cache or CacheService()
        self._enricher = TransactionEnricher()

    async def process_webhook(self, payload: HeliusWebhookPayload) -> dict:
        batch = self._enricher.enrich_webhook(payload)
        stats = {"creates": 0, "swaps": 0, "wallets_queued": 0, "skipped_dup": 0}

        async with self.session() as session:
            for create in batch.creates:
                if await self._cache.mark_signature_seen(create.signature):
                    stats["skipped_dup"] += 1
                    continue
                stmt = insert(PumpToken).values(
                    mint=create.mint,
                    creator=create.creator,
                    bonding_curve=create.bonding_curve,
                    launch_signature=create.signature,
                    launched_at=create.launched_at,
                    initial_liquidity_sol=create.initial_sol,
                    name=create.name,
                    symbol=create.symbol,
                    metadata_uri=create.metadata_uri,
                ).on_conflict_do_update(
                    index_elements=["mint"],
                    set_={
                        "updated_at": utc_now(),
                        "launch_signature": create.signature,
                    },
                )
                await session.execute(stmt)
                stats["creates"] += 1

            for swap in batch.swaps:
                if await self._cache.mark_signature_seen(swap.signature):
                    stats["skipped_dup"] += 1
                    continue

                await session.execute(
                    insert(WalletTransaction).values(
                        signature=swap.signature,
                        wallet=swap.wallet,
                        slot=swap.slot,
                        block_time=swap.block_time,
                        is_pump_fun=True,
                    ).on_conflict_do_nothing()
                )

                await session.execute(
                    insert(WalletTrade).values(
                        wallet=swap.wallet,
                        mint=swap.mint,
                        signature=swap.signature,
                        side=swap.side,
                        sol_amount=swap.sol_amount,
                        token_amount=swap.token_amount,
                        bonding_progress_at_entry=swap.bonding_progress,
                        traded_at=swap.block_time or utc_now(),
                    )
                )
                stats["swaps"] += 1
                priority = 10.0 if swap.side == "buy" else 1.0
                await self._cache.queue_wallet_for_analysis(swap.wallet, priority)
                stats["wallets_queued"] += 1

            await session.commit()

        await self._cache.incr_daily_counter("ingested_swaps")
        return stats

    async def get_today_ingestion_count(self) -> int:
        return await self._cache.get_daily_counter("ingested_swaps")
