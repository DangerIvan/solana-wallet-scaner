from datetime import datetime

from pydantic import BaseModel, Field


class WalletTradeEvent(BaseModel):
    wallet: str
    mint: str
    side: str
    sol_amount: float
    token_amount: float | None = None
    signature: str
    traded_at: datetime
    bonding_progress: float | None = None
    entry_rank_seconds: float | None = None


class WalletMetrics(BaseModel):
    address: str
    tx_count: int = 0
    pump_trade_count: int = 0
    win_rate: float = 0.0
    avg_roi: float = 0.0
    total_pnl_sol: float = 0.0
    avg_hold_seconds: float = 0.0
    copy_ratio: float = 0.0
    early_entry_score: float = 0.0
    risk_score: float = 50.0
    concentration_score: float = 50.0
    dex_interaction_count: int = 0
    wallet_age_days: float = 0.0
    closed_trades: int = 0
    profitable_trades: int = 0
