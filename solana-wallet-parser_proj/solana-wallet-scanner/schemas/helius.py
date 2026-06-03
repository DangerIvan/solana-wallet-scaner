from datetime import datetime
from typing import Any

from pydantic import BaseModel, Field


class HeliusTokenTransfer(BaseModel):
    mint: str | None = None
    from_user_account: str | None = Field(None, alias="fromUserAccount")
    to_user_account: str | None = Field(None, alias="toUserAccount")
    token_amount: float | None = Field(None, alias="tokenAmount")

    model_config = {"populate_by_name": True}


class HeliusNativeTransfer(BaseModel):
    from_user_account: str | None = Field(None, alias="fromUserAccount")
    to_user_account: str | None = Field(None, alias="toUserAccount")
    amount: int | None = None

    model_config = {"populate_by_name": True}


class HeliusEnhancedTransaction(BaseModel):
    signature: str
    slot: int | None = None
    timestamp: int | None = None
    fee_payer: str | None = Field(None, alias="feePayer")
    type: str | None = None
    source: str | None = None
    token_transfers: list[HeliusTokenTransfer] = Field(default_factory=list, alias="tokenTransfers")
    native_transfers: list[HeliusNativeTransfer] = Field(
        default_factory=list, alias="nativeTransfers"
    )
    account_data: list[dict[str, Any]] = Field(default_factory=list, alias="accountData")
    instructions: list[dict[str, Any]] = Field(default_factory=list)

    model_config = {"populate_by_name": True, "extra": "allow"}

    @property
    def block_time(self) -> datetime | None:
        if self.timestamp:
            return datetime.fromtimestamp(self.timestamp)
        return None


class HeliusWebhookPayload(BaseModel):
    transactions: list[HeliusEnhancedTransaction] = Field(default_factory=list)
    type: str | None = None
    account: str | None = None

    model_config = {"extra": "allow"}
