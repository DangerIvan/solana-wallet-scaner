from datetime import datetime

from sqlalchemy import DateTime, Float, Index, Integer, String, Text
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column

from models.base import Base
from utils.time import utc_now


class WalletProfile(Base):
    __tablename__ = "wallet_profiles"

    address: Mapped[str] = mapped_column(String(44), primary_key=True)
    first_seen_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    last_active_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    tx_count: Mapped[int] = mapped_column(Integer, default=0)
    pump_trade_count: Mapped[int] = mapped_column(Integer, default=0)
    win_rate: Mapped[float | None] = mapped_column(Float, nullable=True)
    avg_roi: Mapped[float | None] = mapped_column(Float, nullable=True)
    total_pnl_sol: Mapped[float | None] = mapped_column(Float, nullable=True)
    avg_hold_seconds: Mapped[float | None] = mapped_column(Float, nullable=True)
    copy_ratio: Mapped[float | None] = mapped_column(Float, nullable=True)
    early_entry_score: Mapped[float | None] = mapped_column(Float, nullable=True)
    risk_score: Mapped[float | None] = mapped_column(Float, nullable=True)
    concentration_score: Mapped[float | None] = mapped_column(Float, nullable=True)
    dex_interaction_count: Mapped[int] = mapped_column(Integer, default=0)
    tags: Mapped[dict | None] = mapped_column(JSONB, nullable=True)
    analysis_depth: Mapped[str] = mapped_column(String(16), default="shallow")
    last_analyzed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utc_now, onupdate=utc_now
    )

    __table_args__ = (Index("ix_wallet_profiles_last_analyzed", "last_analyzed_at"),)


class WalletScore(Base):
    __tablename__ = "wallet_scores"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    address: Mapped[str] = mapped_column(String(44), index=True)
    composite_score: Mapped[float] = mapped_column(Float, index=True)
    profitability_component: Mapped[float] = mapped_column(Float, default=0.0)
    early_entry_component: Mapped[float] = mapped_column(Float, default=0.0)
    smart_money_follow_component: Mapped[float] = mapped_column(Float, default=0.0)
    risk_management_component: Mapped[float] = mapped_column(Float, default=0.0)
    consistency_component: Mapped[float] = mapped_column(Float, default=0.0)
    freshness_component: Mapped[float] = mapped_column(Float, default=0.0)
    breakdown: Mapped[dict | None] = mapped_column(JSONB, nullable=True)
    notes: Mapped[str | None] = mapped_column(Text, nullable=True)
    scored_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now, index=True)

    __table_args__ = (Index("ix_wallet_scores_address_scored", "address", "scored_at"),)
