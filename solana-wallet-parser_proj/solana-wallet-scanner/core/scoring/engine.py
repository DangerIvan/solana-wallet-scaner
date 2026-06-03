"""
Wallet scoring engine (0-100).

Weights configurable via settings. Components normalized to 0-100 before weighting.
Designed for maximum signal on memecoin copy-trading alpha.
"""

import math
from dataclasses import dataclass

from config.settings import get_settings
from schemas.scoring import ScoreBreakdown, WalletScoreResult
from schemas.wallet import WalletMetrics
from utils.metrics import WALLET_SCORE_HIST


@dataclass
class CopyStats:
    copy_events: int = 0
    unique_leaders: int = 0
    avg_lag_seconds: float = 999.0
    smart_money_leaders: int = 0


class WalletScoringEngine:
    """
    Composite score = weighted sum of six components.

    Profitability: win rate, avg ROI, total PnL (log-scaled)
    Early entry: percentile of bonding curve at buy
    Smart money follow: copy events vs leaders, lag penalty
    Risk: hold time variance, oversized positions, loss streaks
    Consistency: trade count + ROI std inverse
    Freshness: penalize stale/overtraded wallets (burnout)
    """

    def __init__(self, weights: dict[str, float] | None = None):
        settings = get_settings()
        self._weights = weights or settings.scoring_weights

    def score(
        self,
        metrics: WalletMetrics,
        copy_stats: CopyStats | None = None,
    ) -> WalletScoreResult:
        copy_stats = copy_stats or CopyStats()

        breakdown = ScoreBreakdown(
            profitability=self._profitability_component(metrics),
            early_entry=self._early_entry_component(metrics),
            smart_money_follow=self._smart_money_follow_component(metrics, copy_stats),
            risk_management=self._risk_component(metrics),
            consistency=self._consistency_component(metrics),
            freshness=self._freshness_component(metrics),
        )

        composite = (
            breakdown.profitability * self._weights["profitability"]
            + breakdown.early_entry * self._weights["early_entry"]
            + breakdown.smart_money_follow * self._weights["smart_money_follow"]
            + breakdown.risk_management * self._weights["risk_management"]
            + breakdown.consistency * self._weights["consistency"]
            + breakdown.freshness * self._weights["freshness"]
        )
        composite = round(min(100.0, max(0.0, composite)), 2)

        confidence = self._confidence(metrics, copy_stats)
        notes = self._generate_notes(metrics, breakdown, copy_stats)

        WALLET_SCORE_HIST.observe(composite)

        return WalletScoreResult(
            address=metrics.address,
            composite_score=composite,
            breakdown=breakdown,
            notes=notes,
            confidence=confidence,
        )

    def _profitability_component(self, m: WalletMetrics) -> float:
        if m.closed_trades < 3:
            return 20.0 * min(1.0, m.closed_trades / 3)

        win_component = m.win_rate * 50.0
        roi_component = self._sigmoid_roi(m.avg_roi) * 35.0
        pnl_component = min(15.0, math.log1p(max(0, m.total_pnl_sol)) * 5.0)
        return min(100.0, win_component + roi_component + pnl_component)

    def _sigmoid_roi(self, roi: float) -> float:
        # Maps -100%..500%+ into 0..1
        x = max(-0.99, min(roi / 100.0, 5.0))
        return 1 / (1 + math.exp(-3 * x))

    def _early_entry_component(self, m: WalletMetrics) -> float:
        # early_entry_score expected 0-100 from analyzer (lower bonding % = better)
        return min(100.0, max(0.0, m.early_entry_score))

    def _smart_money_follow_component(
        self, m: WalletMetrics, copy: CopyStats
    ) -> float:
        settings = get_settings()
        if copy.copy_events < settings.min_copy_events_for_score:
            return m.copy_ratio * 40.0

        event_score = min(50.0, copy.copy_events * 5.0)
        leader_score = min(30.0, copy.smart_money_leaders * 10.0)
        lag_penalty = max(0.0, 20.0 - copy.avg_lag_seconds / 6.0)
        ratio_boost = m.copy_ratio * 20.0
        return min(100.0, event_score + leader_score + lag_penalty + ratio_boost)

    def _risk_component(self, m: WalletMetrics) -> float:
        # Higher risk_score in metrics = better risk management (0-100)
        concentration_penalty = max(0, (m.concentration_score - 70) * 0.3)
        base = m.risk_score
        return min(100.0, max(0.0, base - concentration_penalty))

    def _consistency_component(self, m: WalletMetrics) -> float:
        if m.pump_trade_count < 5:
            return 15.0
        trade_factor = min(40.0, math.log1p(m.pump_trade_count) * 10)
        win_stability = m.win_rate * 40.0 if m.closed_trades >= 10 else m.win_rate * 25.0
        roi_stability = 20.0 if m.avg_roi > 0 and m.closed_trades >= 5 else 5.0
        return min(100.0, trade_factor + win_stability + roi_stability)

    def _freshness_component(self, m: WalletMetrics) -> float:
        if m.wallet_age_days < 1:
            return 40.0  # unknown/new — neutral-low until history
        if m.wallet_age_days > 365 and m.pump_trade_count > 500:
            return 25.0  # burnout heuristic
        if 7 <= m.wallet_age_days <= 180:
            return 85.0
        if m.wallet_age_days < 7:
            return 60.0
        return 70.0

    def _confidence(self, m: WalletMetrics, copy: CopyStats) -> float:
        factors = [
            min(1.0, m.closed_trades / 20),
            min(1.0, m.pump_trade_count / 30),
            min(1.0, copy.copy_events / 10),
        ]
        return round(sum(factors) / len(factors), 2)

    def _generate_notes(
        self,
        m: WalletMetrics,
        b: ScoreBreakdown,
        copy: CopyStats,
    ) -> str | None:
        parts = []
        if b.smart_money_follow >= 70 and copy.smart_money_leaders > 0:
            parts.append(f"Copies {copy.smart_money_leaders} smart money wallets")
        if b.early_entry >= 75:
            parts.append("Strong early bonding-curve entries")
        if b.profitability >= 75:
            parts.append(f"Win rate {m.win_rate:.0%}, avg ROI {m.avg_roi:.1f}%")
        if b.freshness < 40:
            parts.append("Possible wallet burnout / overtrading")
        return "; ".join(parts) if parts else None
