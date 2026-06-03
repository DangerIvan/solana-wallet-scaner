from datetime import datetime

from pydantic import BaseModel, Field


class BondingCurveState(BaseModel):
    mint: str
    bonding_curve: str
    virtual_token_reserves: float
    virtual_sol_reserves: float
    real_token_reserves: float
    real_sol_reserves: float
    token_total_supply: float
    complete: bool = False
    progress_pct: float = 0.0
    creator: str | None = None


class PumpTokenCreate(BaseModel):
    mint: str
    creator: str
    bonding_curve: str
    signature: str
    launched_at: datetime
    name: str | None = None
    symbol: str | None = None
    metadata_uri: str | None = None
    initial_sol: float | None = None


class PumpSwapEvent(BaseModel):
    mint: str
    wallet: str
    side: str  # buy | sell
    sol_amount: float
    token_amount: float | None = None
    signature: str
    slot: int | None = None
    block_time: datetime | None = None
    bonding_progress: float | None = None
    is_create: bool = False
