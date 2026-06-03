from datetime import datetime
from enum import Enum as PyEnum

from sqlalchemy import Boolean, DateTime, Float, Index, Integer, String
from sqlalchemy.orm import Mapped, mapped_column

from models.base import Base
from utils.time import utc_now


class SmartMoneyTier(str, PyEnum):
    KOL = "kol"
    WHALE = "whale"
    SMART_MONEY = "smart_money"
    INSIDER = "insider"


class SmartMoneyWallet(Base):
    __tablename__ = "smart_money_wallets"

    address: Mapped[str] = mapped_column(String(44), primary_key=True)
    tier: Mapped[str] = mapped_column(String(32), default=SmartMoneyTier.SMART_MONEY.value)
    label: Mapped[str | None] = mapped_column(String(128), nullable=True)
    reference_score: Mapped[float] = mapped_column(Float, default=80.0)
    follower_count: Mapped[int] = mapped_column(Integer, default=0)
    win_rate: Mapped[float | None] = mapped_column(Float, nullable=True)
    avg_roi: Mapped[float | None] = mapped_column(Float, nullable=True)
    active: Mapped[bool] = mapped_column(Boolean, default=True)
    added_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utc_now, onupdate=utc_now
    )


class WalletCopyEvent(Base):
    __tablename__ = "wallet_copy_events"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    follower: Mapped[str] = mapped_column(String(44), index=True)
    leader: Mapped[str] = mapped_column(String(44), index=True)
    mint: Mapped[str] = mapped_column(String(44), index=True)
    leader_signature: Mapped[str] = mapped_column(String(88))
    follower_signature: Mapped[str] = mapped_column(String(88))
    lag_seconds: Mapped[float] = mapped_column(Float)
    leader_side: Mapped[str] = mapped_column(String(8))
    bonding_progress: Mapped[float | None] = mapped_column(Float, nullable=True)
    detected_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now)

    __table_args__ = (
        Index("ix_copy_events_follower_leader", "follower", "leader"),
        Index("ix_copy_events_mint", "mint"),
    )
