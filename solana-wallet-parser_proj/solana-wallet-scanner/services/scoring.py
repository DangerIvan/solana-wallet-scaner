from sqlalchemy.dialects.postgresql import insert

from core.scoring.engine import CopyStats, WalletScoringEngine
from models.wallet import WalletScore
from schemas.scoring import WalletScoreResult
from services.base import BaseService
from services.smart_money import SmartMoneyService
from services.wallet_analyzer import WalletAnalyzerService
from utils.time import utc_now


class ScoringService(BaseService):
    def __init__(self):
        self._engine = WalletScoringEngine()
        self._analyzer = WalletAnalyzerService()
        self._smart_money = SmartMoneyService()

    async def score_wallet(self, address: str) -> WalletScoreResult:
        metrics = await self._analyzer.analyze_wallet(address)
        copy_raw = await self._smart_money.get_copy_stats_for_wallet(address)
        copy_ratio = 0.0
        if copy_raw["copy_events"] > 0 and metrics.pump_trade_count > 0:
            copy_ratio = min(1.0, copy_raw["copy_events"] / metrics.pump_trade_count)
        metrics.copy_ratio = copy_ratio

        copy_stats = CopyStats(
            copy_events=copy_raw["copy_events"],
            unique_leaders=copy_raw["unique_leaders"],
            avg_lag_seconds=copy_raw["avg_lag_seconds"],
            smart_money_leaders=copy_raw["smart_money_leaders"],
        )
        result = self._engine.score(metrics, copy_stats)
        await self._persist_score(result)
        return result

    async def _persist_score(self, result: WalletScoreResult) -> None:
        async with self.session() as session:
            await session.execute(
                insert(WalletScore).values(
                    address=result.address,
                    composite_score=result.composite_score,
                    profitability_component=result.breakdown.profitability,
                    early_entry_component=result.breakdown.early_entry,
                    smart_money_follow_component=result.breakdown.smart_money_follow,
                    risk_management_component=result.breakdown.risk_management,
                    consistency_component=result.breakdown.consistency,
                    freshness_component=result.breakdown.freshness,
                    breakdown=result.breakdown.model_dump(),
                    notes=result.notes,
                    scored_at=utc_now(),
                )
            )
            await session.commit()
