from pydantic import BaseModel, Field


class ScoreBreakdown(BaseModel):
    profitability: float = 0.0
    early_entry: float = 0.0
    smart_money_follow: float = 0.0
    risk_management: float = 0.0
    consistency: float = 0.0
    freshness: float = 0.0


class WalletScoreResult(BaseModel):
    address: str
    composite_score: float = Field(ge=0, le=100)
    breakdown: ScoreBreakdown
    notes: str | None = None
    confidence: float = Field(default=0.5, ge=0, le=1)
