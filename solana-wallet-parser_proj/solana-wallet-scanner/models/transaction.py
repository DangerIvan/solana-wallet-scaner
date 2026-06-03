from datetime import datetime

from sqlalchemy import BigInteger, Boolean, DateTime, Float, Index, String
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column

from models.base import Base
from utils.time import utc_now


class WalletTransaction(Base):
    __tablename__ = "wallet_transactions"

    signature: Mapped[str] = mapped_column(String(88), primary_key=True)
    wallet: Mapped[str] = mapped_column(String(44), index=True)
    slot: Mapped[int | None] = mapped_column(BigInteger, nullable=True)
    block_time: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    program_ids: Mapped[list | None] = mapped_column(JSONB, nullable=True)
    is_pump_fun: Mapped[bool] = mapped_column(Boolean, default=False)
    raw_enriched: Mapped[dict | None] = mapped_column(JSONB, nullable=True)
    ingested_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now)

    __table_args__ = (Index("ix_wallet_tx_wallet_time", "wallet", "block_time"),)


class WalletTrade(Base):
    __tablename__ = "wallet_trades"

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True, autoincrement=True)
    wallet: Mapped[str] = mapped_column(String(44), index=True)
    mint: Mapped[str] = mapped_column(String(44), index=True)
    signature: Mapped[str] = mapped_column(String(88))
    side: Mapped[str] = mapped_column(String(8))  # buy | sell
    sol_amount: Mapped[float] = mapped_column(Float)
    token_amount: Mapped[float | None] = mapped_column(Float, nullable=True)
    price_sol: Mapped[float | None] = mapped_column(Float, nullable=True)
    bonding_progress_at_entry: Mapped[float | None] = mapped_column(Float, nullable=True)
    entry_rank_seconds: Mapped[float | None] = mapped_column(Float, nullable=True)
    pnl_sol: Mapped[float | None] = mapped_column(Float, nullable=True)
    roi_pct: Mapped[float | None] = mapped_column(Float, nullable=True)
    hold_seconds: Mapped[float | None] = mapped_column(Float, nullable=True)
    traded_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), index=True)
    closed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)

    __table_args__ = (
        Index("ix_wallet_trades_wallet_mint", "wallet", "mint"),
        Index("ix_wallet_trades_signature", "signature"),
    )
