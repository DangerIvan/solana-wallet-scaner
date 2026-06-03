from datetime import datetime

from sqlalchemy import Boolean, DateTime, Float, Index, String, Text
from sqlalchemy.orm import Mapped, mapped_column

from models.base import Base
from utils.time import utc_now


class PumpToken(Base):
    __tablename__ = "pump_tokens"

    mint: Mapped[str] = mapped_column(String(44), primary_key=True)
    name: Mapped[str | None] = mapped_column(String(128), nullable=True)
    symbol: Mapped[str | None] = mapped_column(String(32), nullable=True)
    creator: Mapped[str | None] = mapped_column(String(44), nullable=True, index=True)
    bonding_curve: Mapped[str | None] = mapped_column(String(44), nullable=True)
    bonding_curve_progress: Mapped[float] = mapped_column(Float, default=0.0)
    virtual_sol_reserves: Mapped[float | None] = mapped_column(Float, nullable=True)
    virtual_token_reserves: Mapped[float | None] = mapped_column(Float, nullable=True)
    real_sol_reserves: Mapped[float | None] = mapped_column(Float, nullable=True)
    real_token_reserves: Mapped[float | None] = mapped_column(Float, nullable=True)
    complete: Mapped[bool] = mapped_column(Boolean, default=False)
    initial_liquidity_sol: Mapped[float | None] = mapped_column(Float, nullable=True)
    metadata_uri: Mapped[str | None] = mapped_column(Text, nullable=True)
    launch_signature: Mapped[str | None] = mapped_column(String(88), nullable=True)
    launched_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utc_now, onupdate=utc_now
    )

    __table_args__ = (
        Index("ix_pump_tokens_launched_at", "launched_at"),
        Index("ix_pump_tokens_progress", "bonding_curve_progress"),
    )
