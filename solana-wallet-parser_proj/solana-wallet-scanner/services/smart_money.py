"""Smart money registry and copy-trade detection."""

from datetime import timedelta

from sqlalchemy import select
from sqlalchemy.dialects.postgresql import insert

from config.settings import get_settings
from core.cache.redis_client import CacheService
from models.smart_money import SmartMoneyWallet, WalletCopyEvent
from models.transaction import WalletTrade
from services.base import BaseService
from utils.logging import get_logger
from utils.time import utc_now

log = get_logger(__name__)


class SmartMoneyService(BaseService):
    def __init__(self, cache: CacheService | None = None):
        self._cache = cache or CacheService()
        self._settings = get_settings()

    async def is_smart_money(self, address: str) -> bool:
        return await self._cache.is_smart_money(address)

    async def sync_smart_money_cache(self) -> int:
        async with self.session() as session:
            result = await session.execute(
                select(SmartMoneyWallet.address).where(SmartMoneyWallet.active.is_(True))
            )
            addresses = [r[0] for r in result.all()]
        if addresses:
            await self._cache.add_smart_money_set(addresses)
        return len(addresses)

    async def register_smart_money(
        self,
        address: str,
        tier: str = "smart_money",
        label: str | None = None,
        reference_score: float = 80.0,
    ) -> None:
        async with self.session() as session:
            stmt = insert(SmartMoneyWallet).values(
                address=address,
                tier=tier,
                label=label,
                reference_score=reference_score,
            ).on_conflict_do_update(
                index_elements=["address"],
                set_={
                    "tier": tier,
                    "label": label,
                    "reference_score": reference_score,
                    "active": True,
                    "updated_at": utc_now(),
                },
            )
            await session.execute(stmt)
            await session.commit()
        await self._cache.add_smart_money_set([address])

    async def detect_copy_events_for_mint(
        self,
        mint: str,
        window_seconds: int | None = None,
    ) -> list[WalletCopyEvent]:
        window = window_seconds or self._settings.copy_window_seconds
        async with self.session() as session:
            trades_result = await session.execute(
                select(WalletTrade)
                .where(WalletTrade.mint == mint, WalletTrade.side == "buy")
                .order_by(WalletTrade.traded_at.asc())
            )
            trades = list(trades_result.scalars().all())

            sm_result = await session.execute(
                select(SmartMoneyWallet.address).where(SmartMoneyWallet.active.is_(True))
            )
            leaders = {r[0] for r in sm_result.all()}

        events: list[WalletCopyEvent] = []
        leader_buys = [t for t in trades if t.wallet in leaders]

        for leader_trade in leader_buys:
            window_end = leader_trade.traded_at + timedelta(seconds=window)
            for follower_trade in trades:
                if follower_trade.wallet == leader_trade.wallet:
                    continue
                if follower_trade.traded_at <= leader_trade.traded_at:
                    continue
                if follower_trade.traded_at > window_end:
                    continue
                lag = (follower_trade.traded_at - leader_trade.traded_at).total_seconds()
                event = WalletCopyEvent(
                    follower=follower_trade.wallet,
                    leader=leader_trade.wallet,
                    mint=mint,
                    leader_signature=leader_trade.signature,
                    follower_signature=follower_trade.signature,
                    lag_seconds=lag,
                    leader_side="buy",
                    bonding_progress=follower_trade.bonding_progress_at_entry,
                )
                events.append(event)

        if events:
            async with self.session() as session:
                session.add_all(events)
                await session.commit()

        return events

    async def get_copy_stats_for_wallet(self, follower: str) -> dict:
        async with self.session() as session:
            result = await session.execute(
                select(WalletCopyEvent).where(WalletCopyEvent.follower == follower)
            )
            events = list(result.scalars().all())

        leaders = {e.leader for e in events}
        smart_count = 0
        for leader in leaders:
            if await self._cache.is_smart_money(leader):
                smart_count += 1

        lags = [e.lag_seconds for e in events] if events else [999.0]
        return {
            "copy_events": len(events),
            "unique_leaders": len(leaders),
            "avg_lag_seconds": sum(lags) / len(lags),
            "smart_money_leaders": smart_count,
        }
