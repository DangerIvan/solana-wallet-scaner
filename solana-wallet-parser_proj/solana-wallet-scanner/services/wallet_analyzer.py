"""Deep wallet profiling: PnL, win rate, early entry, risk."""

from collections import defaultdict
from datetime import UTC, datetime

from sqlalchemy import select

from config.settings import get_settings
from core.rpc.client import HeliusRpcClient
from models.pump_token import PumpToken
from models.transaction import WalletTrade
from models.wallet import WalletProfile
from schemas.wallet import WalletMetrics
from services.base import BaseService
from utils.logging import get_logger
from utils.metrics import WALLETS_PROCESSED
from utils.time import utc_now

log = get_logger(__name__)


class WalletAnalyzerService(BaseService):
    def __init__(self, rpc: HeliusRpcClient | None = None):
        self._rpc = rpc or HeliusRpcClient()

    async def analyze_wallet(self, address: str) -> WalletMetrics:
        async with self.session() as session:
            trades_result = await session.execute(
                select(WalletTrade)
                .where(WalletTrade.wallet == address)
                .order_by(WalletTrade.traded_at.desc())
                .limit(500)
            )
            trades = list(trades_result.scalars().all())

            metrics = self._compute_metrics(address, trades)

            profile = await session.get(WalletProfile, address)
            if profile is None:
                profile = WalletProfile(address=address)
                session.add(profile)

            profile.pump_trade_count = metrics.pump_trade_count
            profile.win_rate = metrics.win_rate
            profile.avg_roi = metrics.avg_roi
            profile.total_pnl_sol = metrics.total_pnl_sol
            profile.avg_hold_seconds = metrics.avg_hold_seconds
            profile.early_entry_score = metrics.early_entry_score
            profile.risk_score = metrics.risk_score
            profile.concentration_score = metrics.concentration_score
            profile.last_analyzed_at = utc_now()
            profile.analysis_depth = "deep" if len(trades) >= 20 else "medium"
            if trades:
                profile.last_active_at = trades[0].traded_at
                profile.first_seen_at = profile.first_seen_at or trades[-1].traded_at

            await session.commit()

        WALLETS_PROCESSED.inc()
        return metrics

    def _compute_metrics(self, address: str, trades: list[WalletTrade]) -> WalletMetrics:
        if not trades:
            return WalletMetrics(address=address)

        by_mint: dict[str, list[WalletTrade]] = defaultdict(list)
        for t in trades:
            by_mint[t.mint].append(t)

        closed = []
        total_pnl = 0.0
        rois = []
        hold_times = []
        early_scores = []

        for mint, mint_trades in by_mint.items():
            buys = [t for t in mint_trades if t.side == "buy"]
            sells = [t for t in mint_trades if t.side == "sell"]
            if not buys:
                continue
            buy_sol = sum(b.sol_amount for b in buys)
            sell_sol = sum(s.sol_amount for s in sells) if sells else 0.0
            if sells:
                pnl = sell_sol - buy_sol
                roi = (pnl / buy_sol * 100) if buy_sol > 0 else 0.0
                closed.append(pnl > 0)
                total_pnl += pnl
                rois.append(roi)
                first_buy = min(buys, key=lambda x: x.traded_at)
                last_sell = max(sells, key=lambda x: x.traded_at)
                hold_times.append((last_sell.traded_at - first_buy.traded_at).total_seconds())

            for b in buys:
                if b.bonding_progress_at_entry is not None:
                    early_scores.append(max(0, 100 - b.bonding_progress_at_entry))

        win_rate = sum(closed) / len(closed) if closed else 0.0
        avg_roi = sum(rois) / len(rois) if rois else 0.0
        avg_hold = sum(hold_times) / len(hold_times) if hold_times else 0.0
        early_entry = sum(early_scores) / len(early_scores) if early_scores else 30.0

        concentration = self._concentration_score(by_mint)
        risk = self._risk_score(rois, hold_times, closed)

        first_ts = min(t.traded_at for t in trades)
        age_days = (utc_now() - first_ts).total_seconds() / 86400

        return WalletMetrics(
            address=address,
            pump_trade_count=len(trades),
            win_rate=win_rate,
            avg_roi=avg_roi,
            total_pnl_sol=total_pnl,
            avg_hold_seconds=avg_hold,
            early_entry_score=early_entry,
            risk_score=risk,
            concentration_score=concentration,
            wallet_age_days=age_days,
            closed_trades=len(closed),
            profitable_trades=sum(closed),
        )

    def _concentration_score(self, by_mint: dict) -> float:
        if len(by_mint) <= 1:
            return 30.0
        counts = [len(v) for v in by_mint.values()]
        total = sum(counts)
        top = max(counts) / total if total else 1.0
        return max(0.0, 100.0 - top * 100)

    def _risk_score(self, rois: list[float], holds: list[float], closed: list[bool]) -> float:
        if not closed:
            return 50.0
        loss_streak_penalty = 0
        streak = 0
        for win in closed:
            if not win:
                streak += 1
                loss_streak_penalty = max(loss_streak_penalty, streak)
            else:
                streak = 0
        base = 70.0
        base -= min(30, loss_streak_penalty * 5)
        if rois:
            avg = sum(rois) / len(rois)
            if avg < -30:
                base -= 15
        if holds:
            avg_hold = sum(holds) / len(holds)
            if avg_hold < 30:
                base -= 10  # scalper risk
        return max(0.0, min(100.0, base))
