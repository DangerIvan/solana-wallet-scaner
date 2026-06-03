"""Application configuration via pydantic-settings."""

from functools import lru_cache
from typing import Literal

from pydantic import Field, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    environment: Literal["development", "staging", "production"] = "development"
    log_level: str = "INFO"
    log_json: bool = False

    # Helius
    helius_api_key: str = Field(default="", alias="HELIUS_API_KEY")
    helius_rpc_url: str = Field(
        default="https://mainnet.helius-rpc.com/?api-key=",
        alias="HELIUS_RPC_URL",
    )
    helius_webhook_secret: str = Field(default="", alias="HELIUS_WEBHOOK_SECRET")
    helius_webhook_callback_url: str = Field(
        default="",
        alias="HELIUS_WEBHOOK_CALLBACK_URL",
    )

    # Database
    database_url: str = Field(
        default="postgresql+asyncpg://scanner:scanner@localhost:5432/solana_scanner",
        alias="DATABASE_URL",
    )

    # Redis
    redis_url: str = Field(default="redis://localhost:6379/0", alias="REDIS_URL")

    # Pump.fun
    pump_fun_program_id: str = Field(
        default="6EF8rrecthR5Dkzon8Nwu78hRvfCKubJ14M5uBEwF6P",
        alias="PUMP_FUN_PROGRAM_ID",
    )

    # Ingestion
    ingestion_batch_size: int = 50
    ingestion_max_concurrent: int = 32
    daily_wallet_target: int = 5000
    poll_interval_seconds: int = 15
    webhook_server_host: str = "0.0.0.0"
    webhook_server_port: int = 8080
    rpc_max_retries: int = 5
    rpc_retry_base_delay: float = 0.5

    # Smart Money
    copy_window_seconds: int = 120
    min_copy_events_for_score: int = 3
    smart_money_min_score: float = 70.0

    # Scoring weights
    weight_profitability: float = 0.30
    weight_early_entry: float = 0.20
    weight_smart_money_follow: float = 0.20
    weight_risk_management: float = 0.15
    weight_consistency: float = 0.10
    weight_freshness: float = 0.05

    # Telegram
    telegram_bot_token: str = ""
    telegram_admin_ids: str = ""
    telegram_alert_min_score: float = 75.0

    @field_validator("helius_rpc_url")
    @classmethod
    def append_api_key_if_needed(cls, v: str, info) -> str:
        return v

    @property
    def rpc_url(self) -> str:
        url = self.helius_rpc_url
        if self.helius_api_key and "api-key=" in url and not url.rstrip("=").endswith(
            self.helius_api_key
        ):
            if url.endswith("=") or url.endswith("api-key="):
                return f"{url}{self.helius_api_key}"
            if "api-key=" not in url.split("?")[-1]:
                sep = "&" if "?" in url else "?"
                return f"{url}{sep}api-key={self.helius_api_key}"
        return url

    @property
    def admin_ids(self) -> list[int]:
        if not self.telegram_admin_ids.strip():
            return []
        return [int(x.strip()) for x in self.telegram_admin_ids.split(",") if x.strip()]

    @property
    def scoring_weights(self) -> dict[str, float]:
        return {
            "profitability": self.weight_profitability,
            "early_entry": self.weight_early_entry,
            "smart_money_follow": self.weight_smart_money_follow,
            "risk_management": self.weight_risk_management,
            "consistency": self.weight_consistency,
            "freshness": self.weight_freshness,
        }


@lru_cache
def get_settings() -> Settings:
    return Settings()
